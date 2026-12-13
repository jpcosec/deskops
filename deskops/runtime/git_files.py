"""The versioned-file listing atom citations need, behind core's ``TrackedFiles`` (layer R1)."""

from __future__ import annotations

import subprocess
from pathlib import Path


def list_tracked_files(root: Path) -> list[str]:
    """Every file ``git ls-files`` lists under ``root``, as relative names."""
    try:
        listed = subprocess.run(["git", "ls-files", "-z"], cwd=root, check=True, capture_output=True).stdout.decode(
            "utf-8", "surrogateescape"
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError(f"Cannot list the versioned files of {root} with git ls-files: {exc}") from exc
    return [name for name in listed.split("\0") if name]
