"""C6: a question to a person (``deskops ask`` / ``answer``) and a light decision (``deskops decide``).

Both are execution documents. A question an agent leaves does not stop its work; once answered,
its answer goes into the task's references and the question is deleted when the task advances.
A decision is deleted when its task closes; a durable one is first kept as an atom.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sldb.api import add_model, indexed_documents, is_model_registered, retire_document

from ..documents import address, create, read, resolve, update_field
from .interface import OperationError, _operation, _store, _task_row

_FOLDERS = {"QuestionDoc": "desk/questions", "LightDecisionDoc": "desk/decisions"}
_PREFIX = {"QuestionDoc": "question", "LightDecisionDoc": "decision"}


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _rows(root: str | Path, model: str, task_id: str = "") -> list[dict[str, str]]:
    rows = [row for row in indexed_documents(_store(root)) if row["model"] == model]
    return [row for row in rows if not task_id or read(root, address(model, row["name"])).get("task") == task_id]


def _new(root: str, model: str, task_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Write a new document of ``model`` for ``task_id``, numbered after the task's previous ones."""
    prefix = f"{_PREFIX[model]}-{task_id}-"
    taken = [row["name"] for row in _rows(root, model) if row["name"].startswith(prefix)]
    doc_id = prefix + str(1 + max((int(name.rsplit("-", 1)[1]) for name in taken), default=0))
    if not is_model_registered(_store(root), model):  # a desk made before C6
        add_model(_store(root), f"deskops.models:{model}", pythonpath=str(Path(root).resolve()))
    (Path(root).resolve() / _FOLDERS[model]).mkdir(parents=True, exist_ok=True)
    row = create(root, model, {"id": doc_id, "task": task_id, **payload}, path=f"{_FOLDERS[model]}/{doc_id}.md")
    return {**read(root, address(model, doc_id)), "path": row["path"]}


@_operation(writes=True, cli=("ask",))
def ask(
    task: str, question: str, *, options: list[str] | None = None, to: str = "", by: str = "", root: str = "."
) -> dict[str, Any]:
    """Leave a question for a person on ``task`` without stopping the work; ``answer`` settles it."""
    text = question.strip()
    if not text:
        raise OperationError("ask: the question is empty")
    task_id = _task_row(root, task)["name"]
    return _new(
        root,
        "QuestionDoc",
        task_id,
        {
            "asked_by": by.strip() or "agente",
            "asked_to": to.strip(),
            "created_at": _now(),
            "status": "open",
            "answered_by": "",
            "answered_at": "",
            "title": text,
            "options": [o for o in options or [] if o.strip()],
            "answer": "",
        },
    )


@_operation(writes=True, cli=("answer",))
def answer(question: str, *, text: str, by: str = "", root: str = ".") -> dict[str, Any]:
    """Answer a question; the answer is also added to its task's references."""
    reply = text.strip()
    if not reply:
        raise OperationError("answer: the answer is empty", fix=f'answer {question} --text "<answer>"')
    try:
        row = resolve(root, address("QuestionDoc", question))
    except LookupError as exc:
        raise OperationError(f"answer: no question {question!r}") from exc
    ref = address("QuestionDoc", row["name"])
    data = read(root, ref)
    if data.get("status") == "answered":
        raise OperationError(f"answer: {row['name']} is already answered")
    for field, value in (
        ("answer", reply),
        ("answered_by", by.strip() or "humano"),
        ("answered_at", _now()),
        ("status", "answered"),
    ):
        update_field(root, ref, field, value)
    task_row = _task_row(root, str(data["task"]))
    task_ref = address(task_row["model"], task_row["name"])
    references = [*(read(root, task_ref).get("references") or []), f"respuesta: {row['name']}: {reply}"]
    update_field(root, task_ref, "references", references)
    return {**read(root, ref), "path": row["path"]}


@_operation(writes=True, cli=("decide",))
def decide(
    task: str,
    decision: str,
    *,
    context: str = "",
    alternatives: list[str] | None = None,
    durable: bool = False,
    by: str = "",
    root: str = ".",
) -> dict[str, Any]:
    """Record a light decision on ``task`` (a small ADR that does not go to the spec).

    It is deleted when the task closes; a ``durable`` one is first kept as an atom.
    """
    text = decision.strip()
    if not text:
        raise OperationError("decide: the decision is empty")
    task_id = _task_row(root, task)["name"]
    return _new(
        root,
        "LightDecisionDoc",
        task_id,
        {
            "decided_by": by.strip() or "agente",
            "created_at": _now(),
            "durable": durable,
            "title": text,
            "context": context.strip(),
            "alternatives": [a for a in alternatives or [] if a.strip()],
        },
    )


def retire_answered_questions(root: str | Path, task_id: str) -> list[str]:
    """Delete ``task_id``'s answered questions (its answers are already in the task's references)."""
    retired: list[str] = []
    for row in _rows(root, "QuestionDoc", task_id):
        if read(root, address("QuestionDoc", row["name"])).get("status") == "answered":
            retire_document(_store(root), row["path"], f"respondida, y su tarea {task_id} avanzó")
            retired.append(row["path"])
    return retired


def retire_decisions(root: str | Path, task_id: str) -> list[str]:
    """Delete ``task_id``'s decisions as it closes, keeping each durable one as an atom first.

    Returns every path the close commit has to include: the deleted decisions and the new atoms.
    """
    from .atomos import add_atom  # atomos imports interface at load time

    paths: list[str] = []
    for row in _rows(root, "LightDecisionDoc", task_id):
        data = read(root, address("LightDecisionDoc", row["name"]))
        if data.get("durable"):
            discarded = "; ".join(data.get("alternatives") or [])
            parts = (
                f"{data['title']}.",
                f"Contexto: {data['context']}." if data.get("context") else "",
                f"Alternativas descartadas: {discarded}." if discarded else "",
                f"Decidido por {data['decided_by']} en {task_id}.",
            )
            answer_text = " ".join(part for part in parts if part)
            lines = add_atom(title=str(data["title"]), five_wh_one_plus="why", answer=answer_text, root=str(root))
            paths += [line.split(": ", 1)[1] for line in lines if line.startswith("Path: ")]
        retire_document(_store(root), row["path"], f"su tarea {task_id} cerró")
        paths.append(row["path"])
    return paths
