"""Check that Markdown lines added by a change link to files, images and anchors that exist.

Staged mode (default, used by the pre-commit hook) checks the lines the index adds against the index.
Range mode (`--range BASE...HEAD`, used by CI) checks the lines the commits add against the range's end.
"""
import os
import re
import subprocess
import sys
from urllib.parse import unquote

LINK = re.compile(r"\]\(([^)\s]+)\)")
SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
CODE_SPAN = re.compile(r"(`+).+?\1")
HASH = re.compile(r"\b(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{8,40}\b")
# URLs and DOIs carry hex runs (e.g. "JSC.0b013e31806010e0") that are not commit hashes.
URL_OR_DOI = re.compile(r"[a-z][a-z0-9+.-]*://\S+|\b10\.\d{4,9}/\S+", re.I)
HTML_ID = re.compile(r"<[a-z][a-z0-9]*\b[^>]*?\s(?:id|name)=[\"']([^\"']+)[\"']", re.I)


def git(*args):
    # quotepath=off keeps non-ASCII paths verbatim in ls-files, ls-tree and diff headers.
    return subprocess.run(["git", "-c", "core.quotepath=off", *args], capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout


class Snapshot:
    """The tree a change is checked against: the index, or a commit."""

    def __init__(self, rev=None):
        self.rev = rev
        names = git("ls-tree", "-r", "--name-only", rev) if rev else git("ls-files", "--cached")
        self.files = set(names.splitlines())
        self.dirs = {os.path.dirname(f) for f in self.files}
        for d in list(self.dirs):
            while d:
                d = os.path.dirname(d)
                self.dirs.add(d)
        self._text = {}
        self._hashes = {}

    def hashes(self, prefix):
        """Every hex token in the tracked text that starts with `prefix`, with the first file holding it."""
        if prefix not in self._hashes:
            where = ["-e", rf"\b{prefix}[0-9a-f]*\b", self.rev] if self.rev \
                else ["--cached", "-e", rf"\b{prefix}[0-9a-f]*\b"]
            found = subprocess.run(["git", "-c", "core.quotepath=off", "grep", "-o", "-I", "-E", *where],
                                   capture_output=True, text=True, encoding="utf-8").stdout
            tokens = {}
            for row in found.splitlines():
                location, _, token = row.rpartition(":")
                path = location.split(":", 1)[1] if self.rev else location
                tokens.setdefault(token, path)
            self._hashes[prefix] = tokens
        return self._hashes[prefix]

    def exists(self, path):
        path = "" if path == "." else path
        return path in self.files or path in self.dirs

    def text(self, path):
        if path not in self._text:
            spec = f"{self.rev}:{path}" if self.rev else f":{path}"
            self._text[path] = git("show", spec) if path in self.files else ""
        return self._text[path]


def code_lines(text):
    """Line numbers (1-based) that sit inside a fenced code block, fences included."""
    inside, opener, result = False, "", set()
    for number, row in enumerate(text.splitlines(), 1):
        match = FENCE.match(row)
        if not inside and match:
            inside, opener = True, match.group(1)
            result.add(number)
        elif inside:
            result.add(number)
            if match and match.group(1)[0] == opener[0] and len(match.group(1)) >= len(opener) \
                    and not row.strip()[len(match.group(1)):].strip():
                inside = False
    return result


def added_lines(diff_args):
    diff = git("diff", *diff_args, "-U0", "--no-color", "--diff-filter=AM", "--", "*.md")
    path, line = None, 0
    for row in diff.splitlines():
        if row.startswith("+++ "):
            path = row[6:] if row.startswith("+++ b/") else None
        elif row.startswith("@@"):
            line = int(re.search(r"\+(\d+)", row).group(1))
        elif row.startswith("+") and path:
            yield path, line, row[1:]
            line += 1


def slug(heading):
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def anchors(text):
    seen, result, code = {}, set(), code_lines(text)
    for number, row in enumerate(text.splitlines(), 1):
        if number in code:
            continue
        result.update(HTML_ID.findall(row))
        if row.startswith("#"):
            base = slug(row.lstrip("#"))
            count = seen.get(base, 0)
            seen[base] = count + 1
            result.add(base if count == 0 else f"{base}-{count}")
    return result


def problems(diff_args, snapshot):
    for path, number, text in added_lines(diff_args):
        if "/mirror/" in f"/{path}" or number in code_lines(snapshot.text(path)):
            continue
        for target in LINK.findall(CODE_SPAN.sub("", text)):
            if SCHEME.match(target) or target.startswith(("/", "<")):
                continue
            file_part, _, anchor = unquote(target).partition("#")
            resolved = os.path.normpath(os.path.join(os.path.dirname(path), file_part)) if file_part else path
            if file_part and not snapshot.exists(resolved):
                yield f"{path}:{number}: missing target: {target}"
            elif anchor and resolved.endswith(".md") and anchor not in anchors(snapshot.text(resolved)):
                yield f"{path}:{number}: missing anchor: {target}"
        reported = set()
        for token in dict.fromkeys(HASH.findall(URL_OR_DOI.sub(" ", text))):
            conflicts = sorted((other, where) for other, where in snapshot.hashes(token[:7]).items()
                               if not other.startswith(token) and not token.startswith(other)
                               and frozenset((token, other)) not in reported)
            if conflicts:
                other, where = conflicts[0]
                reported.add(frozenset((token, other)))
                yield f"{path}:{number}: hash {token} conflicts with {other} ({where})"


def main(argv):
    if argv[:1] == ["--range"] and len(argv) == 2:
        end = re.split(r"\.\.\.?", argv[1])[-1] or "HEAD"
        diff_args, snapshot = [argv[1]], Snapshot(end)
    elif not argv:
        if os.environ.get("SKIP_DOC_CHECK") == "1":
            return 0
        diff_args, snapshot = ["--cached"], Snapshot()
    else:
        print("usage: check_docs.py [--range BASE...HEAD]", file=sys.stderr)
        return 2
    found = list(problems(diff_args, snapshot))
    for row in found:
        print(row)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
