"""The git commit this program was made from, short: shown on the start-up picture.

Run from source it is read from the repository (the files themselves: git need not be installed). A built program
has no repository: packaging/kiasecut.spec writes it into _commit.txt beside this module."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
STAMP = "_commit.txt"
SHORT = 7


def _text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except (OSError, UnicodeDecodeError):
        return ""


def from_repository(root):
    """The commit checked out in the repository at root, or ""."""
    git = os.path.join(root, ".git")
    if os.path.isfile(git):                                  # (a worktree: "gitdir: <where>")
        git = os.path.join(root, _text(git).removeprefix("gitdir:").strip())
    head = _text(os.path.join(git, "HEAD"))
    if not head.startswith("ref:"):
        return head[:SHORT]                                  # (detached)
    ref = head[4:].strip()
    common = _text(os.path.join(git, "commondir"))           # (a worktree's branches are the main repository's)
    for base in (git, os.path.join(git, common) if common else git):
        found = _text(os.path.join(base, ref))
        if found:
            return found[:SHORT]
        for line in _text(os.path.join(base, "packed-refs")).splitlines():
            if line.endswith(" " + ref):
                return line[:SHORT]
    return ""


def commit_id():
    return _text(os.path.join(HERE, STAMP)) or from_repository(os.path.dirname(HERE))
