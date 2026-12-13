"""`deskops test targeted`: run only the tests covering what changed, leaving a receipt."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from deskops.ops.targeted_tests import run_targeted_tests
from deskops.surfaces.cli.render import render


def _format_receipt(receipt: dict[str, Any]) -> str:
    lines = [
        f"Targeted tests: {receipt['outcome']}"
        f" (changed: {len(receipt['changed_files'])}, selected: {len(receipt['selected_tests'])})"
    ]
    for rel in receipt["changed_files"]:
        lines.append(f"  changed: {rel}")
    for rel in receipt["selected_tests"]:
        lines.append(f"  test: {rel}")
    for rel in receipt["unmapped_code"]:
        lines.append(f"  unmapped code (no covering test): {rel}")
    lines.append(f"Receipt: {receipt['receipt_path']}")
    lines.append(f"Log: {receipt['log_path']}")
    return "\n".join(lines)


class TestingCLI:
    """Select the tests of the current changes, run them in place, and write the receipt."""

    def run(self, args: Any) -> int:
        root = Path(args.root).resolve()
        fmt = getattr(args, "format", "text")
        receipt = run_targeted_tests(
            root,
            base=getattr(args, "base", None) or "HEAD",
            task_id=getattr(args, "task", None),
            receipt_dir=getattr(args, "receipt_dir", None),
            dry_run=bool(getattr(args, "dry_run", False)),
            runner_python=getattr(args, "python", None),
        )
        render(receipt, fmt, _format_receipt)
        return int(receipt["exit_code"])
