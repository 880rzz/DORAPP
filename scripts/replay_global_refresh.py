#!/usr/bin/env python3
"""Replay a global refresh only across the independent Austrian curator output."""
import subprocess
import sys

AUSTRIA_COMMIT = (
    "austria-program-curator[bot]", "actions@users.noreply.github.com",
    "chore(events): daily source-backed refresh",
)
REBUILD = {"adatminoseg.html", "ai-entry.json"}
AUSTRIAN_OUTPUT = REBUILD | {
    "data/articles.json", "data/events.json", "data/source-health.json",
    "data/taxonomy-audit.json", "data/countries/at/articles.json",
    "data/countries/at/events.json", "data/countries/at/source-health.json",
}


def git(*args, **kwargs):
    return subprocess.run(["git", *args], check=True, stdout=subprocess.PIPE, **kwargs).stdout


def files(base, head):
    return set(git("diff", "--no-renames", "--name-only", "-z", base, head).decode().split("\0")) - {""}


def austria_output(path):
    return path in AUSTRIAN_OUTPUT or (
        path.startswith("countries/at/events/") and path.endswith(".html")
    )


def replay(candidate, latest):
    base = git("rev-parse", candidate + "^").decode().strip()
    if git("rev-parse", "HEAD") != git("rev-parse", latest) or git("status", "--porcelain", "--untracked-files=no"):
        return False
    if subprocess.run(["git", "merge-base", "--is-ancestor", base, latest]).returncode != 0:
        return False
    commits = git("rev-list", base + ".." + latest).decode().splitlines()
    if not commits:
        return False
    for commit in commits:
        meta = git("show", "-s", "--format=%an%x00%ae%x00%s", commit).decode().rstrip("\n")
        if tuple(meta.split("\0")) != AUSTRIA_COMMIT:
            return False
        if not all(austria_output(path) for path in files(commit + "^", commit)):
            return False
    if (files(base, latest) & files(base, candidate)) - REBUILD:
        return False

    patch = git("diff", "--binary", "--full-index", "--no-renames", base, candidate,
                "--", ".", *[f":(exclude){path}" for path in sorted(REBUILD)])
    if patch:
        try:
            git("apply", "--index", "-", input=patch)
        except subprocess.CalledProcessError:
            return False
    return True


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: replay_global_refresh.py CANDIDATE LATEST")
    sys.exit(0 if replay(*sys.argv[1:]) else 1)
