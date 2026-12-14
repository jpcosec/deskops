"""``desk update --apply`` deja de seguir los documentos borrados antes de re-firmar el contrato.

Con notas trackeadas ya borradas del disco (p. ej. un inbox retirado en git) y el
contrato de su modelo movido, `--apply` salía 1 con ``FileNotFoundError`` en
``Updating the <Model> contract...`` en cada corrida, porque des-trackear los
ausentes ocurría recién al final, después de la re-extracción. Ahora el
des-trackeo va primero: dos corridas seguidas salen 0 y ``doctor`` ya no
reporta «Tracked document is gone» por ellos.
"""

from __future__ import annotations

import contextlib
import io
import re
import subprocess
from pathlib import Path


def _run(argv: list[str]) -> tuple[int, str]:
    from deskops.surfaces.cli.main import main as deskops_main

    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = deskops_main(argv)
    return code, out.getvalue()


def _init_desk(root: Path) -> None:
    root.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True, capture_output=True, text=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True, capture_output=True)
    (root / "seed.txt").write_text("seed\n", encoding="utf-8")
    subprocess.run(["git", "add", "seed.txt"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-q", "-m", "seed"], cwd=root, check=True, capture_output=True)
    code, out = _run(["init", str(root)])
    assert code == 0, out


def test_desk_update_apply_untracks_missing_documents_before_updating_the_contract(tmp_path: Path) -> None:
    from sldb.store.hashing import hash_model_contract
    from sldb.store.io import load_models_index, load_store_index, save_models_index

    from deskops.core.models import TaskDocsDoc

    root = tmp_path / "desk1"
    _init_desk(root)

    code, out = _run(
        [
            "add",
            "task",
            "--root",
            str(root),
            "--title",
            "Nota borrada en git",
            "--goal",
            "goal",
            "--scope",
            "alcance",
            "--validation",
            "pytest -q",
            "--task-type",
            "task.docs",
        ]
    )
    assert code == 0, out
    task_id = re.search(r"Created task bundle (\S+)", out).group(1)  # type: ignore[union-attr]
    (root / f"desk/tasks/{task_id}.md").unlink()

    # Provoca la re-extracción del contrato de TaskDocsDoc, el modelo de la nota.
    entry = next(model for model in load_store_index(root / ".sldb").models if model.name == "TaskDocsDoc")
    model_path = root / entry.models_index
    model_index = load_models_index(model_path)
    model_index.contract_hash = "0" * 64
    save_models_index(model_path, model_index)

    code, out = _run(["desk", "update", "--root", str(root), "--apply"])
    assert code == 0, out
    assert f"Untracked {task_id}: its file is gone." in out, out
    assert out.index(f"Untracked {task_id}") < out.index("Updating the TaskDocsDoc contract...")
    assert load_models_index(model_path).contract_hash == hash_model_contract(TaskDocsDoc)

    code, out = _run(["desk", "update", "--root", str(root), "--apply"])
    assert code == 0, out

    code, doctor = _run(["doctor", "--root", str(root)])
    assert code == 0, doctor
    assert "Tracked document is gone" not in doctor
