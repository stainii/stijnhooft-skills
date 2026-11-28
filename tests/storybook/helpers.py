"""A throwaway git repo per test, and the scripts run as the agent runs them."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "storybook" / "scripts"


class GitSandbox:
    def __init__(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.git("config", "commit.gpgsign", "false")

    def close(self):
        self._tmp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, check=True,
                              capture_output=True, text=True, encoding="utf-8").stdout.strip()

    def write(self, path, text):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def move(self, old, new):
        (self.root / new).parent.mkdir(parents=True, exist_ok=True)
        self.git("mv", old, new)

    def delete(self, path):
        (self.root / path).unlink()

    def commit(self, msg="c"):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def run(self, script, *args, env=None):
        """Run a script; any file or pipe opened without an explicit encoding fails, as it would on Windows (cp1252)."""
        return subprocess.run([sys.executable, "-X", "warn_default_encoding", "-W", "error::EncodingWarning",
                               str(SCRIPTS / script), *args], cwd=self.root, capture_output=True, text=True,
                              encoding="utf-8", env={**os.environ, **(env or {})})

    def gather(self, *args, book="books/b"):
        r = self.run("gather.py", str(self.root / book), *args)
        assert r.returncode == 0, r.stderr
        return json.loads((self.root / book / "facts.json").read_text(encoding="utf-8"))

    def write_book(self, data, book="books/b"):
        self.write(f"{book}/book.json", json.dumps(data))

    def build(self, book="books/b"):
        return self.run("build.py", str(self.root / book))

    def scan(self, book="books/b"):
        return self.run("scan.py", str(self.root / book))

    def track(self, branch, remote_sha):
        """Give a branch an upstream, origin/<branch>, at remote_sha: as after a push."""
        self.git("remote", "add", "origin", str(self.root / "nowhere.git"))
        self.git("update-ref", f"refs/remotes/origin/{branch}", remote_sha)
        self.git("config", f"branch.{branch}.remote", "origin")
        self.git("config", f"branch.{branch}.merge", f"refs/heads/{branch}")


def lines(n, prefix="line"):
    return "".join(f"{prefix} {i}\n" for i in range(1, n + 1))


def by_path(facts):
    return {f["path"]: f for f in facts["files"]}
