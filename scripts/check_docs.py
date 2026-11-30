import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

LINK = re.compile(r"\]\(([^)\s]+)\)")
SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def added_lines():
    diff = git("diff", "--cached", "-U0", "--no-color", "--diff-filter=AM", "--", "*.md")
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


def anchors(md_path):
    seen, result = {}, set()
    for row in Path(md_path).read_text(encoding="utf-8", errors="replace").splitlines():
        if row.startswith("#"):
            base = slug(row.lstrip("#"))
            count = seen.get(base, 0)
            seen[base] = count + 1
            result.add(base if count == 0 else f"{base}-{count}")
    return result


def problems():
    for path, number, text in added_lines():
        if "/mirror/" in f"/{path}":
            continue
        for target in LINK.findall(text):
            if SCHEME.match(target) or target.startswith(("/", "<")):
                continue
            file_part, _, anchor = unquote(target).partition("#")
            resolved = os.path.normpath(os.path.join(os.path.dirname(path), file_part)) if file_part else path
            if file_part and not os.path.exists(resolved):
                yield f"{path}:{number}: missing target: {target}"
            elif anchor and resolved.endswith(".md") and anchor not in anchors(resolved):
                yield f"{path}:{number}: missing anchor: {target}"


def main():
    if os.environ.get("SKIP_DOC_CHECK") == "1":
        return 0
    found = list(problems())
    for row in found:
        print(row)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
