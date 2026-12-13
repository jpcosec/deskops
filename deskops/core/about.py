"""What each desk folder is for, as data: printed by ``deskops about``, named by the FAQ and read by ``doctor``."""

from __future__ import annotations

from pathlib import Path

#: Every folder of a desk and what it is for, as data: `deskops about` and the FAQ
#: name them from here (the FAQ's list is kept equal to this by a test), and doctor
#: reads the `hitl/` criterion below from here too. The first thirteen are the folders
#: `deskops/data/desk_declaration.yaml` scaffolds; `lifecycle/` holds the managed
#: lifecycle graph that declaration seeds, and `hitl/` is the optional tray that no
#: scaffold creates — a desk makes it when it has something for its human.
DESK_FOLDERS: tuple[tuple[str, str], ...] = (
    ("tasks", "active task documents and the Board that routes them"),
    ("contexts", "pills: reusable context documents"),
    ("rituals", "the lifecycle rituals (phase, execution, testing, closeout) and ritual documents"),
    ("atoms", "durable knowledge atoms (and protoatoms)"),
    ("roles", "role documents that agents run under"),
    ("inbox", "incoming cross-desk notes"),
    ("reviews", "review receipts (preflight, bundle, evidence, owner)"),
    ("drawer", "deferred, loosely shaped material — draft tasks, issues, questions — that is not active work yet"),
    ("runtimes", "runtime profiles agents and reviewers launch with"),
    ("materializations", "atom projections into a code, test, doc, or board target"),
    ("steps", "procedure steps of the rituals"),
    ("registry", "the registered repositories other desks reach this desk through"),
    ("faq", "this desk's own FAQ documents"),
    ("lifecycle", "the managed lifecycle graph: transition relations and activation/closeout rules"),
    ("hitl", "ONLY material for the human (human-in-the-loop): notes addressed to the human to read or decide"),
)

#: The `desk/hitl/` criterion, as data (`DESK_FOLDERS` above says what the folder is
#: for): a top-level file is for the human only when it is a Markdown note. Anything
#: else — a subdirectory used as an agent work tray, or a machine-readable artifact
#: (`.json`, `.log`, ...) — is not for the human; doctor alerts on it (it never moves
#: or deletes it). Draft tasks go to `desk/drawer/`, agent work evidence to `runs/`.
HITL_FOR_HUMAN_SUFFIXES = (".md",)

_DESK_FOLDERS_TEXT = "\n".join(f"- desk/{name}/ — {purpose}" for name, purpose in DESK_FOLDERS)

ABOUT_TEXT = f"""deskops

Workflow-domain CLI built on top of sldb.

What it manages:
- repo-local desk workspaces
- global and local sldb bootstrap flows
- workflow models such as tasks, boards, pills, rituals, messages, and repository registrations

The folders of a desk (desk/<folder>/), and what each is for:
{_DESK_FOLDERS_TEXT}
Note desk/hitl/: it is only for the human. Agent drafts and work trays belong in
desk/drawer/ and runs/, not there; `deskops doctor` alerts on what is not for the human.

First-use commands:
- deskops bootstrap
- deskops init .

First task, start to finish:
- deskops add task --root . --title "Fix thing" --goal "..." --scope "..." --validation "pytest" --task-type task.code
  (a task's type declares how it closes; --evidence only adds kinds to the type's,
  e.g. tests|commit|atom|materialization|document|external; without --task-type the type is task.code)
- deskops list tasks --root .
- deskops show task task-fix-thing --root .
- deskops advance task task-fix-thing --root .
- deskops closeout commit --root . --task task-fix-thing --no-run --reason "..."
  (verifies the declared evidence first; `deskops closeout verify --root . --task task-fix-thing` only checks)
- deskops doctor --root .

Useful commands:
- deskops faq
- deskops message send "Need follow-up" --to <registered-repo> --title "Follow-up"
- deskops promote inbox-to-drawer-task <inbox-selector> --root .
- deskops repo register <name> <path>
"""


def hitl_alerts(desk_dir: Path) -> list[str]:
    """One alert per top-level entry of ``desk/hitl/`` that is not for the human, by the
    ``HITL_FOR_HUMAN_SUFFIXES`` criterion: only a top-level Markdown note is for the
    human; a subdirectory (an agent work tray) or a non-Markdown file is not. Dotfiles
    are OS noise and are skipped. An absent ``hitl/`` alerts on nothing."""
    hitl_dir = desk_dir / "hitl"
    if not hitl_dir.is_dir():
        return []
    alerts = []
    for entry in sorted(hitl_dir.iterdir(), key=lambda p: p.name):
        if entry.name.startswith("."):
            continue
        if entry.is_file() and entry.suffix.lower() in HITL_FOR_HUMAN_SUFFIXES:
            continue
        alerts.append(
            f"desk/hitl/{entry.name} is not for the human: desk/hitl/ holds only top-level "
            f"Markdown notes ({', '.join(HITL_FOR_HUMAN_SUFFIXES)}) addressed to the human "
            "(draft tasks go to desk/drawer/, agent work to runs/); doctor does not move it"
        )
    return alerts


def print_about() -> int:
    print(ABOUT_TEXT)
    return 0
