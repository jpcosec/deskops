"""Git commit resolution for the closeout gates, behind core's ``GitRefChecker`` (layer R1)."""

from __future__ import annotations

import subprocess
from pathlib import Path


class GitRefChecker:
    """Resolve commit references and test ancestry with git in the given root."""

    def resolve_commit(self, root: Path, reference: str) -> str:
        """The full sha ``reference`` names, or ``""`` when it does not resolve to a commit."""
        try:
            done = subprocess.run(
                ["git", "rev-parse", "--verify", f"{reference.strip()}^{{commit}}"],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError:
            return ""
        return done.stdout.strip() if done.returncode == 0 else ""

    def is_ancestor(self, root: Path, ancestor: str, descendant: str) -> bool:
        """Whether ``ancestor`` is ``descendant`` or one of its ancestors."""
        try:
            done = subprocess.run(
                ["git", "merge-base", "--is-ancestor", ancestor, descendant],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError:
            return False
        return done.returncode == 0

    def path_ever_existed(self, root: Path, relative_path: str) -> bool | None:
        """Whether any ref's history contains ``relative_path``; None outside a git repository."""
        try:
            done = subprocess.run(
                ["git", "log", "--all", "--format=%H", "-1", "--", relative_path],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError:
            return None
        if done.returncode != 0:
            return None
        return bool(done.stdout.strip())
