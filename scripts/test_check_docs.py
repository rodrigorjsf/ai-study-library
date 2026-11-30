import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check_docs.py"
ENV = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
       "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(repo, *args):
    subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, env=ENV)


def repo_with(files, staged):
    repo = tempfile.mkdtemp()
    git(repo, "init", "-q")
    git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
    for path, text in {**files, **staged}.items():
        target = Path(repo, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    if files:
        git(repo, "add", *files)
        git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "old")
    git(repo, "add", *staged)
    return repo


def run(repo):
    return subprocess.run([sys.executable, "-I", str(SCRIPT)], cwd=repo, capture_output=True, text=True, env=ENV)


def test_clean_links_pass():
    repo = repo_with({"b.md": "# Top\n\n## Next step\n"},
                     {"docs/a.md": "[b](../b.md) [n](../b.md#next-step) [web](https://x.y) ![i](img%20one.png)\n",
                      "docs/img one.png": "x"})
    result = run(repo)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout == ""


def test_missing_file_and_anchor_fail():
    repo = repo_with({"b.md": "# Top\n"}, {"a.md": "[gone](gone.md) [bad](b.md#nope)\n"})
    result = run(repo)
    assert result.returncode == 1
    assert "a.md:1: missing target: gone.md" in result.stdout
    assert "a.md:1: missing anchor: b.md#nope" in result.stdout


def test_only_added_lines_are_checked():
    repo = repo_with({"a.md": "[old](broken.md)\n"}, {"a.md": "[old](broken.md)\n[new](a.md)\n"})
    result = run(repo)
    assert result.returncode == 0, result.stdout


def test_absolute_and_mirror_links_are_skipped():
    repo = repo_with({}, {"a.md": "[site](/docs/en/x)\n", "ai/docs/x/mirror/r.md": "[up](docs/skills/y.md)\n"})
    assert run(repo).returncode == 0


def test_skip_env_disables_the_check():
    repo = repo_with({}, {"a.md": "[gone](gone.md)\n"})
    result = subprocess.run([sys.executable, "-I", str(SCRIPT)], cwd=repo, capture_output=True, text=True,
                            env={**ENV, "SKIP_DOC_CHECK": "1"})
    assert result.returncode == 0


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
