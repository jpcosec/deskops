"""El cierre siguiente retira del desk los recibos de una tarea ya cerrada; git los conserva.

Decisión de JP del 2026-12-13 (formato.md §1): los recibos de una tarea cerrada entran en su
commit de cierre y el siguiente cierre de cualquier tarea (aquí un `closeout defer`) saca su
carpeta de `desk/reviews/`. Siguen recuperables desde el commit de cierre de esa tarea.
"""

from __future__ import annotations

from conftest import Desk
from test_spec_reconstruccion import _fake_review


def test_next_close_retires_a_closed_tasks_receipts_and_git_keeps_them(
    desk: Desk, fake_pi_env: dict[str, str]
) -> None:
    (desk.root / "doc.md").write_text("documento\n", encoding="utf-8")
    seed = desk.git("rev-parse", "HEAD")
    task_a = desk.add_task("Tarea A cerrada", task_type="task.docs", references=["doc.md", seed])
    _fake_review(desk, task_a, "preflight", fake_pi_env)
    desk.run("advance", "task", task_a)
    desk.run("advance", "task", task_a)
    desk.run("closeout", "verify", "--task", task_a)
    desk.run("closeout", "commit", "--task", task_a, "--no-run", "--reason", "cerrada")
    closing_a = desk.git("rev-parse", "HEAD")
    reviews_a = desk.root / "desk" / "reviews" / task_a
    kept = sorted(p.name for p in reviews_a.glob("*.md"))
    assert kept

    task_b = desk.add_task("Tarea B diferible", task_type="task.docs")
    desk.git("add", "-A")
    desk.git("commit", "-q", "-m", "tarea B")
    desk.run("closeout", "defer", "--task", task_b, "--reason", "se pospone")

    assert (desk.root / "desk/drawer/tasks" / f"{task_b}.md").is_file()
    assert not reviews_a.exists()
    assert desk.git("ls-files", f"desk/reviews/{task_a}") == ""
    in_closing = desk.git("ls-tree", "--name-only", f"{closing_a}:desk/reviews/{task_a}").split()
    assert sorted(in_closing) == kept
