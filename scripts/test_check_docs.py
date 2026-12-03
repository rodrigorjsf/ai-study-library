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


def run(repo, *args):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], cwd=repo, capture_output=True, text=True,
                          env=ENV)


def commit(repo, message):
    git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", message)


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


def test_targets_resolve_against_the_index_not_the_disk():
    repo = repo_with({"b.md": "# Top\n"}, {"a.md": "[c](c.md) [b](b.md#top)\n"})
    Path(repo, "c.md").write_text("unstaged\n", encoding="utf-8")
    Path(repo, "b.md").write_text("# Renamed on disk only\n", encoding="utf-8")
    result = run(repo)
    assert result.returncode == 1
    assert result.stdout == "a.md:1: missing target: c.md\n", result.stdout


def test_links_inside_code_are_skipped():
    text = "intro\n```md\n[x](gone.md)\n```\n~~~\n[y](gone.md)\n~~~\nsee `[z](gone.md)` here\n"
    repo = repo_with({}, {"a.md": text})
    result = run(repo)
    assert result.returncode == 0, result.stdout


def test_headings_inside_code_are_not_anchors():
    repo = repo_with({"b.md": "# Top\n```bash\n# fake\n```\n"}, {"a.md": "[f](b.md#fake) [t](b.md#top)\n"})
    result = run(repo)
    assert result.returncode == 1
    assert result.stdout == "a.md:1: missing anchor: b.md#fake\n", result.stdout


def test_html_ids_are_anchors():
    repo = repo_with({"b.md": '<h3 id="synced-skills">\n  Synced\n</h3>\n<a name="old"></a>\n'},
                     {"a.md": "[s](b.md#synced-skills) [o](b.md#old) [n](b.md#nope)\n"})
    result = run(repo)
    assert result.stdout == "a.md:1: missing anchor: b.md#nope\n", result.stdout


def test_non_ascii_paths_resolve_and_are_checked():
    repo = repo_with({"notas/café.md": "# Início\n"},
                     {"a.md": "[c](notas/café.md#início) [root](.)\n", "notas/ação.md": "[gone](gone.md)\n"})
    result = run(repo)
    assert result.stdout == "notas/ação.md:1: missing target: gone.md\n", result.stdout


def test_hash_that_conflicts_with_a_known_hash_fails():
    repo = repo_with({"mirror/README.md": "pinned at 0a1b2c38d4e5\n"},
                     {"a.md": "Pinned at `0a1b2c30`.\n",
                      "b.md": "See 0a1b2c38 and 0a1b2c38d4e5.\nDate 20261115 and word deadbeefcafe.\n"})
    git(repo, "rm", "-q", "--cached", "a.md")
    assert run(repo).returncode == 0, run(repo).stdout
    git(repo, "add", "a.md")
    git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "b", "--", "b.md")
    result = run(repo)
    assert result.returncode == 1
    assert result.stdout == "a.md:1: hash 0a1b2c30 conflicts with 0a1b2c38 (b.md)\n", result.stdout


def test_hex_runs_inside_urls_and_dois_are_not_hashes():
    repo = repo_with({"b.md": "https://doi.org/10.1097/JSC.0b013e31806010e0\n"},
                     {"a.md": "https://doi.org/10.1097/JSC.0b013e3181c8656f and doi: 10.1519/JSC.0b013e3182948110\n"})
    result = run(repo)
    assert result.returncode == 0, result.stdout


def test_range_mode_checks_lines_added_by_commits():
    repo = repo_with({"b.md": "# Top\n"}, {"a.md": "[gone](gone.md) [t](b.md#top)\n"})
    commit(repo, "add a")
    Path(repo, "gone.md").write_text("only on disk\n", encoding="utf-8")
    result = run(repo, "--range", "HEAD~1...HEAD")
    assert result.returncode == 1
    assert result.stdout == "a.md:1: missing target: gone.md\n", result.stdout
    assert run(repo, "--range", "HEAD~2...HEAD~1").returncode == 0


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
