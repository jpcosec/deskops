"""Declarative registry of every deskops CLI command.

The parser in :mod:`deskops.surfaces.cli.parser` only walks this data; it declares no
command itself. Each command appears exactly once, with its full path, help
text, arguments, handler, and whether it can mutate desk state.

Argument order, help text, descriptions, epilogs, and formatter choice are
all part of the CLI contract (the ``--help`` goldens that pinned them byte by
byte were retired with the layered test suite; see ``tests/README.md``).
"""

from __future__ import annotations

import functools
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sldb.api import store_project_root as project_root

from deskops.core.errors import UsageError
from deskops.operations import ARTIFACT_SUBJECTS, find_context_root, find_local_store
from deskops.surfaces.cli.model_introspection import DEFAULT_FACTORY, REQUIRED, artifact_model_fields, model_cli_fields

ROOT_DESCRIPTION = "deskops: Workflow-domain layer for the hum-ecosystem."
ROOT_EPILOG = """
Typical flow:
  deskops bootstrap
  deskops init .
  deskops add task --root . --title "Fix thing" --goal "..." --scope "..." --validation "pytest" --task-type task.code
  deskops list tasks --root .
  deskops show task task-fix-thing --root .
  deskops advance task task-fix-thing --root .

A task's type declares how it closes; without --task-type the type is task.code.
When the work is done and the task's references carry that evidence, close it with
`deskops closeout commit --root . --task task-fix-thing --no-run --reason "..."`
(or --run-dir for a subagent run); it verifies the declared evidence first and
makes the closing commit. `deskops doctor --root .` checks the desk afterwards.

Run `deskops faq` for first-use questions; the full walkthrough is docs/quickstart.md
in the deskops repository.
""".strip()

SELECTOR_HELP = "Selectors accept an exact id, filename, stem, or unique slug fragment where supported."

EDIT_TASK_EPILOG = """
Examples:
  deskops edit task task-fix-thing goal "Updated goal" --root .
  deskops edit task desk/drawer/tasks/<item>.md scope "Updated scope" --root .

A task selector may also be a desk/... path, relative to the repository root or absolute;
it names the task or drawer item whose file stem it ends in.
""".strip()


@dataclass(frozen=True, slots=True)
class Arg:
    """One parser argument. Args sharing ``group`` share an exclusive group."""

    flags: tuple[str, ...]
    kwargs: dict[str, Any] = field(default_factory=dict)
    group: str | None = None
    group_required: bool = False


@dataclass(frozen=True, slots=True)
class Command:
    """One command path. ``handler`` is a dotted ``module:attribute`` path."""

    path: tuple[str, ...]
    help: str
    args: tuple[Arg, ...]
    handler: str
    mutates: bool
    epilog: str | None = None
    description: str | None = None
    raw_text: bool = False
    subcommand_dest: str | None = None
    deprecated_for: tuple[str, ...] | None = None


def A(flags: str | tuple[str, ...], **kwargs: Any) -> Arg:
    """Shorthand for an argument declaration."""

    normalized = (flags,) if isinstance(flags, str) else tuple(flags)
    group = kwargs.pop("group", None)
    group_required = kwargs.pop("group_required", False)
    return Arg(
        flags=normalized,
        kwargs=dict(kwargs),
        group=group,
        group_required=group_required,
    )


ROOT_ARG = A("--root", default=".", help="Target repository root.")
ROOT_ARG_NO_PERIOD = A("--root", default=".", help="Target repository root")
ROOT_ARG_MESSAGE = A("--root", default=None, help="Repository root whose desk/ holds the inbox")
ROOT_ARG_WHOAMI = A("--root", default=".", help="Repository root to identify")
DESK_ROOT_ARG = A("--desk-root", help="Desk root directory override; defaults to the active project desk")
STORE_ARG = A("--store", help="Store path used to resolve the target project root for the default desk")
REPO_ARG = A("--repo", help="Target a registered repository name in the ecosystem")
PYTHONPATH_ARG = A(
    "--pythonpath",
    help="Project path used when auto-tracking messages through the registered model",
)
OUTPUT_FORMAT_ARG = A("--format", choices=("text", "json"), default="text", help="Output format.")
OUTPUT_FORMAT_YAML_ARG = A("--format", choices=("text", "json", "yaml"), default="text", help="Output format.")
HERDR_ARG = A("--herdr", default="herdr", help="Herdr executable.")
RUNTIME_ROOT_ARG = A("--root", default=".", help="Target repository root.")


def _add_subject_help(subject: str) -> str:
    if subject == "repository":
        return (
            "Create a local repository artifact doc; use 'deskops repo register' for canonical ecosystem registration."
        )
    article = "an" if subject[:1] in "aeiou" else "a"
    return f"Create {article} {subject} artifact."


def _atom_type_fields(fields: list[Any]) -> list[Any]:
    """Fields the atom types add to the atom model (its own flags come with --atom-type)."""
    from deskops.core.models import ATOM_TYPE_MODELS

    known = {fmeta.name for fmeta in fields}
    extra = []
    for type_model in ATOM_TYPE_MODELS.values():
        for fmeta in model_cli_fields(type_model):
            if fmeta.name not in known and fmeta.name != "atom_type":
                known.add(fmeta.name)
                extra.append(fmeta)
    return extra


def _atom_type_arg() -> Arg:
    from deskops.core.models import ATOM_TYPE_MODELS

    return A(
        "--atom-type",
        choices=tuple(sorted(ATOM_TYPE_MODELS)),
        help=(
            "Create a typed atom: its model adds the fields of the type "
            "(atom.adr: decided-on, decided-by, context, consequences, alternatives, "
            "supersedes, partial-supersedes, superseded-section, references, status)."
        ),
    )


def _field_to_arg(fmeta: Any) -> Arg:
    """One model field as a parser arg. No model field is argparse-required: --from-yaml may
    supply it, and the model validates what the payload still misses."""
    kwargs: dict[str, object] = {"required": False, "help": fmeta.help}
    if fmeta.is_list:
        kwargs["action"] = "extend"
        kwargs["nargs"] = "+"
        kwargs["default"] = []
    if fmeta.choices:
        kwargs["choices"] = fmeta.choices
    # Carry the default if set (but not sentinel values)
    if fmeta.default is not None and fmeta.default not in (DEFAULT_FACTORY, REQUIRED):
        kwargs["default"] = fmeta.default
    flags = (fmeta.cli_option, "--conv") if fmeta.name == "conversation_ref" else fmeta.cli_option
    return A(flags, **kwargs)


def _add_subject_args(artifact_id: str, subject: str, model: type | None) -> list[Arg]:
    args = [ROOT_ARG, A("--from-yaml", help=f"Load the {subject} payload from a YAML file.")]
    if model is None:
        return args
    fields = list(model_cli_fields(model, include_special=artifact_id in {"artifact.task"}))
    if artifact_id == "artifact.atom":
        # An atom type only adds fields (deskops/models/adr.py): its own flags come with --atom-type.
        args.append(_atom_type_arg())
        fields.extend(_atom_type_fields(fields))
    args.extend(_field_to_arg(fmeta) for fmeta in fields)
    return args


def _add_subject_command(artifact_id: str, meta: dict[str, Any], model: type | None) -> Command:
    subject = str(meta["subject"])
    help_text = _add_subject_help(subject)
    return Command(
        path=("add", subject),
        help=help_text,
        args=tuple(_add_subject_args(artifact_id, subject, model)),
        handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
        mutates=True,
        epilog=_add_subject_example(subject, model),
        description=help_text,
        raw_text=True,
    )


def _add_subject_commands() -> list[Command]:
    """``deskops add <artifact>`` generated from the Pydantic models."""
    models = artifact_model_fields()
    commands = []
    for artifact_id, meta in ARTIFACT_SUBJECTS.items():
        # Reviews are receipts written by `deskops review` (GC03), never created through
        # the generic add surface; `edit review`/`show review`/`list reviews` still exist.
        if meta.get("create") is False:
            continue
        commands.append(_add_subject_command(artifact_id, meta, models.get(artifact_id)))
    return commands


# Sample values for the generated ``deskops add <subject>`` example, by field
# name. Any other required field is shown as "..."; enum fields show their
# first choice. The example must run as printed.
_EXAMPLE_VALUES: dict[str, str] = {
    "title": "Example",
    "name": "example",
    "created_at": "2026-01-01T00:00:00",
}


def _add_subject_example(subject: str, model: type | None) -> str | None:
    """The ``Example:`` epilog, built from the model's required fields."""

    if model is None:
        return None
    parts = [f"deskops add {subject} --root ."]
    for fmeta in model_cli_fields(model):
        if not fmeta.is_required:
            continue
        if fmeta.choices:
            value = fmeta.choices[0]
        else:
            value = _EXAMPLE_VALUES.get(fmeta.name, "...")
        parts.append(f'{fmeta.cli_option} "{value}"')
    return "Example:\n  " + " ".join(parts)


def _list_subject_commands() -> list[Command]:
    commands: list[Command] = []
    for meta in ARTIFACT_SUBJECTS.values():
        kind = str(meta["list_subject"])
        args = [ROOT_ARG]
        if kind == "atoms":
            args.append(
                A(
                    "--axis-value",
                    help="Filter atoms by the configured atom_folder_axis namespace value (e.g. licitaciones).",
                )
            )
            args.append(
                A(
                    "--conv",
                    help="Filter atoms by conversation thread: conversation_ref equal to it or starting with "
                    "'<thread>/'.",
                )
            )
            args.append(
                A(
                    "--type",
                    dest="atom_type",
                    help="List only the atoms of this type (atom.adr); a typed list shows by default only those in "
                    "force (accepted).",
                )
            )
            args.append(A("--all", action="store_true", help="With --type, also list the superseded ones."))
        args.append(OUTPUT_FORMAT_ARG)
        commands.append(
            Command(
                path=("list", kind),
                help=f"List {kind}.",
                args=tuple(args),
                handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
                mutates=False,
            )
        )
    return commands


def _edit_subject_commands() -> list[Command]:
    subjects = ["task", *[str(meta["subject"]) for meta in ARTIFACT_SUBJECTS.values()]]
    return [
        Command(
            path=("edit", subject),
            help=f"Edit one {subject} field.",
            args=(
                A("selector", help=f"{subject.capitalize()} selector. {SELECTOR_HELP}"),
                A("field", help="Model field name to update; hyphens are accepted for underscores."),
                A("value", help="New field value, parsed like an SLDB field value."),
                ROOT_ARG,
                OUTPUT_FORMAT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
            mutates=True,
            epilog=EDIT_TASK_EPILOG if subject == "task" else None,
            raw_text=subject == "task",
        )
        for subject in subjects
    ]


def _show_subject_commands() -> list[Command]:
    commands: list[Command] = [
        Command(
            path=("show", "task"),
            help="Show one actionable task by selector.",
            args=(
                A("task_id", help=f"Task selector. {SELECTOR_HELP}"),
                ROOT_ARG,
                OUTPUT_FORMAT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
            mutates=False,
            epilog=f"Example:\n  deskops show task task-fix-thing --root .\n\n{SELECTOR_HELP}",
            raw_text=True,
        )
    ]
    for meta in ARTIFACT_SUBJECTS.values():
        subject = str(meta["subject"])
        commands.append(
            Command(
                path=("show", subject),
                help=f"Show one {subject} by selector.",
                args=(
                    A("doc_id", help=f"{subject.capitalize()} selector. {SELECTOR_HELP}"),
                    ROOT_ARG,
                    OUTPUT_FORMAT_ARG,
                ),
                handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
                mutates=False,
            )
        )
    return commands


def _operation_shared_commands() -> list[Command]:
    """The ``add/edit/bind/next/list/show/advance`` command group."""

    commands: list[Command] = [
        Command(
            path=("add",),
            help="Create desk workflow artifacts from modeled templates.",
            args=(),
            handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
            mutates=True,
            epilog=(
                "\n"
                "Examples:\n"
                '  deskops add task --root . --title "Fix thing" --goal "..." --scope "..." --validation '
                '"pytest" --task-type task.code\n'
                '  deskops add task --root . --title "Document the API" --goal "..." --scope "..." '
                "--task-type task.docs\n"
                '  deskops add pill --root . --title "Guardrail: Keep layers clean" --what "..." --why "..." '
                '--when "..." --where "..." --how "..." --how-not "..."\n'
                "\n"
                "A task's closeout evidence is declared by its type; see `deskops add task --help`.\n"
            ).strip(),
            raw_text=True,
            subcommand_dest="subject",
        ),
        Command(
            path=("add", "task"),
            help="Create an actionable task bundle.",
            args=(
                A("payload", nargs="?", help="Inline JSON payload for the task."),
                A("--from-yaml", help="Load the task payload from a YAML file."),
                ROOT_ARG,
                A("--title", help="Task title"),
                A("--why", help="Rationale or business driver"),
                A("--goal", help="Task goal"),
                A("--scope", help="Task scope"),
                A("--implementation-path", help="Implementation path"),
                A("--done-when", help="Task completion rule"),
                A(
                    "--from-drawer",
                    help="Drawer file this task is authored from (path, stem, or slug fragment). "
                    "Recorded in the task's from_drawer field; the drawer file is kept for manual cleanup.",
                ),
                A(
                    "--validation",
                    action="extend",
                    nargs="+",
                    default=[],
                    help="Validation command or assertion; repeat or space-separate as needed.",
                ),
                A(
                    "--depends-on",
                    action="extend",
                    nargs="+",
                    default=[],
                    help="Task identifiers that must complete first; repeat or space-separate as needed.",
                ),
                A(
                    "--task-type",
                    help="Workflow task type; one of the registered types (task.code, task.docs, "
                    "task.debug, task.refactor, task.decision, task.aggregate, task.external, plus any "
                    "desk-local type registered from desk/models/*.py). Defaults to task.code.",
                ),
                A(
                    "--evidence",
                    action="extend",
                    nargs="+",
                    default=[],
                    help="Closeout evidence kinds: tests, commit, atom, materialization, document, external. "
                    "The task type declares its own evidence as a floor; --evidence may only add kinds, "
                    "never remove one the type requires.",
                ),
                A(
                    "--inherits-from",
                    action="extend",
                    nargs="+",
                    default=[],
                    help="Task identifiers that provide inherited workflow context; repeat or space-separate as "
                    "needed.",
                ),
                A(
                    "--atom",
                    action="extend",
                    nargs="+",
                    default=[],
                    help="Workflow or knowledge atom refs bound to the task; repeat or space-separate as needed.",
                ),
                A(
                    "--inherit-acceptance-context",
                    action="store_true",
                    help="Inherit validation and done-when context from tasks listed in --inherits-from.",
                ),
                A(
                    "--pointers",
                    action="extend",
                    nargs="+",
                    default=[],
                    help="Where this applies: 'doc:<Model>:<id>', 'tag:<namespace>:<value>' or "
                    "'code:<path>::<qualified_name>'; repeat or space-separate as needed.",
                ),
            ),
            handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
            mutates=True,
            epilog="""
Examples:
  deskops add task --root . --title "Fix thing" --goal "..." --scope "..." --validation "pytest" --task-type task.code
  deskops add task --root . --title "Document the API" --goal "..." --scope "..." --task-type task.docs

The task type declares how the task closes; --evidence only adds kinds to the type's
floor. Without --task-type the type is task.code.
""".strip(),
            raw_text=True,
        ),
        *_add_subject_commands(),
        Command(
            path=("edit",),
            help="Update one field on a modeled desk artifact.",
            args=(),
            handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
            mutates=True,
            epilog=f"""
Examples:
  deskops edit task task-fix-thing goal "Updated goal" --root .
  deskops edit pill pill-keep-layers-clean how-not "Do not bypass the guardrail." --root .

Values are parsed with SLDB's field-value parser and the document is re-rendered through its model.
{SELECTOR_HELP}
""".strip(),
            raw_text=True,
            subcommand_dest="subject",
        ),
        *_edit_subject_commands(),
        Command(
            path=("bind",),
            help="Bind workflow context artifacts to tasks.",
            args=(),
            handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
            mutates=True,
            epilog=f"""
Examples:
  deskops bind pill task-fix-thing pill-phase-gate --root .

This updates the task's modeled `pills` list through the deskops artifact layer.
{SELECTOR_HELP}
""".strip(),
            raw_text=True,
            subcommand_dest="subject",
        ),
        Command(
            path=("bind", "pill"),
            help="Bind one pill to one task.",
            args=(
                A("task", help=f"Task selector. {SELECTOR_HELP}"),
                A("pill", help=f"Pill selector. {SELECTOR_HELP}"),
                ROOT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
            mutates=True,
            epilog=f"""
Example:
  deskops bind pill task-fix-thing pill-phase-gate --root .

{SELECTOR_HELP}
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("next",),
            help="Show the next valid workflow action for a task without mutating it.",
            args=(
                A("task_id", nargs="?", help=f"Task selector. {SELECTOR_HELP}"),
                ROOT_ARG,
                A(
                    "--diagram",
                    action="store_true",
                    help="Render the workflow state machine as Mermaid from its source spec.",
                ),
                A(
                    "--why",
                    action="store_true",
                    help="Explain why this task and these actions were selected.",
                ),
                A(
                    "--host",
                    help="Without a task selector, only consider board tasks tagged host:<value> "
                    "(--host none: tasks without a host tag). Alias of --tag host:<value>.",
                ),
                A(
                    "--tag",
                    action="append",
                    default=None,
                    metavar="NAMESPACE:VALUE",
                    dest="tag",
                    help="Only consider board tasks carrying this tag (repeatable, AND; "
                    "NAMESPACE:none: tasks without any tag of that namespace). The namespace "
                    "must be declared in the store.",
                ),
            ),
            handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
            mutates=False,
            epilog="""
Examples:
  deskops next task-fix-thing --root .
  deskops next --diagram
  deskops next --host robocop2 --root .
  deskops next --tag owner:jp --root .
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("list",),
            help="List desk workflow artifacts.",
            args=(),
            handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
            mutates=False,
            epilog="""
Examples:
  deskops list tasks --root .
  deskops list pills --root .
  deskops list atoms --root .
""".strip(),
            raw_text=True,
            subcommand_dest="subject",
        ),
        Command(
            path=("list", "tasks"),
            help="List actionable tasks.",
            args=(
                ROOT_ARG,
                A(
                    "--include-repos",
                    action="store_true",
                    help="Also list tasks routed by registered sibling repositories' desk/tasks/Board.md files.",
                ),
                A(
                    "--host",
                    help="Only list tasks tagged host:<value> (--host none: tasks without a host tag). "
                    "Alias of --tag host:<value>.",
                ),
                A(
                    "--tag",
                    action="append",
                    default=None,
                    metavar="NAMESPACE:VALUE",
                    dest="tag",
                    help="Only list tasks carrying this tag (repeatable, AND; "
                    "NAMESPACE:none: tasks without any tag of that namespace). The namespace "
                    "must be declared in the store.",
                ),
                OUTPUT_FORMAT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
            mutates=False,
        ),
        *_list_subject_commands(),
        Command(
            path=("show",),
            help="Show one desk workflow artifact by selector.",
            args=(),
            handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
            mutates=False,
            epilog=f"""
Examples:
  deskops show task task-fix-thing --root .
  deskops show pill pill-keep-layers-clean --root .

{SELECTOR_HELP}
""".strip(),
            raw_text=True,
            subcommand_dest="subject",
        ),
        *_show_subject_commands(),
        Command(
            path=("advance",),
            help="Advance an operational artifact through the desk's lifecycle graph.",
            args=(),
            handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
            mutates=True,
            epilog=(
                "\n"
                "Example:\n"
                "  deskops advance task task-fix-thing --root .\n"
                "\n"
                "Advancement fires the first lifecycle transition (an sldb RelationDoc between rituals) "
                "whose condition holds for the task.\n"
                f"{SELECTOR_HELP}\n"
            ).strip(),
            raw_text=True,
            subcommand_dest="subject",
        ),
        Command(
            path=("advance", "task"),
            help="Advance one actionable task through the desk's lifecycle graph.",
            args=(
                A("task_id", help=f"Task selector. {SELECTOR_HELP}"),
                A(
                    "--back",
                    action="store_true",
                    help="Take the manual transition back (ritual-testing to ritual-execution) instead of advancing; "
                    "needs --reason.",
                ),
                A("--reason", help="Why the task goes back; recorded in history. Only with --back."),
                ROOT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.operations:OperationsCLI",
            mutates=True,
            epilog=(
                "\n"
                "Example:\n"
                "  deskops advance task task-fix-thing --root .\n"
                '  deskops advance task task-fix-thing --back --reason "blocked: needs a design decision" '
                "--root .\n"
                "\n"
                "Advancement fires the first lifecycle transition (an sldb RelationDoc between rituals) "
                "whose condition holds for the task.\n"
                "--back takes only the manual transitions (attributes.manual: true) leaving the task's node.\n"
                f"{SELECTOR_HELP}\n"
            ).strip(),
            raw_text=True,
        ),
    ]
    return commands


def _message_target_args(*, root_arg: Arg, repo: bool = True) -> list[Arg]:
    args = [
        root_arg,
        DESK_ROOT_ARG,
        STORE_ARG,
    ]
    if repo:
        args.append(REPO_ARG)
    args.extend([PYTHONPATH_ARG, OUTPUT_FORMAT_YAML_ARG])
    return args


def _commands_part_1() -> list[Command]:
    return [
        Command(
            path=("about",),
            help="Print a short overview of deskops and its first-use commands.",
            args=(),
            handler="deskops.surfaces.cli.commands.core:AboutCLI",
            mutates=False,
        ),
        Command(
            path=("config",),
            help="Write desk configuration in desk/config.local.json (--local) or desk/config.json (--shared).",
            args=(),
            handler="deskops.surfaces.cli.commands.config:ConfigCLI",
            mutates=True,
            epilog="""
Examples:
  deskops config set --local dispatch.workspace /mnt/ssd/proyectos/SLDB_1 --root .
  deskops config set --local integrate.push_env.GIT_CONFIG_VALUE_1 '...' --root .
  deskops config set --shared closeout_test_patterns '["*_test.go"]' --root .

Machine paths and credentials go to the unversioned desk/config.local.json (--local); the versioned
desk/config.json (--shared) keeps only what is the same on every machine (branch, mode, remote_url
without credentials, timeouts, retry_exit_codes, closeout_test_patterns). When both files set a key,
desk/config.local.json wins. `deskops doctor` alerts on any absolute path or credential.helper left
in desk/config.json, and a --shared write refuses them.
""".strip(),
            raw_text=True,
            subcommand_dest="config_command",
        ),
        Command(
            path=("config", "set"),
            help="Set one dotted key in desk/config.local.json (--local) or desk/config.json (--shared), validated as a DeskConfig.",
            args=(
                A("key", help="Dotted config key, e.g. dispatch.workspace or integrate.tests_lock"),
                A("value", help="JSON value (e.g. 600, '[3]', '{\"a\": 1}'); anything else is a string"),
                A(
                    "--local",
                    action="store_true",
                    help="Write desk/config.local.json (not versioned) instead of desk/config.json",
                ),
                A(
                    "--shared",
                    action="store_true",
                    help="Write the versioned desk/config.json (same on every machine, e.g. "
                    "closeout_test_patterns); desk/config.local.json still wins when it sets the same key",
                ),
                ROOT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.config:ConfigCLI",
            mutates=True,
        ),
        Command(
            path=("doctor",),
            help="Detect and repair common broken desk states safely.",
            description=(
                "Check the desk and report two kinds of findings: errors, which break the desk\n"
                "(exit 1), and alerts, which only mean the store moved under an expected change\n"
                "(always printed, exit 0). Alerts are registered with `deskops desk update --apply`."
            ),
            raw_text=True,
            args=(
                ROOT_ARG,
                A(
                    "--repair",
                    action="store_true",
                    help="Attempt non-destructive repairs of errors; alerts are left alone.",
                ),
            ),
            handler="deskops.surfaces.cli.commands.doctor:DoctorCLI",
            mutates=True,
        ),
        Command(
            path=("status",),
            help="Deprecated alias for `deskops doctor`.",
            args=(ROOT_ARG,),
            handler="deskops.surfaces.cli.commands.doctor:DoctorCLI",
            mutates=False,
            deprecated_for=("doctor",),
        ),
        Command(
            path=("faq",),
            help="Browse the first-use FAQ by question.",
            args=(
                A(
                    "question",
                    nargs="?",
                    help="Question index, slug, or text fragment. Omit to list available questions.",
                ),
                OUTPUT_FORMAT_YAML_ARG,
                A(
                    "--faq-path",
                    default="docs/faq.md",
                    help="FAQ markdown path (default: docs/faq.md; when it does not exist, "
                    "the FAQ packaged with deskops at data/faq.md is used)",
                ),
            ),
            handler="deskops.surfaces.cli.commands.faq:FAQCLI",
            mutates=False,
        ),
        Command(
            path=("bootstrap",),
            help="Install or repair sldb and register deskops models in the global store.",
            args=(),
            handler="deskops.surfaces.cli.commands.core:BootstrapCLI",
            mutates=True,
        ),
        Command(
            path=("init",),
            help="Initialize a local .sldb store and scaffold desk/ if needed.",
            args=(
                A("path", nargs="?", default=".", help="Target repository path"),
                A("--id", help="Project identity to write in desk/config.json (default: the folder name)"),
            ),
            handler="deskops.surfaces.cli.commands.core:InitCLI",
            mutates=True,
        ),
        Command(
            path=("message",),
            help="Send, list, read, or acknowledge cross-desk messages.",
            args=(),
            handler="deskops.surfaces.cli.commands.message:MessageCLI",
            mutates=True,
            epilog="""
Examples:
  deskops message send "Need follow-up" --to sibling-repo --title "Follow-up"
  deskops message list --root .
  deskops message read 20260614-cli-help --root .
  deskops message ack 20260614-cli-help --root .
  deskops message wake --root . --note 20260614-cli-help

read/ack selector: filename, stem, or unique slug fragment.
""".strip(),
            raw_text=True,
            subcommand_dest="message_command",
        ),
        Command(
            path=("message", "send"),
            help="Send a message to a project desk.",
            args=(
                A("body", help="Message body"),
                A("--title", help="Short title for the message"),
                A(
                    "--kind",
                    choices=("unclear", "suggestion", "alert"),
                    default="suggestion",
                    help="Type of message to send",
                ),
                A("--to", dest="repo", help="Target a registered repository name in the ecosystem"),
                A(
                    "--conv",
                    dest="conversation_ref",
                    help="Conversation reference of the message: '<thread>/<message id>' or '<thread>'",
                ),
                A(
                    "--from",
                    dest="sender",
                    help="Override the resolved sender identity with a registered project id",
                ),
                *_message_target_args(root_arg=ROOT_ARG_MESSAGE, repo=False),
            ),
            handler="deskops.surfaces.cli.commands.message:MessageCLI",
            mutates=True,
        ),
        Command(
            path=("message", "wake"),
            help="Wake the desk's scion identity for a note (exit 3 when the memory gate blocks).",
            args=(
                A("--note", help="Note id; defaults to the newest note in the inbox"),
                *_message_target_args(root_arg=ROOT_ARG_MESSAGE),
            ),
            handler="deskops.surfaces.cli.commands.message:MessageCLI",
            mutates=False,
        ),
        Command(
            path=("message", "list"),
            help="List received messages.",
            args=(
                *_message_target_args(root_arg=ROOT_ARG_MESSAGE),
                A("--limit", type=int, default=20, help="Limit listed messages"),
            ),
            handler="deskops.surfaces.cli.commands.message:MessageCLI",
            mutates=False,
        ),
        Command(
            path=("message", "read"),
            help="Read one received message.",
            args=(
                A("selector", help="Message filename, stem, or unique slug fragment"),
                *_message_target_args(root_arg=ROOT_ARG_MESSAGE),
            ),
            handler="deskops.surfaces.cli.commands.message:MessageCLI",
            mutates=False,
        ),
        Command(
            path=("message", "ack"),
            help="Acknowledge one received message, deleting its note.",
            args=(
                A("selector", help="Message filename, stem, or unique slug fragment"),
                A(
                    "--reason",
                    default="",
                    help="Why the message is acknowledged; recorded in desk/retirements.jsonl when the note is deleted",
                ),
                *_message_target_args(root_arg=ROOT_ARG_MESSAGE),
            ),
            handler="deskops.surfaces.cli.commands.message:MessageCLI",
            mutates=True,
        ),
        Command(
            path=("queue",),
            help="Enqueue and run heavy host jobs from the repo's runs/queue.",
            args=(),
            handler="deskops.surfaces.cli.commands.queue:QueueCLI",
            mutates=True,
            epilog="""
Examples:
  deskops queue add full-suite --task task-x --transition task_hands_to_closeout --root .
  deskops queue run --root .
  deskops queue list --root . --format json
  deskops queue job set dispatch-reap retry_exit_codes '[3]' --root .
""".strip(),
            raw_text=True,
            subcommand_dest="queue_command",
        ),
        Command(
            path=("queue", "add"),
            help="Enqueue one job of a kind declared in queue_jobs.",
            args=(
                A("kind", help="Job kind declared in desk/config.json queue_jobs"),
                A("--task", default=None, help="Task id; defaults to $DESKOPS_TASK_ID"),
                A("--transition", default=None, help="Transition relation; defaults to $DESKOPS_TRANSITION"),
                ROOT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.queue:QueueCLI",
            mutates=True,
        ),
        Command(
            path=("queue", "run"),
            help="Run at most one pending job (all of them with --all).",
            args=(
                A("--all", action="store_true", help="Keep running until the queue is empty or a job fails"),
                ROOT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.queue:QueueCLI",
            mutates=True,
        ),
        Command(
            path=("queue", "job"),
            help="Edit a queue_jobs entry in desk/config.json; an undeclared kind is created.",
            args=(),
            handler="deskops.surfaces.cli.commands.queue:QueueCLI",
            mutates=True,
            subcommand_dest="queue_job_command",
        ),
        Command(
            path=("queue", "job", "set"),
            help="Set one field (run, timeout, retry_exit_codes) of a queue job in desk/config.json; an undeclared "
            "kind is created and validated as a whole.",
            args=(
                A("job", help="Job kind in queue_jobs, or a new kind to create"),
                A("field", help="Field of the job: run, timeout or retry_exit_codes"),
                A("value", help='JSON value (e.g. \'[3]\', 600, \'["sh", "-c", "x"]\'); anything else is a string'),
                ROOT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.queue:QueueCLI",
            mutates=True,
        ),
        Command(
            path=("queue", "list"),
            help="List queued jobs grouped by state.",
            args=(ROOT_ARG, OUTPUT_FORMAT_ARG),
            handler="deskops.surfaces.cli.commands.queue:QueueCLI",
            mutates=False,
        ),
        Command(
            path=("dispatch",),
            help="Launch and reap the executor and tester of one task (scion or paseo).",
            args=(),
            handler="deskops.surfaces.cli.commands.dispatch:DispatchCLI",
            mutates=True,
            epilog="""
Examples:
  deskops dispatch start executor --task task-x --root .
  deskops dispatch start tester --task task-x --root .
  deskops dispatch reap --task task-x --root .
""".strip(),
            raw_text=True,
            subcommand_dest="dispatch_command",
        ),
        Command(
            path=("dispatch", "start"),
            help="Launch the executor or tester of a task through its runtime (scion or paseo).",
            args=(
                A("agent_role", metavar="role", choices=("executor", "tester"), help="executor or tester"),
                A("--task", required=True, help="Task id"),
                A(
                    "--only-prompt",
                    action="store_true",
                    help="Write the task prompt (prompt.md) without launching any agent.",
                ),
                ROOT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.dispatch:DispatchCLI",
            mutates=True,
        ),
        Command(
            path=("dispatch", "reap"),
            help="Stop and delete the finished agents of a task.",
            args=(A("--task", required=True, help="Task id"), ROOT_ARG),
            handler="deskops.surfaces.cli.commands.dispatch:DispatchCLI",
            mutates=True,
        ),
        Command(
            path=("runs",),
            help="Register runs launched outside dispatch and list the run index.",
            args=(),
            handler="deskops.surfaces.cli.commands.runs:RunsCLI",
            mutates=True,
            epilog="""
Examples:
  deskops runs register --task task-x --mode tmux --root .
  deskops runs register --task task-x --run-dir runs/subagents/my-run --host robocop2 --root .
  deskops runs list --host robocop2 --root . --format json
""".strip(),
            raw_text=True,
            subcommand_dest="runs_command",
        ),
        Command(
            path=("runs", "register"),
            help="Append one run launched outside dispatch to runs/subagents/index.jsonl.",
            args=(
                A("--task", required=True, help="Task id the run executed against"),
                A(
                    "--run-dir",
                    default=None,
                    help="Evidence directory under runs/subagents/ (created when missing; default a new timestamped "
                    "dir).",
                ),
                A("--run-id", default=None, help="Run id (default run-<run-dir name>)."),
                A("--mode", default="external", help="How it was launched: external, herdr, tmux, manual..."),
                A("--host", default=None, help="Machine the run executes on (default this machine's hostname)."),
                A(
                    "--outcome",
                    choices=("in_progress", "success", "failure", "aborted"),
                    default="in_progress",
                    help="Run outcome.",
                ),
                A("--started-at", default=None, help="ISO 8601 start timestamp (default now)."),
                ROOT_ARG,
                OUTPUT_FORMAT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.runs:RunsCLI",
            mutates=True,
        ),
        Command(
            path=("runs", "list"),
            help="List the run index of this checkout, newest first.",
            args=(
                A("--task", default=None, help="Only runs of this task id."),
                A("--host", default=None, help="Only runs recorded on this host."),
                ROOT_ARG,
                OUTPUT_FORMAT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.runs:RunsCLI",
            mutates=False,
        ),
        Command(
            path=("test",),
            help="Run only the tests that cover what changed (the step before CI).",
            args=(),
            handler="deskops.surfaces.cli.commands.testing:TestingCLI",
            mutates=True,
            epilog="""
Examples:
  deskops test targeted --root . --base HEAD --dry-run
  deskops test targeted --task task-x --base origin/main --root .

CI and the phase integration keep running the whole suite; this is the local
pre-flight: it selects the tests of the files changed against --base (git
status included) and leaves a receipt under runs/targeted-tests/.
""".strip(),
            raw_text=True,
            subcommand_dest="test_command",
        ),
        Command(
            path=("test", "targeted"),
            help="Select by git diff/status the tests of what changed, run them, and leave a receipt.",
            args=(
                A(
                    "--base",
                    default="HEAD",
                    help="Git ref the changes are diffed against (default HEAD: uncommitted work).",
                ),
                A(
                    "--task",
                    default=None,
                    help="Task whose declared files and validation add their tests to the selection.",
                ),
                A(
                    "--receipt-dir",
                    default=None,
                    help="Receipt directory (default runs/targeted-tests/<stamp>-<task> under the root).",
                ),
                A("--dry-run", action="store_true", help="Select and write the receipt without running pytest."),
                A("--python", default=None, help="Python used to run pytest (default: this interpreter)."),
                ROOT_ARG,
                OUTPUT_FORMAT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.testing:TestingCLI",
            mutates=True,
            epilog="""
Example:
  deskops test targeted --task task-x --base origin/main --root .

Selection: a changed test covers itself; a changed module covers the tests
that import it or are named after it; a changed conftest or pytest config
selects the whole suite. Changed code with no covering test exits 3 and is
named in the receipt. Suitable as a local pre-commit hook:
  deskops test targeted --root . --base HEAD
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("integrate",),
            help="Run the gates of a closed task, or of every closed task in a Board phase (--phase), in a clean "
            "copy and push.",
            args=(
                A("--task", default=None, help="Closed task id"),
                A("--task-from-env", action="store_true", help="Take the task id from $DESKOPS_TASK_ID"),
                A("--phase", default=None, help="Board phase id: integrate all its closed tasks in one pass"),
                A("--dry-run", action="store_true", help="Run every gate but print the pushes instead of running them"),
                ROOT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.integrate:IntegrateCLI",
            mutates=True,
            epilog="""
Examples:
  deskops integrate --task task-x --root . --dry-run
  deskops integrate --task-from-env --root .
  deskops integrate --phase p1 --root .
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("mcp",),
            help="Install the deskops MCP server into a client (stdio, via `claude mcp add`).",
            args=(),
            handler="deskops.surfaces.cli.commands.mcp:McpCLI",
            mutates=True,
            epilog="""
Examples:
  deskops mcp install --root .
  deskops mcp install --root . --scope user
  deskops mcp install --root . --dry-run
""".strip(),
            raw_text=True,
            subcommand_dest="mcp_command",
        ),
        Command(
            path=("mcp", "install"),
            help="Register the stdio `python -m sldb mcp` server (deskops extension) in the client; "
            "--dry-run only prints the command.",
            args=(
                ROOT_ARG,
                A("--client", choices=("claude-code",), default="claude-code", help="MCP client to install into."),
                A("--scope", choices=("project", "user"), default="project", help="Claude Code configuration scope."),
                A("--dry-run", action="store_true", help="Print the registration command without running it."),
            ),
            handler="deskops.surfaces.cli.commands.mcp:McpCLI",
            mutates=True,
        ),
        Command(
            path=("skill",),
            help="Regenerate the deskops-workflow skill's CLI reference from the parser.",
            args=(),
            handler="deskops.surfaces.cli.commands.skill:SkillCLI",
            mutates=True,
            epilog="""
Examples:
  deskops skill build --root .
""".strip(),
            raw_text=True,
            subcommand_dest="skill_command",
        ),
        Command(
            path=("skill", "build"),
            help="Write .claude/skills/deskops-workflow/references/deskops-cli.md from the CLI parser "
            "and MCP_SURFACE; nothing in that file is hand-written.",
            args=(ROOT_ARG,),
            handler="deskops.surfaces.cli.commands.skill:SkillCLI",
            mutates=True,
        ),
    ]


def _commands_part_2() -> list[Command]:
    return [
        Command(
            path=("review",),
            help="Run and dispose cold context reviews (node, doc, preflight, bundle, status, dispose).",
            args=(),
            handler="deskops.surfaces.cli.commands.review:ReviewCLI",
            mutates=True,
            epilog="""
Examples:
  deskops review doc TaskCodeDoc:task-fix-thing --root .
  deskops review preflight task-fix-thing --root .
  deskops review bundle task-fix-thing --root .
  deskops review node desk/drawer/plans/mi-plan N01 --root .
  deskops review status task-fix-thing --root .
  deskops review dispose review-task-fix-thing-preflight-1 --verdict accepted --reason "..." --root .
  deskops review record task-fix-thing --kind reproduction --evidence runs/repro.log --reason "..." --root .

Every run writes ritual evidence under runs/subagents/<run>/context-review/<key>/<sha>/attempt-N/
and a ReviewDoc receipt under desk/reviews/. `--engine` names a RuntimeProfileDoc under desk/runtimes/
(default runtime-pi-deepseek-flash). An unchanged input is not reviewed again; `--max-attempts` (default 2)
caps good attempts per key unless --force --reason. `record` writes a reproduction, goldens or owner
receipt from evidence the operator names, without calling the model; `dispose` gives it the verdict.
`record --kind preflight|bundle --operator` writes a human receipt that says no model reviewed; it
does not activate a task: the activation rules require receipts produced by an engine. A desk without a
real model (CI scenarios, the quickstart) declares a RuntimeProfileDoc whose binary is a stub and runs
`review preflight|bundle --engine <that profile>`.
""".strip(),
            raw_text=True,
            subcommand_dest="review_command",
        ),
        Command(
            path=("review", "node"),
            help="Review the nodes of a drawer dag.yaml (contract, neighbours, and gates).",
            args=(
                A("plan_dir", help="Plan directory that contains dag.yaml (relative to --root or absolute)."),
                A("ids", nargs="*", help="Node ids to review; defaults to every node in the dag."),
                ROOT_ARG,
                A("--engine", help="RuntimeProfileDoc id under desk/runtimes (default runtime-pi-deepseek-flash)."),
                A("--max-attempts", type=int, default=2, help="Maximum good attempts per key (default 2)."),
                A("--force", action="store_true", help="Re-review even when the cap is reached; requires --reason."),
                A("--reason", help="Why this forced re-review runs; recorded in manifest.json and the ReviewDoc."),
                A("--timeout", type=int, default=900, help="Model call timeout in seconds (default 900)."),
                A("--run", help="Run directory name under runs/subagents/ (default a timestamp)."),
                OUTPUT_FORMAT_YAML_ARG,
            ),
            handler="deskops.surfaces.cli.commands.review:ReviewCLI",
            mutates=True,
            epilog="""
Example:
  deskops review node desk/drawer/plans/mi-plan N01 --root .
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("review", "doc"),
            help="Cold-review any store document (composed text plus its one-hop neighbours).",
            args=(
                A("document", help="Document as <Modelo>:<nombre> (e.g. TaskCodeDoc:task-fix-thing)."),
                ROOT_ARG,
                A("--store", help="Store directory (default: <root>/.sldb)."),
                A("--engine", help="RuntimeProfileDoc id under desk/runtimes (default runtime-pi-deepseek-flash)."),
                A("--max-attempts", type=int, default=2, help="Maximum good attempts per key (default 2)."),
                A("--force", action="store_true", help="Re-review even when the cap is reached; requires --reason."),
                A("--reason", help="Why this forced re-review runs; recorded in manifest.json and the ReviewDoc."),
                A("--timeout", type=int, default=900, help="Model call timeout in seconds (default 900)."),
                A("--run", help="Run directory name under runs/subagents/ (default a timestamp)."),
                OUTPUT_FORMAT_YAML_ARG,
            ),
            handler="deskops.surfaces.cli.commands.review:ReviewCLI",
            mutates=True,
            epilog="""
Example:
  deskops review doc TaskCodeDoc:task-fix-thing --store .sldb --root .

The reviewer receives only the composed document (sldb docs compose) and its one-hop
neighbours, and answers with the same sections as preflight. The receipt is a ReviewDoc
with kind doc and subject doc:<Modelo>:<nombre>.
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("review", "preflight"),
            help="Review a task from its TaskDoc alone (before dispatch).",
            args=(
                A("task", help="Task selector."),
                ROOT_ARG,
                A("--engine", help="RuntimeProfileDoc id under desk/runtimes (default runtime-pi-deepseek-flash)."),
                A("--max-attempts", type=int, default=2, help="Maximum good attempts per key (default 2)."),
                A("--force", action="store_true", help="Re-review even when the cap is reached; requires --reason."),
                A("--reason", help="Why this forced re-review runs; recorded in manifest.json and the ReviewDoc."),
                A("--timeout", type=int, default=900, help="Model call timeout in seconds (default 900)."),
                A("--run", help="Run directory name under runs/subagents/ (default a timestamp)."),
                OUTPUT_FORMAT_YAML_ARG,
            ),
            handler="deskops.surfaces.cli.commands.review:ReviewCLI",
            mutates=True,
            epilog="""
Example:
  deskops review preflight task-fix-thing --root .
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("review", "bundle"),
            help="Review a task with its full cold bundle (routed rituals, pills, atoms, files).",
            args=(
                A("task", help="Task selector."),
                ROOT_ARG,
                A("--engine", help="RuntimeProfileDoc id under desk/runtimes (default runtime-pi-deepseek-flash)."),
                A("--max-attempts", type=int, default=2, help="Maximum good attempts per key (default 2)."),
                A("--force", action="store_true", help="Re-review even when the cap is reached; requires --reason."),
                A("--reason", help="Why this forced re-review runs; recorded in manifest.json and the ReviewDoc."),
                A("--timeout", type=int, default=900, help="Model call timeout in seconds (default 900)."),
                A("--run", help="Run directory name under runs/subagents/ (default a timestamp)."),
                OUTPUT_FORMAT_YAML_ARG,
            ),
            handler="deskops.surfaces.cli.commands.review:ReviewCLI",
            mutates=True,
            epilog="""
Example:
  deskops review bundle task-fix-thing --root .
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("review", "status"),
            help="Compare current inputs with recorded reviews without calling the model.",
            args=(
                A(
                    "target",
                    nargs="?",
                    help="Task selector or plan directory; omit to list every key that has a review.",
                ),
                ROOT_ARG,
                OUTPUT_FORMAT_YAML_ARG,
            ),
            handler="deskops.surfaces.cli.commands.review:ReviewCLI",
            mutates=False,
            epilog="""
Example:
  deskops review status task-fix-thing --root .
  deskops review status desk/drawer/plans/mi-plan --root .
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("review", "dispose"),
            help="Write the verdict on one pending review receipt.",
            args=(
                A("review_id", help="Review id (e.g. review-task-fix-thing-preflight-1)."),
                A(
                    "--verdict",
                    choices=("accepted", "rejected", "incomplete"),
                    required=True,
                    help="Disposition verdict.",
                ),
                A("--reason", required=True, help="Why the review is disposed with this verdict."),
                ROOT_ARG,
                OUTPUT_FORMAT_YAML_ARG,
            ),
            handler="deskops.surfaces.cli.commands.review:ReviewCLI",
            mutates=True,
            epilog="""
Example:
  deskops review dispose review-task-fix-thing-preflight-1 --verdict accepted --reason "..." --root .
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("review", "record"),
            help="Record a reproduction, goldens, owner, preflight, or bundle receipt from operator evidence (no "
            "model call).",
            args=(
                A("task", help="Task selector."),
                A(
                    "--kind",
                    choices=("reproduction", "goldens", "owner", "preflight", "bundle"),
                    required=True,
                    help="Receipt kind; node comes from its own review command. A recorded preflight or bundle is a "
                    "human receipt (engine human), not a model review.",
                ),
                A(
                    "--evidence",
                    action="append",
                    default=[],
                    help="Existing file inside the root (repeatable); required for every kind but owner.",
                ),
                A("--reason", required=True, help="What the operator checked; recorded in the ReviewDoc."),
                A(
                    "--operator",
                    help="Name of the human who reviewed; required for preflight and bundle, recorded as the "
                    "receipt's actor.",
                ),
                ROOT_ARG,
                OUTPUT_FORMAT_YAML_ARG,
            ),
            handler="deskops.surfaces.cli.commands.review:ReviewCLI",
            mutates=True,
            epilog=(
                "\n"
                "Example:\n"
                "  deskops review record task-fix-thing --kind reproduction --evidence runs/repro.log "
                '--reason "..." --root .\n'
                '  deskops review record task-fix-thing --kind owner --reason "approved by the owner" --root '
                ".\n"
                '  deskops review record task-fix-thing --kind preflight --operator "Ana" --evidence '
                'desk/tasks/task-fix-thing.md --reason "read the contract; no ambiguity" --root .\n'
                "\n"
                "The receipt is a ReviewDoc with verdict pending, engine human, and input_sha256 over the "
                "sorted\n"
                "evidence files; `deskops review dispose <review-id>` writes its verdict. A preflight or "
                "bundle\n"
                'recorded by hand requires --operator and says "no model available"; it never activates a\n'
                "task: the activation rules require engine != human. Without a real model (CI scenarios, the\n"
                "quickstart), declare a stub RuntimeProfileDoc and run `deskops review preflight|bundle --engine`.\n"
            ).strip(),
            raw_text=True,
        ),
        Command(
            path=("promote",),
            help="Promote inbox notes into loose drawer candidates. Drawer items become tasks only by authoring them "
            "with `deskops add task`.",
            args=(),
            handler="deskops.surfaces.cli.commands.promote:PromoteCLI",
            mutates=True,
            epilog=f"""
Examples:
  deskops promote inbox-to-drawer-task 20260614-unclear --root .

{SELECTOR_HELP}
""".strip(),
            raw_text=True,
            subcommand_dest="promote_command",
        ),
        Command(
            path=("promote", "inbox-to-drawer-task"),
            help="Promote one inbox note into a deferred drawer task candidate. Warning: this deletes the source "
            "note, and it is not the path for notes that are work. A note that is work becomes a task with `deskops "
            "add task`, with references to the note, and then `deskops message ack <note>`.",
            args=(
                A("selector", help="Inbox filename, stem, or unique slug fragment"),
                ROOT_ARG_NO_PERIOD,
                A("--title", help="Override the drawer task title"),
            ),
            handler="deskops.surfaces.cli.commands.promote:PromoteCLI",
            mutates=True,
        ),
        Command(
            path=("drawer",),
            help="Manage deferred drawer entries.",
            args=(),
            handler="deskops.surfaces.cli.commands.drawer:DrawerCLI",
            mutates=True,
            subcommand_dest="drawer_command",
        ),
        Command(
            path=("drawer", "remove"),
            help="Remove one drawer entry (a file, an issue with its assets, or a whole plan directory), its "
            "tracking, and its bullets on the drawer board.",
            args=(
                A("selector", help=f"Drawer file selector. {SELECTOR_HELP}"),
                ROOT_ARG_NO_PERIOD,
                A(
                    "--force",
                    action="store_true",
                    help="Remove even when a task in desk/tasks/ records the entry in from_drawer.",
                ),
                A("--reason", help="Why the entry is removed; printed with the result."),
                A(
                    "--ref",
                    action="append",
                    help="Commit or file that replaces or resolves the entry; repeatable.",
                ),
            ),
            handler="deskops.surfaces.cli.commands.drawer:DrawerCLI",
            mutates=True,
        ),
        Command(
            path=("retire",),
            help="Retire one obsolete desk document that has no dedicated verb, with its reason and refs.",
            args=(
                A(
                    "path",
                    help="Path of the file under desk/ to retire (pills, inbox notes, steps, roles, runtimes, faq, "
                    "logbook, materializations, leftovers).",
                ),
                ROOT_ARG_NO_PERIOD,
                A("--reason", required=True, help="Why the document is obsolete."),
                A(
                    "--ref",
                    action="append",
                    required=True,
                    help="Commit (HEAD or an ancestor) or existing path that replaces or resolves it. Repeatable.",
                ),
                A(
                    "--force",
                    action="store_true",
                    help="Retire even when other desk or docs files still reference it.",
                ),
            ),
            handler="deskops.surfaces.cli.commands.retire:RetireCLI",
            mutates=True,
            raw_text=True,
            epilog=(
                "Example:\n"
                "  deskops retire desk/contexts/pill-old.md --root . \\\n"
                '    --reason "Describes the retired routine primitives" --ref a0e00e3\n\n'
                "Tasks, drawer entries, atoms and registry entries keep their own verbs:\n"
                "closeout, drawer remove, atoms delete, repo remove."
            ),
        ),
        Command(
            path=("issue",),
            help="Close and list desk issues.",
            args=(),
            handler="deskops.surfaces.cli.commands.issue:IssueCLI",
            mutates=True,
            subcommand_dest="issue_command",
            epilog="""
Examples:
  deskops issue close issue-empty-selector --root . --reason "Fixed by the CLI" --ref abc1234
  deskops issue list --root . --status open

Issues live under desk/issues/ or desk/drawer/issues/. Closing keeps the file and appends a ## Resolution section.
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("issue", "close"),
            help="Close one issue with its reason, keeping the file as the trace.",
            args=(
                A("selector", help=f"Issue selector. {SELECTOR_HELP}"),
                A("--reason", required=True, help="Why the issue is closing."),
                A(
                    "--ref",
                    action="extend",
                    nargs="+",
                    default=[],
                    help="Commit or path supporting the close; repeat or space-separate as needed.",
                ),
                ROOT_ARG,
                A("--force", action="store_true", help="Close again even when already closed."),
            ),
            handler="deskops.surfaces.cli.commands.issue:IssueCLI",
            mutates=True,
            epilog="""
Example:
  deskops issue close issue-empty-selector --root . --reason "Fixed by the CLI" --ref abc1234 --ref deskops/cli

Selector: issue id, filename, stem, or unique slug fragment under desk/issues/ or desk/drawer/issues/.
The issue status is set to closed and a ## Resolution section records Closed, Reason and Refs.
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("issue", "list"),
            help="List desk issues with id, status and title.",
            args=(
                ROOT_ARG,
                A(
                    "--status",
                    choices=("open", "closed", "all"),
                    default="all",
                    help="Filter issues by status group.",
                ),
            ),
            handler="deskops.surfaces.cli.commands.issue:IssueCLI",
            mutates=False,
        ),
        *_operation_shared_commands(),
        Command(
            path=("repo",),
            help="Repository registration and discovery.",
            args=(),
            handler="deskops.surfaces.cli.commands.repo:RepoCLI",
            mutates=True,
            subcommand_dest="repo_command",
        ),
        Command(
            path=("repo", "register"),
            help="Canonically register a repository in the ecosystem registry and track it in SLDB.",
            args=(
                A("name", help="Human-readable name"),
                A("path", nargs="?", help="Repository root path (relative to ecosystem root or absolute)"),
                A(
                    "--path",
                    dest="path_option",
                    help="Repository root path (relative to ecosystem root or absolute)",
                ),
                A("--id", help="Stable unique ID, defaults to slugified name"),
                A("--description", help="Markdown description"),
                A("--tags", help="Comma-separated tags"),
                A(
                    "--owns-paths",
                    dest="owns_paths",
                    help="Comma-separated globs (relative to the ecosystem root) this repo owns",
                ),
                A("--owns-topics", dest="owns_topics", help="Comma-separated topics this repo owns"),
                A("--store", help="Store path to anchor the registry"),
                A("--pythonpath", help="Python path for model resolution"),
            ),
            handler="deskops.surfaces.cli.commands.repo:RepoCLI",
            mutates=True,
            description="Canonically register a repository in the ecosystem registry and track it in SLDB.",
        ),
        Command(
            path=("repo", "whoami"),
            help="Print the canonical project identity for the current repository.",
            args=(
                ROOT_ARG_WHOAMI,
                A("--store", help="Store path to anchor the registry lookup"),
                A(
                    "--set",
                    dest="set_identity",
                    metavar="IDENTITY",
                    help="Rewrite project_identity in desk/config.json (a slug)",
                ),
            ),
            handler="deskops.surfaces.cli.commands.repo:RepoCLI",
            mutates=True,
            description="Print the canonical project identity for the current repository.",
        ),
        Command(
            path=("owner",),
            help="Print the id of the repo that owns a path or a topic.",
            args=(
                A("target", help="Path (relative to the ecosystem root or absolute) or topic"),
                ROOT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.repo:OwnerCLI",
            mutates=False,
            description="Print the id of the repo that owns a path or a topic (rc 1: nobody, rc 2: tie).",
        ),
        Command(
            path=("repo", "remove"),
            help="Remove a repository from the ecosystem registry so it can be registered again.",
            args=(
                A("selector", help=f"Repository id, file stem, or repo-<id>. {SELECTOR_HELP}"),
                ROOT_ARG,
                A("--store", help="Store path to anchor the registry lookup"),
            ),
            handler="deskops.surfaces.cli.commands.repo:RepoCLI",
            mutates=True,
            description="Remove a repository from the ecosystem registry so it can be registered again.",
        ),
    ]


def _commands_part_3() -> list[Command]:
    return [
        Command(
            path=("desk",),
            help="Desk workspace management.",
            args=(),
            handler="deskops.surfaces.cli.commands.desk:DeskCLI",
            mutates=True,
            subcommand_dest="desk_command",
        ),
        Command(
            path=("desk", "install"),
            help="Scaffold a minimal local desk/ surface in a repo.",
            args=(A("path", help="Target repository path"),),
            handler="deskops.surfaces.cli.commands.desk:DeskCLI",
            mutates=True,
        ),
        Command(
            path=("desk", "migrate"),
            help="Adopt a legacy or partial desk into the current non-destructive workspace contract.",
            args=(ROOT_ARG,),
            handler="deskops.surfaces.cli.commands.desk:DeskCLI",
            mutates=True,
        ),
        Command(
            path=("desk", "replace"),
            help="Replace an exact substring in one desk file that has no modeled edit verb.",
            args=(
                A(
                    "path",
                    help="Path of the file under desk/ (desk/... or relative to the desk root).",
                ),
                ROOT_ARG,
                A("--old", required=True, help="Exact text to replace; must occur --count times."),
                A("--new", required=True, help="Replacement text."),
                A(
                    "--count",
                    type=int,
                    default=1,
                    help="Exact number of occurrences of --old to require (default: 1).",
                ),
            ),
            handler="deskops.surfaces.cli.commands.desk:DeskCLI",
            mutates=True,
        ),
        Command(
            path=("desk", "update"),
            help="Report and repair divergence between the current desk, its models, and its store.",
            args=(
                ROOT_ARG,
                A("--apply", action="store_true", help="Apply repairs (dry run by default)."),
                A(
                    "--only",
                    choices=("lifecycle",),
                    default=None,
                    help="Limit the repair to the lifecycle graph seeds (the piece deskops init writes).",
                ),
            ),
            handler="deskops.surfaces.cli.commands.desk:DeskCLI",
            mutates=True,
        ),
        Command(
            path=("atoms",),
            help="Atom model and namespace management.",
            args=(),
            handler="deskops.surfaces.cli.commands.atoms:AtomsCLI",
            mutates=True,
            subcommand_dest="atoms_command",
        ),
        Command(
            path=("atoms", "add-namespace"),
            help="Declare an atom tag namespace, with its meaning and use, in .sldb/store.yaml.",
            args=(
                A("namespace", help="Namespace name, such as pattern."),
                ROOT_ARG,
                A("--meaning", required=True, help="What this namespace means."),
                A("--use-when", required=True, help="When to use this namespace."),
                A(
                    "--do-not-use-when",
                    required=True,
                    help="When an existing namespace should be preferred instead.",
                ),
                A(
                    "--example",
                    action="extend",
                    nargs="+",
                    default=[],
                    help="Example tag using the namespace; repeat or space-separate as needed.",
                ),
            ),
            handler="deskops.surfaces.cli.commands.atoms:AtomsCLI",
            mutates=True,
        ),
        Command(
            path=("atoms", "list"),
            help="Deprecated alias for `deskops list atoms`; list all atoms.",
            args=(
                ROOT_ARG,
                A(
                    "--axis-value",
                    help="Filter atoms by the configured atom_folder_axis namespace value (e.g. licitaciones).",
                ),
                OUTPUT_FORMAT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.atoms:AtomsCLI",
            mutates=False,
            deprecated_for=("list", "atoms"),
        ),
        Command(
            path=("atoms", "reorganize"),
            help="Move atoms into folders derived from the configured atom_folder_axis tag namespace. Idempotent.",
            args=(
                ROOT_ARG,
                A("--dry-run", action="store_true", help="Report planned moves without changing files."),
            ),
            handler="deskops.surfaces.cli.commands.atoms:AtomsCLI",
            mutates=True,
        ),
        Command(
            path=("atoms", "show"),
            help="Deprecated alias for `deskops show atom`; show an atom.",
            args=(
                A("doc_id", help=f"Atom selector. {SELECTOR_HELP}"),
                ROOT_ARG,
                OUTPUT_FORMAT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.atoms:AtomsCLI",
            mutates=False,
            deprecated_for=("show", "atom"),
        ),
        Command(
            path=("atoms", "validate"),
            help="Validate one atom or all atoms for lifecycle safety checks.",
            args=(
                A(
                    "doc_id",
                    nargs="?",
                    help=f"Atom selector; required unless --all is given. {SELECTOR_HELP}",
                    group="target",
                    group_required=True,
                ),
                A(
                    "--all",
                    action="store_true",
                    help="Validate all atoms under desk/atoms/.",
                    group="target",
                    group_required=True,
                ),
                ROOT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.atoms:AtomsCLI",
            mutates=False,
        ),
        Command(
            path=("atoms", "create"),
            help="Create one atom from a pill, graph finding, or diagram source while preserving exact provenance.",
            args=(
                A("doc_id", help="New atom id to create, conventionally atom-<slug>."),
                A(
                    "--five-wh-one-plus",
                    required=True,
                    choices=("what", "why", "how", "how_not", "when", "where", "for_whom"),
                    help="The single 5WH1+ question this atom answers.",
                ),
                A("--title", help="Optional title override for the created atom."),
                A(
                    "--tag",
                    action="extend",
                    nargs="+",
                    default=[],
                    help="Atom tag to add; repeat or space-separate as needed.",
                ),
                A(
                    "--from-pill",
                    metavar="PILL_ID",
                    help="Create the atom from one pill field chosen by --five-wh-one-plus.",
                    group="source",
                    group_required=True,
                ),
                A(
                    "--from-graph",
                    metavar="SOURCE_ID->TARGET_ID",
                    help="Create the atom from one missing graph finding resolved by source and target ids.",
                    group="source",
                    group_required=True,
                ),
                A(
                    "--from-diagram",
                    metavar="SPEC_PATH",
                    help="Create the atom from one diagram source file such as docs/diagrams/example/source.mmd.",
                    group="source",
                    group_required=True,
                ),
                A(
                    "--graph",
                    help="Optional graph snapshot path consulted in addition to declared-edge findings when "
                    "resolving --from-graph.",
                ),
                ROOT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.atoms:AtomsCLI",
            mutates=True,
        ),
        Command(
            path=("atoms", "delete"),
            help="Delete one atom after checking inbound references.",
            args=(
                A("doc_id", help=f"Atom selector. {SELECTOR_HELP}"),
                ROOT_ARG,
                A(
                    "--force",
                    action="store_true",
                    help="Delete even when inbound atom:<id> references are present.",
                ),
                A(
                    "--reason",
                    help="Why the atom is deleted; recorded in desk/retirements.jsonl with --ref.",
                ),
                A(
                    "--ref",
                    action="append",
                    help="Ancestor commit id or existing path that replaces or resolves the atom; repeat for more "
                    "refs. Needs --reason.",
                ),
            ),
            handler="deskops.surfaces.cli.commands.atoms:AtomsCLI",
            mutates=True,
        ),
        Command(
            path=("atoms", "merge"),
            help="Merge one source atom into an existing target atom while rewriting inbound references.",
            args=(
                A("doc_id", help=f"Source atom selector. {SELECTOR_HELP}"),
                A(
                    "--into",
                    required=True,
                    metavar="TARGET_ATOM_ID",
                    help="Existing target atom selector that absorbs the source atom.",
                ),
                ROOT_ARG,
                A(
                    "--force",
                    action="store_true",
                    help=(
                        "Proceed when merge semantics are ambiguous, such as conflicting five_wh_one_plus values. "
                        "Inbound atom:<source> references are rewritten to atom:<target>, and the source atom is "
                        "kept as a redirect stub for traceability."
                    ),
                ),
            ),
            handler="deskops.surfaces.cli.commands.atoms:AtomsCLI",
            mutates=True,
        ),
        Command(
            path=("atoms", "crossroad"),
            help="Write the crossroad of a domain path: the mandatory parent that describes what hangs below it.",
            args=(
                A(
                    "path",
                    help="Domain path such as pizzeria.carta; its parent path needs a crossroad first.",
                ),
                A("--title", required=True, help="Short title of the domain area."),
                A("--content", required=True, help="Written description of what hangs below this path."),
                ROOT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.atoms:AtomsCLI",
            mutates=True,
        ),
        Command(
            path=("atoms", "proto"),
            help="Create a protoatom: a free atom with a title, content and tags.",
            args=(
                A("doc_id", help="New protoatom id, conventionally proto-<slug>."),
                A("--title", required=True, help="Short title of the free knowledge unit."),
                A("--content", default="", help="Free markdown content."),
                A(
                    "--tag",
                    action="extend",
                    nargs="+",
                    default=[],
                    help="Atom tag; a single domain:<path> tag places the protoatom in the domain tree.",
                ),
                ROOT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.atoms:AtomsCLI",
            mutates=True,
        ),
        Command(
            path=("atoms", "type"),
            help="Type a protoatom into another sldb model, keeping the protoatom as a redirect stub.",
            args=(
                A("doc_id", help="Protoatom selector: id or filename."),
                A("--model", required=True, help="Target sldb model name, such as AtomDoc or TaskDoc."),
                A("--id", dest="new_id", help="Id of the typed document; defaults to <model>-<slug>."),
                A(
                    "--content-field",
                    help="Target field that receives the protoatom content; defaults to 'content' when the model has "
                    "it.",
                ),
                A("--data", help="Inline JSON with the remaining fields the target model requires."),
                ROOT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.atoms:AtomsCLI",
            mutates=True,
        ),
        Command(
            path=("atoms", "tree"),
            help="Show the domain tree: crossroads and the documents hanging from them.",
            args=(ROOT_ARG, OUTPUT_FORMAT_ARG),
            handler="deskops.surfaces.cli.commands.atoms:AtomsCLI",
            mutates=False,
        ),
        Command(
            path=("atoms", "citations"),
            help=(
                "Scan the code -> atom citations of the versioned files: report broken citations "
                "and atoms no file cites, and record them in the graph."
            ),
            description=(
                "Python modules cite atoms in their module docstring: a line that is exactly 'Atoms:' "
                "followed by one atom id per line in column 0, up to the first empty line. Every other "
                "versioned file cites with a '# Atom: <id>' comment. Ids match ^atom-[a-z0-9-]+$; the "
                "files are those of 'git ls-files' that decode as UTF-8."
            ),
            epilog="""Examples:
  deskops atoms citations --root .
  deskops atoms citations --check --root .
  deskops atoms citations --write --root .""",
            raw_text=True,
            args=(
                ROOT_ARG,
                A(
                    "--check",
                    action="store_true",
                    help="Exit 1 when a citation names an atom that does not exist; atoms nobody cites are only a "
                    "warning.",
                ),
                A(
                    "--write",
                    action="store_true",
                    help=(
                        "Record one cited_by RelationDoc (file -> atom) per valid citation in the desk's sldb store, "
                        "so `deskops show atom <id>` lists the files that cite it."
                    ),
                ),
            ),
            handler="deskops.surfaces.cli.commands.atoms:AtomsCLI",
            mutates=True,
        ),
        Command(
            path=("graph",),
            help="Build and inspect deskops KGDB graph runtime outputs.",
            args=(),
            handler="deskops.surfaces.cli.commands.graph:GraphCLI",
            mutates=True,
            subcommand_dest="graph_command",
        ),
        Command(
            path=("graph", "build"),
            help="Build the KGDB graph snapshot runtime artifact.",
            args=(
                ROOT_ARG,
                A(
                    "--output",
                    help="GraphSnapshot destination; relative paths are resolved from --root.",
                ),
            ),
            handler="deskops.surfaces.cli.commands.graph:GraphCLI",
            mutates=True,
        ),
        Command(
            path=("graph", "neighbors"),
            help="Show incoming and outgoing neighbors for one graph node.",
            args=(
                A(
                    "id",
                    help="Graph node id to inspect, formatted as type:id (e.g. atom:atom-name, task:task-name, "
                    "issue:issue-name).",
                ),
                ROOT_ARG,
                A("--graph", help="Graph snapshot path; defaults to the root runtime snapshot."),
            ),
            handler="deskops.surfaces.cli.commands.graph:GraphCLI",
            mutates=False,
        ),
        Command(
            path=("graph", "missing"),
            help="Report missing graph targets and dangling declared references.",
            args=(
                ROOT_ARG,
                A("--graph", help="Optional graph snapshot path to check for missing edge targets."),
            ),
            handler="deskops.surfaces.cli.commands.graph:GraphCLI",
            mutates=False,
        ),
        Command(
            path=("graph", "reflect"),
            help="Write review-only self-reflection findings for a graph snapshot.",
            args=(
                ROOT_ARG,
                A("--graph", help="Graph snapshot path; defaults to the root runtime snapshot."),
            ),
            handler="deskops.surfaces.cli.commands.graph:GraphCLI",
            mutates=True,
        ),
        Command(
            path=("materialize",),
            help="Render tracked desk role prompts into installed pi-agent files, or one atom.adr as Markdown (--adr).",
            args=(
                ROOT_ARG,
                A(
                    "--out",
                    help="Output directory override; defaults to ~/.pi/agent/agents (with --adr: the output file, "
                    "default docs/decisions/<id>.md).",
                ),
                A("--adr", help="Materialize this atom.adr (id or selector) as Markdown instead of the role prompts."),
            ),
            handler="deskops.surfaces.cli.commands.materialize:MaterializeCLI",
            mutates=True,
        ),
        Command(
            path=("tags",),
            help="Keep the desk's documents on one semantic tag vocabulary.",
            args=(),
            handler="deskops.surfaces.cli.commands.tags:TagsCLI",
            mutates=True,
            subcommand_dest="tags_command",
        ),
        Command(
            path=("tags", "migrate"),
            help="Drop from every document the tags its model already says, repeats and class names (dry run unless "
            "--apply).",
            args=(
                ROOT_ARG,
                A("--apply", action="store_true", help="Rewrite the documents; without it only report."),
            ),
            handler="deskops.surfaces.cli.commands.tags:TagsCLI",
            mutates=True,
        ),
        Command(
            path=("drift",),
            help="Check for role-agent drift between tracked role docs and installed agent files.",
            args=(),
            handler="deskops.surfaces.cli.commands.drift:DriftCLI",
            mutates=False,
            subcommand_dest="drift_command",
        ),
    ]


def _commands_part_4() -> list[Command]:
    return [
        Command(
            path=("drift", "check"),
            help="Compare rendered role-agent output to installed files.",
            args=(
                ROOT_ARG,
                A("--out", help="Agent directory override; defaults to ~/.pi/agent/agents."),
            ),
            handler="deskops.surfaces.cli.commands.drift:DriftCLI",
            mutates=False,
        ),
        Command(
            path=("closeout",),
            help="Workflow closeout operations.",
            args=(),
            handler="deskops.surfaces.cli.commands.closeout:CloseoutCLI",
            mutates=True,
            subcommand_dest="closeout_command",
        ),
        Command(
            path=("closeout", "commit"),
            help="Verify the task's declared closeout evidence, then create the tool-made closing commit, "
            "linked to a run evidence directory or marked manual.",
            args=(
                ROOT_ARG,
                A("--run-dir", help="Run evidence dir under runs/subagents/.", group="closing_route"),
                A(
                    "--no-run",
                    action="store_true",
                    help="Close without a subagent run; requires --reason. Use instead of --run-dir.",
                    group="closing_route",
                ),
                A("--reason", help="Why the task closes without a run; required with --no-run."),
                A("--task", required=True, help="Task id being closed."),
                A(("-m", "--message"), help="Commit message subject."),
                A(
                    "--paths",
                    nargs="*",
                    default=None,
                    help="Paths to stage; defaults to run.yaml touched paths, else staged index.",
                ),
                A("--run-id", help="Subagent run id to record in run.yaml (--run-dir only)."),
                A("--session", help="Child session.jsonl path to hash into run.yaml (--run-dir only)."),
            ),
            handler="deskops.surfaces.cli.commands.closeout:CloseoutCLI",
            mutates=True,
            epilog="""
Example:
  deskops closeout commit --root . --task task-fix-thing \\
    --run-dir runs/subagents/20260729-120000-task-fix-thing \\
    --run-id 6046eaef --session ~/.pi/agent/sessions/<dir>/6046eaef/run-0/session.jsonl \\
    --paths deskops/foo.py tests/test_foo.py

Without a subagent run, close the task manually and say why:
  deskops closeout commit --root . --task task-fix-thing \\
    --no-run --reason "Fixed by the supervisor directly; no subagent was dispatched" \\
    --paths deskops/foo.py tests/test_foo.py

Gate: for a task routed on desk/tasks/Board.md (as `deskops add task` leaves
it) the command first runs the same check as `deskops closeout verify`. The
task's type declares which kinds the task must show (its own non-empty
closeout_evidence overrides it): tests, commit, atom|materialization, document,
external. Each kind is looked up in the task's references (and files, for
documents); the result is printed as one line,
"esta tarea declaró X; encontró Y" (declared X; found Y). If any declared kind
is missing the command stops and no commit is made. Alerts (ALERTA ...) are
printed but do not block.

With --run-dir the commit message carries Task-Id/Run-Dir/Run-Id/Session-Sha256
trailers; with --no-run it carries Task-Id/Closeout-Mode: manual/Closeout-Reason.
Either way an index entry is recorded back into runs/subagents/index.jsonl
and committed with the closing commit; it names the task and run, and the
commit hash is resolved from the commit's Task-Id trailer. The commit is made
by this command, not by agent discretion.
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("closeout", "supersede"),
            help="Close a task whose subject no longer exists, naming a reason and a resolvable ref.",
            args=(
                ROOT_ARG,
                A(
                    "--task",
                    required=True,
                    action="append",
                    help="Task id being closed; repeat --task to close several tasks in one commit.",
                ),
                A("--reason", required=True, help="Why the task's subject no longer exists."),
                A(
                    "--ref",
                    action="append",
                    required=True,
                    help="Ancestor commit id or existing path; repeat for more refs.",
                ),
            ),
            handler="deskops.surfaces.cli.commands.closeout:CloseoutCLI",
            mutates=True,
            epilog="""
Example:
  deskops closeout supersede --root . --task task-fix-thing \\
    --reason "The owner deleted the target feature in 9f64f0f; there is nothing left to do" \\
    --ref 9f64f0f

Supersede skips the evidence gates, because no run, test, or atom describes
work that was never done. It still makes exactly one closing commit: status and
history record `superseded`, the commit carries Closeout-Mode: superseded with
Closeout-Reason and one Closeout-Ref per ref, the task leaves the Board, and
the run index entry is marked superseded. Repeat --task to close several tasks
in that same single commit (one Task-Id trailer block per task); a commit that
only touches desk/ and .sldb/ carries '[skip ci]'.
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("closeout", "defer"),
            help="Defer a task to the drawer in one commit, naming a reason and any refs.",
            args=(
                ROOT_ARG,
                A("--task", required=True, help="Task id being deferred."),
                A("--reason", required=True, help="Why the task is deferred instead of closed."),
                A(
                    "--ref",
                    action="append",
                    help="Ancestor commit id or existing path; repeat for more refs.",
                ),
                A(("-m", "--message"), help="Commit message subject."),
                A("--paths", nargs="*", default=None, help="Extra paths to stage into the deferring commit."),
            ),
            handler="deskops.surfaces.cli.commands.closeout:CloseoutCLI",
            mutates=True,
            epilog="""
Example:
  deskops closeout defer --root . --task task-fix-thing \\
    --reason "Postergada hasta que se resuelva la API upstream" \\
    --ref 9f64f0f

Defer skips the evidence gates, because a deferred task never ran: it makes
exactly one commit (subject carries '[skip ci]'; trailers Closeout-Mode:
deferred, Closeout-Reason, one Closeout-Ref per ref and Drawer-Path). The task
moves to desk/drawer/tasks/<id>.md with status `deferred` and leaves the
Board, and every other task whose depends_on named it loses that entry in the
same commit. Promoting it back is `deskops add task --from-drawer`.
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("closeout", "retire"),
            help="Remove a task that was already resolved before the ritual lifecycle.",
            args=(
                ROOT_ARG,
                A("--task", required=True, help="Task id being retired."),
                A("--reason", required=True, help="Why the task is already resolved."),
                A(
                    "--ref",
                    action="append",
                    required=True,
                    help="Ancestor commit id that resolved the task; repeat for more refs.",
                ),
            ),
            handler="deskops.surfaces.cli.commands.closeout:CloseoutCLI",
            mutates=True,
            epilog="""
Example:
  deskops closeout retire --root . --task task-fix-thing \\
    --reason "Resolved before the ritual lifecycle existed" \\
    --ref 3900ad4

Retire removes a task whose status is already resolved, closed, done,
complete or cancelled, or superseded, deferred or candidate with an empty
history, as pre-lifecycle tasks are. The ref must be a commit that is HEAD or
an ancestor. The status is not rewritten and the evidence gates do not run. It
makes exactly one closing commit: the task leaves the Board, the commit carries
Closeout-Mode: legacy-resolved with Closeout-Reason and one Closeout-Ref per
ref, and the run index entry is marked legacy-resolved.
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("closeout", "resolved-by"),
            help="Close a task whose work already entered the history, naming an ancestor commit and a test.",
            args=(
                ROOT_ARG,
                A("--task", required=True, help="Task id being closed."),
                A("--reason", required=True, help="Where the task's work entered the history."),
                A(
                    "--ref",
                    action="append",
                    required=True,
                    help="Ancestor commit id or http(s) URL (the PR); at least one commit; repeat for more refs.",
                ),
                A(
                    "--test",
                    action="append",
                    help="Test file the tests gate accepts; repeat for more tests.",
                ),
                A(
                    "--validation",
                    action="append",
                    help=(
                        "Command from the task's Validation section; evidence of a "
                        "task.docs/task.decision instead of a --test; repeat for more."
                    ),
                ),
                A(
                    "--authorized-by",
                    help=(
                        "Name of the human who explicitly authorized closing this integrated task "
                        "without its review cycle; recorded in the closing commit. Only with that permission."
                    ),
                ),
                A(("-m", "--message"), help="Commit message subject."),
                A("--paths", nargs="*", default=None, help="Extra paths to stage into the closing commit."),
            ),
            handler="deskops.surfaces.cli.commands.closeout:CloseoutCLI",
            mutates=True,
            epilog="""
Example:
  deskops closeout resolved-by --root . --task task-fix-thing \\
    --reason "The fix entered main through PR #42 before the closeout" \\
    --ref 9f64f0f --ref https://example.com/org/repo/pull/42 \\
    --test tests/test_fix_thing.py

Resolved-by closes a task whose work is already committed, so it does not ask
for an atom per changed file. At least one --ref must be a commit that is HEAD
or an ancestor; the others may be ancestor commits or http(s) URLs. At least
one --test is required only when the task type declares tests as closeout
evidence (a task.aggregate needs none), and every test given must be an
existing test file the tests
gate accepts (under a tests/ directory, a Clojure *_test.clj[cs] under test/,
a path matching the desk's closeout_test_patterns, or declared in the task's
files); a task.docs/task.decision may instead cite a --validation command from
its Validation section. A refusal writes nothing. It makes exactly one closing
commit: status `resolved` and history `resolved-by`, the commit carries
Closeout-Mode: resolved-by with Closeout-Reason, one Closeout-Ref per ref, one
Closeout-Test per test and one Closeout-Validation per validation, the task
leaves the Board, and the run index entry is marked resolved-by.

Manual close with human permission:
  deskops closeout resolved-by --root . --task task-fix-thing \\
    --reason "Integrated in PR #42; JP authorized closing it without the review cycle" \\
    --ref 9f64f0f --ref https://example.com/org/repo/pull/42 \\
    --authorized-by JP

--authorized-by names the human who explicitly allowed closing a task whose
work is already integrated but never went through its review cycle. It is never
the default: use it only when that human said so. With it no --test or
--validation is required (any given is still checked); the ref and reason gates
are the same. No review receipt is written. The closing commit adds
Closeout-Authorized-By: <name> and Closeout-Review: none (manual close ...), and
the index entry records authorized_by. A blank name is refused.
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("closeout", "verify"),
            help="Check the closeout evidence the task declared and write its evidence receipts, without committing "
            "them; print a structured report.",
            args=(
                ROOT_ARG,
                A("--task", required=True, help="Task id being verified."),
                A(
                    "--run-dir",
                    help="Run evidence dir; also report each evidence file `closeout commit --run-dir` requires and "
                    "is missing.",
                ),
            ),
            handler="deskops.surfaces.cli.commands.closeout:CloseoutCLI",
            mutates=True,
            epilog="""
Example:
  deskops closeout verify --root . --task task-fix-thing

The gate checks exactly the kinds the task's type declares (its own non-empty
closeout_evidence overrides it): tests, commit, atom|materialization, document,
external. Each kind is looked up in the task's references (and files, for
documents). A task with no type and no field predates the types and is gated as
code, with an alert.

Writes: one evidence receipt per declared kind (a ReviewDoc kind evidence in
the store and its projection desk/reviews/<task>/evidence-<kind>-<n>.md),
skipped when an intact receipt with the same input and verdict exists. It does
not commit them: `deskops closeout commit` reads them as its gate and folds
them into its own closing commit.

Output: stdout carries a JSON report (declared, found, per-gate findings,
alerts, ok, summary); stderr carries the one-line summary "esta tarea declaró
X; encontré Y" (declared X; found Y) and any ALERTA lines. Exit 0 when
everything declared was found, else 1.
`deskops closeout commit` runs this same gate before committing.
With --run-dir, each evidence file `closeout commit --run-dir` requires
(board.txt, task.txt, git-status.txt, result-summary.md) that is missing from
the dir is a finding with the commit's own text and the report is not ok.
""".strip(),
            raw_text=True,
        ),
        Command(
            path=("view",),
            help="Read-only views of this desk for the deskops UI (contract: docs/deskops-ui.md).",
            args=(),
            handler="deskops.surfaces.cli.commands.view:ViewCLI",
            mutates=False,
            subcommand_dest="view_command",
        ),
        Command(
            path=("view", "board"),
            help="Board view: one column per lifecycle node with task cards, gates, closeout evidence, pills and "
            "atoms.",
            args=(ROOT_ARG, OUTPUT_FORMAT_ARG),
            handler="deskops.surfaces.cli.commands.view:ViewCLI",
            mutates=False,
        ),
        Command(
            path=("view", "task"),
            help="Task view: the board card plus the TaskDoc sections, next actions and the advance revision.",
            args=(A("task_id", help=f"Task selector. {SELECTOR_HELP}"), ROOT_ARG, OUTPUT_FORMAT_YAML_ARG),
            handler="deskops.surfaces.cli.commands.view:ViewCLI",
            mutates=False,
        ),
        Command(
            path=("view", "drawer"),
            help="Drawer view: deferred tasks in desk/drawer/tasks with excerpt and the add task --from-drawer "
            "command.",
            args=(ROOT_ARG, OUTPUT_FORMAT_ARG),
            handler="deskops.surfaces.cli.commands.view:ViewCLI",
            mutates=False,
        ),
        Command(
            path=("view", "inbox"),
            help="Inbox view: notes in desk/inbox with sender, target, date, ack state and body.",
            args=(ROOT_ARG, OUTPUT_FORMAT_ARG),
            handler="deskops.surfaces.cli.commands.view:ViewCLI",
            mutates=False,
        ),
        Command(
            path=("view", "agents"),
            help="Agents view: live Herdr workers and the latest runs of runs/subagents/index.jsonl.",
            args=(
                ROOT_ARG,
                HERDR_ARG,
                A("--runs", type=int, default=20, help="How many of the latest run index entries to include."),
                OUTPUT_FORMAT_ARG,
            ),
            handler="deskops.surfaces.cli.commands.view:ViewCLI",
            mutates=False,
        ),
        Command(
            path=("runtime",),
            help="Manage the live Herdr runtime for this DeskOps desk.",
            args=(),
            handler="deskops.surfaces.cli.commands.runtime:RuntimeCLI",
            mutates=True,
            subcommand_dest="runtime_command",
        ),
        Command(
            path=("runtime", "init"),
            help="Initialize or reuse this desk's Herdr Space.",
            args=(
                RUNTIME_ROOT_ARG,
                A("--agents", action="store_true", help="Start executor and tester Pi agents."),
                HERDR_ARG,
            ),
            handler="deskops.surfaces.cli.commands.runtime:RuntimeCLI",
            mutates=True,
        ),
        Command(
            path=("runtime", "status"),
            help="Show this desk's Herdr Space.",
            args=(RUNTIME_ROOT_ARG, HERDR_ARG),
            handler="deskops.surfaces.cli.commands.runtime:RuntimeCLI",
            mutates=False,
        ),
        Command(
            path=("runtime", "attach"),
            help="Focus this desk's Herdr Space.",
            args=(RUNTIME_ROOT_ARG, HERDR_ARG),
            handler="deskops.surfaces.cli.commands.runtime:RuntimeCLI",
            mutates=False,
        ),
        Command(
            path=("runtime", "stop"),
            help="Close this desk's Herdr Space.",
            args=(RUNTIME_ROOT_ARG, HERDR_ARG),
            handler="deskops.surfaces.cli.commands.runtime:RuntimeCLI",
            mutates=True,
        ),
        Command(
            path=("runtime", "workers"),
            help="List live Herdr agents across all workspaces on this machine.",
            args=(RUNTIME_ROOT_ARG, HERDR_ARG, OUTPUT_FORMAT_ARG),
            handler="deskops.surfaces.cli.commands.runtime:RuntimeCLI",
            mutates=False,
        ),
        Command(
            path=("runtime", "supervise"),
            help="Block on one agent's Herdr lifecycle and report blocked/done settles without advancing the desk.",
            args=(
                A("agent", help="Herdr agent name or pane id to supervise, e.g. deskops-executor."),
                RUNTIME_ROOT_ARG,
                HERDR_ARG,
                A(
                    "--max-iterations",
                    type=int,
                    default=None,
                    help="Stop after this many settle events instead of running forever (mainly for testing).",
                ),
                A(
                    "--read-lines",
                    type=int,
                    default=200,
                    help="Terminal lines to capture from the agent on a blocked or done settle.",
                ),
                A(
                    "--timeout-ms",
                    type=int,
                    default=None,
                    help="Give up waiting after this many milliseconds per settle attempt (default: wait "
                    "indefinitely).",
                ),
            ),
            handler="deskops.surfaces.cli.commands.runtime:RuntimeCLI",
            mutates=False,
        ),
    ]


def _commands_part_5() -> list[Command]:
    return [
        Command(
            path=("runtime", "template"),
            help="Materialize a RoleDoc + RuntimeProfileDoc as a Scion agent template (scion-agent.yaml, "
            "system-prompt.md, agents.md).",
            args=(
                A("role_id", help="RoleDoc id or name, e.g. role-deskops-executor or deskops-executor."),
                RUNTIME_ROOT_ARG,
                A(
                    "--harness",
                    default=None,
                    help="Scion harness-config / runtime kind to target (claude, codex, antigravity, pi); defaults "
                    "to the role's kind.",
                ),
                A("--out", default=None, help="Template directory; defaults to <root>/.scion/templates/<role-name>/."),
                A(
                    "--model-alias",
                    choices=("small", "medium", "large", "extra-large"),
                    default=None,
                    help="Portable Scion model size alias written to the template (the harness-config resolves it).",
                ),
                A(
                    "--harness-auth",
                    choices=("api-key", "oauth-token", "auth-file", "vertex-ai"),
                    default=None,
                    help="auth_selectedType written to the template (claude: auth-file uses the CLAUDE_AUTH "
                    "credentials secret, oauth-token uses CLAUDE_CODE_OAUTH_TOKEN). Default: claude -> oauth-token, "
                    "other harnesses -> none.",
                ),
                A(
                    "--task-repo",
                    default=None,
                    help="Repository under /workspace the agent may write to; named in agents.md.",
                ),
                A(
                    "--executor-role",
                    default="role-deskops-executor",
                    help="Full RoleDoc id (with the role- prefix) of the executor a coordinator launches; its "
                    "scion start --type is the id without 'role-'.",
                ),
                A(
                    "--tester-role",
                    default="role-deskops-tester",
                    help="Full RoleDoc id (with the role- prefix) of the tester a coordinator launches; its "
                    "scion start --type is the id without 'role-'.",
                ),
                A(
                    "--mode",
                    choices=("executor", "coordinator", "tester", "specialist"),
                    default=None,
                    help=(
                        "Which agents.md to write: executor (one bounded task), tester (independent verification), "
                        "specialist (leaves the sldb store clean) or coordinator (owns a desk). Default: by the "
                        "selected role's name/id; an explicit mode wins."
                    ),
                ),
                A(
                    "--context-file",
                    default=None,
                    help=(
                        "JSON with project, workspace_root, desk_root, source_root and sldb_root; emits DESKOPS_* "
                        "environment, PYTHONPATH and a workspace volume. Omitted: no context keys, previous behavior."
                    ),
                ),
                A(
                    "--task",
                    default=None,
                    help="Task id being dispatched; with --agent, also records a RunDoc under runs/subagents/.",
                ),
                A("--agent", default=None, help="Scion agent slug for the RunDoc (what you pass to `scion start`)."),
                A(
                    "--task-root",
                    default=None,
                    help="Repository root whose desk owns --task; the RunDoc is written there (defaults to --root).",
                ),
                A(
                    "--run-dir",
                    default=None,
                    help="Existing evidence directory (relative to the task root) the RunDoc points at; defaults to "
                    "a new runs/subagents/<ts>-<task> path.",
                ),
            ),
            handler="deskops.surfaces.cli.commands.runtime:RuntimeCLI",
            mutates=True,
        ),
    ]


def _commands() -> list[Command]:
    commands: list[Command] = []
    commands.extend(_commands_part_1())
    commands.extend(_commands_part_2())
    commands.extend(_commands_part_3())
    commands.extend(_commands_part_4())
    commands.extend(_commands_part_5())
    return commands
    return commands


@functools.cache
def command_registry() -> tuple[Command, ...]:
    """Return every command in declaration order (parents before children)."""

    return tuple(_commands())


@functools.cache
def _command_index() -> dict[tuple[str, ...], Command]:
    """Index commands by full path for O(1) lookup."""

    return {command.path: command for command in command_registry()}


def command_for_path(path: tuple[str, ...]) -> Command:
    """Look up one command by its full path."""

    return _command_index()[path]


def resolve_context(args: Any) -> tuple[Path, Path | None]:
    """Resolve one ``(desk_root, store)`` pair for every command.

    ``--root`` sets the desk root and ``--store`` sets the store. When both are
    given they must agree (the store must be ``<root>/.sldb``). With neither,
    the upward walk stops at the nearest ancestor containing ``desk/`` or
    ``.git``; the store is that boundary's ``.sldb`` only, never an ancestor's.
    """
    root_arg = getattr(args, "root", None)
    store_arg = getattr(args, "store", None)
    root_given = bool(
        getattr(args, "_deskops_root_explicit", False)
        or getattr(args, "_deskops_root_override", False)
        or root_arg not in (None, "", ".")
    )
    store_path = Path(store_arg).expanduser().resolve() if store_arg else None

    if root_given:
        root = Path(root_arg).expanduser().resolve() if root_arg else Path.cwd().resolve()
        if store_path is not None:
            expected = (root / ".sldb").resolve()
            if store_path != expected:
                raise UsageError(
                    f"--root '{root}' and --store '{store_path}' disagree; "
                    f"when both are given the store must be '{expected}'."
                )
        else:
            store_path = find_local_store(root)
        return root, store_path

    if store_path is not None:
        return project_root(store_path), store_path

    root = find_context_root()
    return root, find_local_store(root)
