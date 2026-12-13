"""``deskops drift check`` handler: role docs, runtime bindings and knowledge surfaces that drifted."""

from __future__ import annotations

import argparse
from pathlib import Path

from deskops.core.errors import UsageError
from deskops.core.materializers.roles import drift_check_role_docs
from deskops.core.materializers.runtime_profiles import drift_check_runtime_bindings


class DriftCLI:
    def run(self, args: argparse.Namespace) -> int:
        if args.drift_command != "check":
            raise UsageError(f"Unknown drift command: {args.drift_command}")
        root = Path(args.root).resolve()
        out_dir = Path(args.out).expanduser().resolve() if getattr(args, "out", None) else None
        findings = drift_check_role_docs(root, out_dir)
        findings += drift_check_runtime_bindings(root)

        from deskops.ops.graph.self_reflection import drift_check_knowledge_surfaces

        findings += drift_check_knowledge_surfaces(root)

        if not findings:
            print("No drift found.")
            return 0
        print("Drift findings:")
        for finding in findings:
            print(f"- {finding}")
        return 1
