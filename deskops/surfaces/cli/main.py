"""CLI dispatch: parse one ``deskops`` invocation and route it to its command handler."""

from __future__ import annotations

import functools
import importlib
import os
import sys
import traceback
from pathlib import Path
from typing import Any

from deskops.core.paths import package_pythonpath

PACKAGE_ROOT = Path(package_pythonpath())
if str(PACKAGE_ROOT) in sys.path:
    sys.path.remove(str(PACKAGE_ROOT))
sys.path.insert(0, str(PACKAGE_ROOT))

from deskops.core.about import print_about  # noqa: E402, F401  core lo lee de este modulo
from deskops.core.errors import DeskopsError, UsageError  # noqa: E402  sys.path fijado arriba
from deskops.operations import SLDBBootstrap, find_context_root  # noqa: E402  sys.path fijado arriba
from deskops.surfaces.cli.parser import build_parser  # noqa: E402  sys.path fijado arriba
from deskops.surfaces.cli.registry import command_for_path, resolve_context  # noqa: E402  sys.path fijado arriba
from deskops.surfaces.cli.render import (  # noqa: E402  sys.path fijado arriba
    render_deprecation,
    render_error,
    requested_format,
)

_DEFAULT_PYTHONPATH_COMMANDS = frozenset({"message", "inbox", "repo"})


@functools.cache
def _parser() -> Any:
    """The argparse tree, built once per process (a resident parses many commands with it)."""
    return build_parser()


def _fresh_containers(args: Any) -> None:
    """A list, dict or set default is the parser's own object; each parse gets its copy so a
    handler that edits it cannot change the next command's default."""
    for name, value in vars(args).items():
        if isinstance(value, (list, dict, set)):
            setattr(args, name, type(value)(value))


def _load_handler(reference: str) -> type:
    module_name, _, attribute = reference.partition(":")
    module = importlib.import_module(module_name)
    return getattr(module, attribute)


def _root_option_given(argv: list[str]) -> bool:
    """Whether ``--root`` was supplied, distinguishing it from the default."""
    return any(token == "--root" or token.startswith("--root=") for token in argv)


def _validate_selectors(args: Any) -> None:
    cmd_parts = ["deskops", args.command]
    subject = getattr(args, "subject", None)
    if subject:
        cmd_parts.append(subject)
    elif getattr(args, "atoms_command", None):
        cmd_parts.append(args.atoms_command)
    elif getattr(args, "promote_command", None):
        cmd_parts.append(args.promote_command)

    cmd_str = " ".join(cmd_parts)

    selector_fields = {
        "selector": "selector",
        "doc_id": "selector",
        "task_id": "task selector",
        "pill": "pill selector",
        "task": "task selector",
    }

    for field, label in selector_fields.items():
        if hasattr(args, field):
            val = getattr(args, field)
            if val is not None and isinstance(val, str):
                if not val.strip():
                    raise ValueError(f"{cmd_str}: {label} cannot be empty or whitespace-only")


class CLI:
    """Main CLI dispatcher for deskops."""

    debug = False

    def run(self, argv: Any = None) -> int:
        bootstrap = SLDBBootstrap()
        raw_argv = list(sys.argv[1:] if argv is None else argv)
        root_explicit = _root_option_given(raw_argv)
        args, exit_code = self._parse_argv(argv)
        if exit_code is not None:
            return exit_code
        assert args is not None  # for type checkers; _parse_argv pairs args with no exit code

        _validate_selectors(args)
        args._deskops_root_explicit = root_explicit
        command = self._resolve_command(args)

        if command.deprecated_for is not None:
            render_deprecation(command.deprecated_for)

        self._apply_test_root_override(args, mutates=command.mutates, root_explicit=root_explicit)
        self._apply_resolved_context(args)
        root_error = self._check_root_directory(args, raw_argv)
        if root_error is not None:
            return root_error
        return self._dispatch(command, args, bootstrap)

    def _parse_argv(self, argv: Any) -> tuple[Any, int | None]:
        """Parse ``argv``; on argparse's SystemExit, pair None with the exit code to return."""
        try:
            args = _parser().parse_args(argv)
        except SystemExit as exc:
            if isinstance(exc.code, int):
                return None, exc.code
            return None, 0 if exc.code is None else 1
        _fresh_containers(args)
        self.debug = bool(getattr(args, "debug", False))
        return args, None

    @staticmethod
    def _resolve_command(args: Any) -> Any:
        """The registry command for the parsed path, or a UsageError naming it."""
        command_path = getattr(args, "_deskops_command_path", None)
        if command_path is None:
            raise UsageError(f"Unknown command: {args.command}")
        try:
            return command_for_path(command_path)
        except KeyError as exc:
            raise UsageError(f"Unknown command: {' '.join(command_path)}") from exc

    @staticmethod
    def _apply_resolved_context(args: Any) -> None:
        """Write the resolved root/store back onto the parsed args."""
        resolved_root, resolved_store = resolve_context(args)
        if hasattr(args, "root"):
            args.root = str(resolved_root)
        if hasattr(args, "store") and resolved_store is not None and not getattr(args, "store", None):
            args.store = str(resolved_store)

    @staticmethod
    def _check_root_directory(args: Any, raw_argv: list[str]) -> int | None:
        """Exit code when a supplied --root is not a directory, else None.

        An optional --root (message/inbox) leaves the attribute present but
        None; only validate it when a value was actually supplied.
        """
        if getattr(args, "root", None) is None:
            return None
        root_path = Path(args.root).resolve()
        if root_path.exists() and root_path.is_dir():
            return None
        message = f"Provided --root is not a valid directory: {args.root}"
        if requested_format(raw_argv) == "json":
            return render_error(message, "json", type_name="DomainError")
        print(f"Error: {message}", file=sys.stderr)
        return 1

    def _dispatch(self, command: Any, args: Any, bootstrap: SLDBBootstrap) -> int:
        """Run the command's handler, inside a read session for read-only commands."""
        if command.path[0] in _DEFAULT_PYTHONPATH_COMMANDS:
            self._apply_default_pythonpath(args, bootstrap)
        if not command.mutates and getattr(args, "root", None) is not None:
            from deskops.operations import doc_access

            with doc_access.desk_read_session(Path(args.root).resolve()):
                return _load_handler(command.handler)().run(args)
        return _load_handler(command.handler)().run(args)

    def _apply_test_root_override(self, args: Any, *, mutates: bool, root_explicit: bool) -> None:
        """Redirect a mutating command to the configured sandbox root.

        Only applies when the registry marks the command ``mutates`` and the
        caller did not pass ``--root`` explicitly. It rewrites the root; it
        never refuses the invocation.
        """
        if root_explicit or not mutates:
            return
        if not hasattr(args, "root"):
            return

        from deskops.core.config import DeskConfig

        # Authoritative precedence for test-root selection:
        # explicit CLI flag > DESKOPS_TEST_ROOT env > config.local.json > config.json > defaults.
        original_root = find_context_root()
        desk_root = original_root / "desk"

        test_root = os.environ.get("DESKOPS_TEST_ROOT", "").strip()

        config = DeskConfig.load(desk_root)

        if test_root:
            target_root = test_root
        elif config.sandbox.enabled and config.sandbox.sandbox_root:
            target_root = config.sandbox.sandbox_root
        else:
            return

        root_path = Path(target_root).resolve()
        root_path.mkdir(parents=True, exist_ok=True)
        args.root = str(root_path)
        args._deskops_root_override = True

    def _apply_default_pythonpath(self, args: Any, bootstrap: SLDBBootstrap) -> None:
        if not hasattr(args, "pythonpath"):
            return
        if args.pythonpath:
            return
        args.pythonpath = bootstrap.default_pythonpath()


def _error_parts(exc: BaseException) -> tuple[int, str, str, str, Any]:
    """One (code, type, message, display text, stream) tuple for every failure."""

    from pydantic import ValidationError
    from sldb.api import SLDBRuleViolationError, SLDBStoreError

    if isinstance(exc, DeskopsError):
        stream = sys.stdout if isinstance(exc, UsageError) else sys.stderr
        return exc.exit_code, type(exc).__name__, str(exc), str(exc), stream
    if isinstance(exc, FileNotFoundError):
        return 1, type(exc).__name__, str(exc), f"File not found: {exc}", sys.stderr
    if isinstance(exc, KeyError):
        return 1, type(exc).__name__, str(exc), f"Missing required field: {exc}", sys.stderr
    if isinstance(exc, ValidationError):
        return 1, type(exc).__name__, str(exc), f"Validation error:\n{exc}", sys.stderr
    if isinstance(exc, SLDBRuleViolationError):
        return 1, type(exc).__name__, str(exc), "Refused by the store's rules:\n" + _violations(exc), sys.stderr
    if isinstance(exc, ValueError):
        return 1, type(exc).__name__, str(exc), f"Invalid value: {exc}", sys.stderr
    if isinstance(exc, SLDBStoreError):
        return 1, type(exc).__name__, str(exc), f"Store error: {exc}", sys.stderr
    display = f"Unexpected error: {type(exc).__name__}: {exc} (rerun with --debug for the traceback)"
    return 3, type(exc).__name__, str(exc), display, sys.stderr


def _violations(exc: Any) -> str:
    """Each `on_write` finding sldb refused the write with, and its fix when it has one."""
    lines = []
    for finding in exc.findings:
        lines.append(f"- {finding.code}: {finding.what}")
        if getattr(finding, "fix", ""):
            lines.append(f"  fix: {finding.fix}")
        hint = _deskops_hint(str(finding.code))
        if hint:
            lines.append(f"  deskops: {hint}")
    return "\n".join(lines)


TAG_NAMESPACE_RULE = "rules/builtin:tag_namespace:"


def _deskops_hint(code: str) -> str:
    """The deskops command that resolves a finding, when deskops owns one (sldb's fix names the store file)."""
    if code.startswith(TAG_NAMESPACE_RULE):
        namespace = code[len(TAG_NAMESPACE_RULE) :]
        return (
            f'deskops atoms add-namespace {namespace} --meaning "..." --use-when "..." '
            '--do-not-use-when "..." declares it (store.yaml and the namespace catalog), no hand edit'
        )
    return ""


def main(argv: Any = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    fmt = requested_format(raw_argv)
    cli = CLI()
    try:
        return cli.run(argv)
    except SystemExit:
        raise
    except BaseException as exc:
        code, type_name, message, display, stream = _error_parts(exc)
        if fmt == "json":
            return render_error(message, "json", code=code, type_name=type_name)
        if code == 3 and getattr(cli, "debug", False):
            traceback.print_exc()
        print(display, file=stream)
        return code


if __name__ == "__main__":
    sys.exit(main())
