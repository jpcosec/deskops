"""Acceptance tests for `deskops` Kimun packages (`deskops/onto` Ring 1 and `deskops/readers` Ring 3)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SLDB_KIMUN_SRC = REPO_ROOT.parent / "sldb" / "src"

if str(SLDB_KIMUN_SRC) not in sys.path:
    sys.path.insert(0, str(SLDB_KIMUN_SRC))
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

from compile_kimun_packages import (  # noqa: E402
    compile_deskops_onto,
    discover_deskops_models,
    render_readers_manifest,
)
from sldb.ports.kimun_resident import KimunResidentClient  # noqa: E402


def _kimun_bin() -> str | None:
    local = Path.home() / ".local" / "bin" / "kimun"
    if local.is_file():
        return str(local)
    return shutil.which("kimun")


def _run_kimun(cwd: Path, *args: str) -> dict:
    bin_path = _kimun_bin()
    assert bin_path is not None
    proc = subprocess.run(
        [bin_path, *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"kimun {' '.join(args)} failed ({proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return json.loads(proc.stdout)


def test_deskops_onto_compilation_matches_committed_and_tracks_lost() -> None:
    models = discover_deskops_models()
    assert len(models) == 26

    p1 = compile_deskops_onto()
    p2 = compile_deskops_onto()
    assert p1 == p2

    onto_dir = REPO_ROOT / "kimun" / "packages" / "deskops" / "onto"
    assert (onto_dir / "pkg.edn").read_text(encoding="utf-8") == p1.pkg_edn
    assert (onto_dir / "src" / "deskops" / "onto.clj").read_text(encoding="utf-8") == p1.clojure_text
    assert ':default-prefix "deskops"' in p1.pkg_edn

    validators = [x for x in p1.lost if x["what"] == "pydantic-validator"]
    compositions = [x for x in p1.lost if x["what"] == "composition-resolver"]
    assert len(validators) == 27
    assert len(compositions) == 1

    readers_dir = REPO_ROOT / "kimun" / "packages" / "deskops" / "readers"
    assert (readers_dir / "pkg.edn").read_text(encoding="utf-8") == render_readers_manifest(
        readers_dir / "src" / "deskops" / "readers.clj"
    )


@pytest.mark.skipif(_kimun_bin() is None, reason="kimun binary not installed")
def test_deskops_packages_pass_kimun_pkg_check_and_declare_read() -> None:
    chk = _run_kimun(REPO_ROOT, "pkg", "check")
    assert chk["ok"] is True
    assert chk["data"]["findings"] == []
    assert chk["data"]["by-origin"]["project"] >= 2
    order = chk["data"]["order"]
    assert "deskops/onto" in order
    assert "deskops/readers" in order
    assert order.index("deskops/onto") < order.index("deskops/readers")

    rd = _run_kimun(REPO_ROOT, "declare", "read", "--declared-only")
    assert rd["ok"] is True
    files = {f["context"]: f for f in rd["data"]["files"]}
    assert "deskops.onto" in files
    assert "deskops.readers" in files
    rdf_types = [p for p in files["deskops.onto"]["propositions"] if p["r"] == "vocab.rdf/type"]
    assert len(rdf_types) >= 26
    assert len(files["deskops.readers"]["readings"]) >= 10
    assert set(files["deskops.readers"].get("views", {}).keys()) >= {"desk-board", "desk-tasks"}


@pytest.mark.skipif(_kimun_bin() is None, reason="kimun binary not installed")
def test_deskops_locked_plugins_extract_desk_facts_via_resident(tmp_path: Path) -> None:
    shm = Path("/dev/shm")
    use_shm = shm.is_dir() and shutil.disk_usage(shm).free > 512 * 1024 * 1024
    base = shm if use_shm else Path("/tmp")
    proj = base / f"deskops-pkg-e2e-{os.getpid()}"
    rdir = base / f"dr-{os.getpid()}"
    shutil.rmtree(proj, ignore_errors=True)
    shutil.rmtree(rdir, ignore_errors=True)

    onto_dir = REPO_ROOT / "kimun" / "packages" / "deskops" / "onto"
    readers_dir = REPO_ROOT / "kimun" / "packages" / "deskops" / "readers"
    onto_sha = json.loads(json.dumps(compile_deskops_onto().sha256))
    readers_pkg_txt = (readers_dir / "pkg.edn").read_text(encoding="utf-8")

    (proj / "desk" / "tasks").mkdir(parents=True, exist_ok=True)
    (proj / "desk" / "atoms").mkdir(parents=True, exist_ok=True)
    (proj / "kimun.lock.edn").write_text(
        f'[{{:id deskops/onto :path "{onto_dir}" :sha256 "{onto_sha}"}}\n'
        f' {{:id deskops/readers :path "{readers_dir}"}}]\n',
        encoding="utf-8",
    )
    assert ":sha256" in readers_pkg_txt

    (proj / "desk" / "atoms" / "atom-demo.md").write_text(
        "---\nid: atom-demo\ntitle: Demo Atom\ntags: [domain:demo]\n---\n# Demo Atom\n",
        encoding="utf-8",
    )
    (proj / "desk" / "tasks" / "task-001.md").write_text(
        "---\n"
        "id: task-001\n"
        "status: active\n"
        "task_type: code\n"
        "atoms: [AtomDoc:atom-demo]\n"
        "depends_on: [TaskDoc:task-000]\n"
        "tags: [scope:test]\n"
        "---\n# Task One\n",
        encoding="utf-8",
    )
    (proj / "desk" / "tasks" / "Board.md").write_text(
        "---\n"
        "id: board-001\n"
        "scope: desk\n"
        "tasks: [desk/tasks/task-001.md]\n"
        "---\n# Board\n",
        encoding="utf-8",
    )

    client = KimunResidentClient(
        proj,
        kimun_bin=_kimun_bin(),
        env={"KIMUN_RESIDENT_DIR": str(rdir)},
    )
    try:
        chk = client.pkg_check()
        assert chk["ok"] is True
        assert chk["by-origin"]["locked"] == 2
        assert "deskops/onto" in chk["order"]
        assert "deskops/readers" in chk["order"]

        rd = client.declare_read()
        assert rd["summary"]["reading-errors"] == 0
        assert rd["summary"]["read-propositions"] >= 10

        tasks = client.eval_expr('(q {:r "deskops.readers/isa" :b {:term "Task"}})', memory=True, read_only=True)
        assert len(tasks) == 1
        assert tasks[0]["a"]["term"] == "task-001"

        onto_tasks = client.eval_expr(
            '(q {:r "vocab.rdf/type" :b {:term "deskops.onto/TaskDoc"}})',
            memory=True,
            read_only=True,
        )
        assert len(onto_tasks) == 1

        statuses = client.eval_expr('(q {:r "deskops.readers/has-status"})', memory=True, read_only=True)
        assert any(row["a"]["term"] == "task-001" and row["b"]["term"] == "active" for row in statuses)

        atoms_used = client.eval_expr('(q {:r "deskops.readers/uses"})', memory=True, read_only=True)
        assert any(row["a"]["term"] == "task-001" and row["b"]["term"] == "atom-demo" for row in atoms_used)

        deps = client.eval_expr('(q {:r "deskops.readers/depends-on"})', memory=True, read_only=True)
        assert any(row["a"]["term"] == "task-001" and row["b"]["term"] == "task-000" for row in deps)

        boards = client.eval_expr('(q {:r "deskops.readers/has-tasks"})', memory=True, read_only=True)
        assert any(row["a"]["term"] == "board-001" and row["b"]["term"] == "task-001" for row in boards)
    finally:
        client.stop()
        shutil.rmtree(proj, ignore_errors=True)
        shutil.rmtree(rdir, ignore_errors=True)
