"""`deskops integrate`: run the gates of a closed task in a clean copy and push code and tip.

The integration the operator did by hand, as one command a host queue job can run:
memory gates, clean clone at the closing commit, fast-forward check, full suite (only when
the range touches more than desk records), store and graph checks, then the two pushes and
the tools checkout. The first failing step stops everything: nothing is pushed, the copies
are removed and the command exits 1 with ``fallo: <paso>: <detalle>``.
"""

from __future__ import annotations

import contextlib
import fcntl
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from deskops.core.config import DeskConfig, IntegrateConfig
from deskops.core.effects import GraphMissingChecker, GraphMissingCheckError
from deskops.core.errors import UsageError
from deskops.core.models.task_lifecycle import CLOSEOUT_STATES
from deskops.core.util import frontmatter
from deskops.runtime.git import _git
from deskops.runtime.queue import _read_job, queue_dir, wait_reason

SHA_RE = re.compile(r"^[0-9a-fA-F]{40}$")
DESK_ONLY_PREFIXES = ("desk/", ".sldb/", "runs/")
SHORT = 12


class AlreadyIntegrated(Exception):
    """The tip is already an ancestor of the remote branch."""


class StepFailed(Exception):
    """A step of the integration failed; ``step`` and ``detail`` make the ``fallo:`` line."""

    def __init__(self, step: str, detail: str) -> None:
        super().__init__(f"{step}: {detail}")
        self.step = step
        self.detail = detail


def _run(argv: list[str], cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    if argv and argv[0] == "git":
        # Parsed paths must not come back quoted with octal escapes (ids with accents).
        argv = ["git", "-c", "core.quotepath=false", *argv[1:]]
    return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)


def _git_step(cwd: Path, *argv: str, step: str, env: dict[str, str] | None = None) -> str:
    result = _git(cwd, *argv, env=env)
    if result.returncode != 0:
        detail = " ".join((result.stderr.strip() or result.stdout.strip() or f"codigo {result.returncode}").split())
        raise StepFailed(step, f"git {' '.join(argv)}: {detail}")
    return result.stdout.strip()


def _show(root: Path, rev: str, path: str) -> str | None:
    result = _run(["git", "show", f"{rev}:{path}"], root)
    return result.stdout if result.returncode == 0 else None


def find_tip(root: Path, task_id: str) -> str | None:
    """Most recent commit of HEAD whose whole subject is ``closeout: <task_id>``."""
    subject = f"closeout: {task_id}"
    result = _run(["git", "log", "HEAD", "--fixed-strings", f"--grep={subject}", "--format=%H %s"], root)
    if result.returncode != 0:
        return None
    for line in result.stdout.splitlines():
        sha, _, subj = line.partition(" ")
        if subj == subject:
            return sha
    return None


def code_commit(references: list[Any]) -> str | None:
    for item in references:
        if isinstance(item, str) and SHA_RE.match(item):
            return item.lower()
    return None


def _receipt_commit(root: Path, tip: str, task_id: str) -> str | None:
    """The commit an accepted ``evidence-commit`` receipt of the tip names (latest receipt first)."""
    folder = f"desk/reviews/{task_id}/"
    listing = _run(["git", "ls-tree", "--name-only", tip, folder], root)
    names = [line for line in listing.stdout.splitlines() if "/evidence-commit-" in line]

    def number(name: str) -> int:
        digits = re.findall(r"(\d+)\.md$", name)
        return int(digits[0]) if digits else 0

    for name in sorted(names, key=number, reverse=True):
        text = _show(root, tip, name)
        data = frontmatter(text) if text else {}
        if data.get("verdict") != "accepted":
            continue
        for token in re.findall(r"[0-9a-fA-F]{40}(?![0-9a-fA-F])", str(data.get("value") or "")):
            return token.lower()
    return None


def load_closed_task(root: Path, task_id: str) -> tuple[str, str]:
    """(tip, code commit) of a closed task; UsageError (exit 2) when it is not closed or a commit is missing.

    ``closeout commit`` removes the task document in the closing commit, so a task closed that
    way has no document at HEAD. The code commit is then the first 40-hex entry of ``references``
    in the last recorded version of the task; when that version predates the references (the
    closeout drops what was never committed) it is the commit the accepted ``evidence-commit``
    receipt of the tip names. A document still at HEAD counts as closed only when its status and
    last history item are the pair ``CLOSEOUT_STATES`` declares for a normal closeout.
    """
    task_rel = f"desk/tasks/{task_id}.md"
    tip = find_tip(root, task_id)
    live = _show(root, "HEAD", task_rel)
    references = (
        _live_closed_references(task_id, live)
        if live is not None
        else _recorded_closed_references(root, tip, task_id, task_rel)
    )
    if tip is None:
        raise UsageError(f"falta el commit de cierre 'closeout: {task_id}' en HEAD")
    code = code_commit(references) or (_receipt_commit(root, tip, task_id) if live is None else None)
    if code is None:
        raise UsageError("falta el commit de codigo en references")
    return tip, code


def _live_closed_references(task_id: str, live: str) -> list[Any]:
    data = frontmatter(live)
    history = [str(item) for item in data.get("history") or []]
    status, last = str(data.get("status")), (history[-1] if history else "")
    if (status, last) != ("closed", CLOSEOUT_STATES["closed"][0]):
        raise UsageError(f"la tarea {task_id} no esta cerrada (status '{status}', ultima entrada de history '{last}')")
    return list(data.get("references") or [])


def _recorded_closed_references(root: Path, tip: str | None, task_id: str, task_rel: str) -> list[Any]:
    if tip is None:
        raise UsageError(f"la tarea {task_id} no esta cerrada: no hay commit 'closeout: {task_id}' en HEAD")
    before = _run(["git", "log", "-1", "--format=%H", f"{tip}^", "--", task_rel], root)
    revision = before.stdout.strip() if before.returncode == 0 else ""
    recorded = _show(root, revision, task_rel) if revision else None
    return list(frontmatter(recorded).get("references") or []) if recorded else []


def _task_ref_id(ref: Any) -> str:
    """Task id of a Board phase entry: a plain id, a ``desk/tasks/<id>.md`` path or a dict naming either."""
    if isinstance(ref, dict):
        ref = ref.get("id") or ref.get("path") or ""
    text = str(ref).strip()
    if text.endswith(".md"):
        text = text[: -len(".md")]
    return text.rsplit("/", 1)[-1]


def _is_ancestor(root: Path, ancestor: str, descendant: str) -> bool:
    return _run(["git", "merge-base", "--is-ancestor", ancestor, descendant], root).returncode == 0


def _phase_tasks_from_task_fields(root: Path, phase_id: str) -> list[str]:
    """Task ids naming ``phase_id`` in their own `phase` field.

    Live tasks are read at HEAD; closed ones from the last recorded version of their file
    before their closing commit (the closeout deleted the document).
    """
    found: list[str] = []

    def _remember(task_id: str) -> None:
        if task_id and task_id not in found:
            found.append(task_id)

    listing = _run(["git", "ls-tree", "--name-only", "HEAD", "desk/tasks/"], root)
    if listing.returncode == 0:
        for path in listing.stdout.splitlines():
            name = path.rsplit("/", 1)[-1]
            if not (name.startswith("task-") and name.endswith(".md")):
                continue
            text = _show(root, "HEAD", path)
            if text and str(frontmatter(text).get("phase") or "") == phase_id:
                _remember(name[: -len(".md")])
    log = _run(["git", "log", "HEAD", "--format=%H %s"], root)
    if log.returncode == 0:
        for line in log.stdout.splitlines():
            sha, _, subject = line.partition(" ")
            if subject.startswith("closeout: "):
                _remember_closed(root, sha, subject, phase_id, _remember)
    return found


def _remember_closed(root: Path, sha: str, subject: str, phase_id: str, remember: Any) -> None:
    """Remember the tasks of one closing commit whose recorded version names `phase_id`."""
    for task_id in subject.removeprefix("closeout: ").split("+"):
        task_id = task_id.strip()
        if not task_id.startswith("task-"):
            continue
        rel = f"desk/tasks/{task_id}.md"
        before = _run(["git", "log", "-1", "--format=%H", f"{sha}^", "--", rel], root)
        revision = before.stdout.strip() if before.returncode == 0 else ""
        recorded = _show(root, revision, rel) if revision else None
        if recorded and str(frontmatter(recorded).get("phase") or "") == phase_id:
            remember(task_id)


def _board_phase_entry(root: Path, phase_id: str) -> dict[str, Any]:
    board_rel = "desk/tasks/Board.md"
    text = _show(root, "HEAD", board_rel)
    if text is None:
        board_path = root / board_rel
        text = board_path.read_text(encoding="utf-8") if board_path.is_file() else None
    if text is None:
        raise UsageError(f"falta el Board ({board_rel}) para resolver la fase {phase_id}")
    phases = [p for p in frontmatter(text).get("phases") or [] if isinstance(p, dict)]
    matches = [p for p in phases if str(p.get("id")) == phase_id]
    if not matches:
        raise UsageError(f"la fase {phase_id} no esta declarada en el Board ({board_rel})")
    if len(matches) > 1:
        raise UsageError(f"la fase {phase_id} esta declarada mas de una vez en el Board ({board_rel})")
    return matches[0]


def _phase_task_ids(root: Path, phase: dict[str, Any], phase_id: str) -> list[str]:
    board_rel = "desk/tasks/Board.md"
    task_ids = [_task_ref_id(item) for item in phase.get("tasks") or []]
    task_ids = [task_id for task_id in task_ids if task_id]
    if not task_ids:
        task_ids = _phase_tasks_from_task_fields(root, phase_id)
    if not task_ids:
        raise UsageError(f"la fase {phase_id} no declara tareas en el Board ({board_rel})")
    return task_ids


def _closed_phase_tasks(root: Path, phase_id: str, task_ids: list[str]) -> list[tuple[str, str, str]]:
    closed = []
    for task_id in task_ids:
        try:
            closed.append((task_id, *load_closed_task(root, task_id)))
        except UsageError as exc:
            raise UsageError(f"la fase {phase_id} no esta lista: {exc}") from exc
    return closed


def _phase_tip(root: Path, phase_id: str, closed: list[tuple[str, str, str]]) -> str:
    tip = next(
        (
            candidate
            for _, candidate, _ in closed
            if all(_is_ancestor(root, other, candidate) for _, other, _ in closed)
        ),
        None,
    )
    if tip is None:
        raise UsageError(
            f"la fase {phase_id}: ningun commit de cierre contiene a los demas "
            f"({', '.join(t[:SHORT] for _, t, _ in closed)})"
        )
    return tip


def _phase_codes(root: Path, phase_id: str, closed: list[tuple[str, str, str]], tip: str) -> list[str]:
    codes = []
    for task_id, _, code in closed:
        if not _is_ancestor(root, code, tip):
            raise UsageError(
                f"la fase {phase_id}: el codigo de {task_id} ({code[:SHORT]}) no esta contenido en el tip de la fase "
                f"({tip[:SHORT]})"
            )
        codes.append(code)
    return codes


def _phase_validation(phase: dict[str, Any]) -> tuple[list[str], str | None]:
    integration = phase.get("integration") if isinstance(phase.get("integration"), dict) else {}
    validation = [str(command) for command in integration.get("validation") or []]
    closing = integration.get("closing_commit")
    return validation, (str(closing) if closing else None)


def resolve_phase(root: Path, phase_id: str) -> tuple[list[str], list[str], str, list[str], str | None]:
    """(tasks, code commits, tip, validation, closing commit) of a Board phase.

    The phase comes from ``phases`` in ``desk/tasks/Board.md`` at HEAD (the working file when the
    Board is not committed yet). Every task of the phase must be closed (``load_closed_task``);
    the tip is the one closing commit that contains all the others, and every code commit must be
    contained in it, so the whole phase travels in a single push of that tip.
    """
    phase = _board_phase_entry(root, phase_id)
    task_ids = _phase_task_ids(root, phase, phase_id)
    closed = _closed_phase_tasks(root, phase_id, task_ids)
    tip = _phase_tip(root, phase_id, closed)
    codes = _phase_codes(root, phase_id, closed, tip)
    validation, closing = _phase_validation(phase)
    return task_ids, codes, tip, validation, closing


def _collect_paths(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "path" and isinstance(value, str):
                yield value
            else:
                yield from _collect_paths(value)
    elif isinstance(node, list):
        for item in node:
            yield from _collect_paths(item)


def _missing_count(copy: Path, find_missing: GraphMissingChecker) -> int:
    """Failing findings of ``deskops graph missing`` (the check injected by operations; layer D5)."""
    try:
        findings = find_missing(copy)
    except GraphMissingCheckError as exc:
        raise StepFailed("graph", str(exc)) from exc
    return len([finding for finding in findings if not finding.record])


@contextlib.contextmanager
def _suite_lock(path: str | None) -> Iterator[None]:
    if not path:
        yield
        return
    lock = Path(path)
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _clean_stale_integrate_dirs(own: Path, max_age: float) -> None:
    """Remove ``deskops-integrate-*`` temp dirs left by dead runs (never ``own`` nor a live pid's)."""
    base = Path(tempfile.gettempdir())
    try:
        candidates = sorted(base.glob("deskops-integrate-*"))
    except OSError:
        return
    for path in candidates:
        try:
            if not path.is_dir() or path.resolve() == own.resolve():
                continue
            owner = path / "owner.pid"
            if owner.is_file():
                try:
                    pid = int(owner.read_text(encoding="utf-8").strip())
                except (ValueError, OSError):
                    continue
                if pid <= 0 or _pid_alive(pid):
                    continue
            elif time.time() - path.stat().st_mtime <= max_age:
                continue
            shutil.rmtree(path, ignore_errors=True)
            print(f"limpieza: {path}")
        except OSError:
            continue


def _run_suite(cfg: IntegrateConfig, copy: Path, log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    work = copy.parent
    env = dict(os.environ)
    env["PYTHONPATH"] = str(copy)
    basetemp = f"--basetemp={work / 'pytest'}"
    env["PYTEST_ADDOPTS"] = " ".join(filter(None, [env.get("PYTEST_ADDOPTS", "").strip(), basetemp]))
    with _suite_lock(cfg.tests_lock), log_path.open("wb") as log:
        _clean_stale_integrate_dirs(work, cfg.suite_timeout)
        try:
            proc = subprocess.Popen(
                cfg.suite,
                cwd=copy,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError as exc:
            raise StepFailed("suite", f"no arranca {cfg.suite}: {exc}") from exc
        try:
            code = proc.wait(timeout=cfg.suite_timeout)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            raise StepFailed("suite", f"timeout tras {cfg.suite_timeout} s") from None
    if code != 0:
        raise StepFailed("suite", f"codigo {code}, log {log_path}")


def _append_event(root: Path, task_id: str, result: str, tip: str | None) -> None:
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    log = root / "runs" / "hooks" / "events.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as handle:
        handle.write(f"{stamp} {task_id} integrate {result} {(tip or '')[:SHORT]}\n")


def extend_tip(root: Path, tip: str, remote: str | None = None, branch: str | None = None) -> str:
    """HEAD when only desk commits (``desk/``, ``.sldb/``, ``runs/``) follow the closeout commit, else ``tip``.

    When the configured remote branch is an ancestor of HEAD (a merge of it after the closeout), the
    code that merge brought from the remote is not counted: only the non-merge commits of
    ``tip..HEAD`` that the remote branch lacks are checked.
    """
    head = _run(["git", "rev-parse", "HEAD"], root)
    if head.returncode != 0 or head.stdout.strip() == tip:
        return tip
    head_sha = head.stdout.strip()
    remote_sha = None
    if remote and branch:
        fetched = _run(["git", "fetch", "-q", remote, branch], root)
        if fetched.returncode == 0:
            ref = _run(["git", "rev-parse", "FETCH_HEAD"], root)
            candidate = ref.stdout.strip() if ref.returncode == 0 else ""
            if candidate and _run(["git", "merge-base", "--is-ancestor", candidate, head_sha], root).returncode == 0:
                remote_sha = candidate
    if remote_sha is None:
        diff = _run(["git", "diff", "--name-only", f"{tip}..{head_sha}"], root)
    else:
        diff = _run(
            ["git", "log", "--no-merges", "--name-only", "--format=", head_sha, f"^{tip}", f"^{remote_sha}"], root
        )
    if diff.returncode != 0:
        return tip
    if any(not path.startswith(DESK_ONLY_PREFIXES) for path in diff.stdout.splitlines() if path):
        return tip
    return head_sha


def _integrate_config(root: Path) -> tuple[DeskConfig, IntegrateConfig]:
    config = DeskConfig.load(root / "desk")
    cfg = config.integrate
    if cfg is None:
        raise UsageError("falta el campo integrate en desk/config.json")
    if not cfg.suite:
        raise UsageError(
            "falta integrate.suite (es de máquina: deskops config set integrate.suite '[...]' en "
            "desk/config.local.json)"
        )
    return config, cfg


def _resolve_integrate_target(
    root: Path, cfg: IntegrateConfig, task_id: str, phase_id: str | None
) -> tuple[Path, str, list[str], str, list[str], list[str], str | None]:
    if phase_id:
        if cfg.mode == "pr":
            raise UsageError("--phase no aplica con integrate en modo pr: la fase se integra con un push directo")
        task_ids, codes, tip, validation, closing_commit = resolve_phase(root, phase_id)
        print(f"fase {phase_id}: {', '.join(task_ids)}")
        return root, phase_id, task_ids, tip, codes, validation, closing_commit
    repo = root
    if cfg.mode == "pr":
        from deskops.runtime.dispatch import pr_task_root

        repo = pr_task_root(root, task_id)  # task/<id> lives in its own worktree, not in the main checkout
        if repo != root:
            print(f"modo pr: rama task/{task_id} en el worktree {repo}")
    tip, code = load_closed_task(repo, task_id)
    return repo, task_id, [task_id], tip, [code], [], None


def _execute_integration_steps(
    root: Path,
    config: DeskConfig,
    cfg: IntegrateConfig,
    label: str,
    task_ids: list[str],
    tip: str,
    codes: list[str],
    dry_run: bool,
    temps: list[Path],
    validation: list[str],
    closing_commit: str | None,
    phase_id: str | None,
    find_missing: GraphMissingChecker | None,
    repo: Path,
) -> tuple[int | None, str, str]:
    """Run _steps mapping its terminal exceptions to (exit code, event result, tip)."""
    try:
        new_tip = _steps(
            repo,
            config,
            cfg,
            label,
            task_ids,
            tip,
            codes,
            dry_run,
            temps,
            log_root=root,
            validation=validation,
            closing_commit=closing_commit,
            phase_id=phase_id,
            find_missing=find_missing,
        )
        return None, "ok", new_tip
    except AlreadyIntegrated:
        print(f"ya integrado: {tip[:SHORT]}")
        if not dry_run:
            _resolve_failed(root, cfg, label)
        return 0, "ya-integrado", tip
    except StepFailed as exc:
        print(f"fallo: {exc.step}: {exc.detail}")
        return 1, f"fallo:{exc.step}", tip


def integrate(
    root: Path,
    task_id: str,
    dry_run: bool,
    phase_id: str | None = None,
    find_missing: GraphMissingChecker | None = None,
) -> int:
    config, cfg = _integrate_config(root)
    repo, label, task_ids, tip, codes, validation, closing_commit = _resolve_integrate_target(
        root, cfg, task_id, phase_id
    )
    extended = extend_tip(repo, tip, cfg.remote_url, cfg.branch)
    if extended != tip:
        tip = extended
        print(f"tip extendido a {tip[:SHORT]}: solo commits de desk")
    temps: list[Path] = []
    result = "ok"
    try:
        exit_code, result, tip = _execute_integration_steps(
            root,
            config,
            cfg,
            label,
            task_ids,
            tip,
            codes,
            dry_run,
            temps,
            validation,
            closing_commit,
            phase_id,
            find_missing,
            repo,
        )
        if exit_code is not None:
            return exit_code
    finally:
        for temp in temps:
            shutil.rmtree(temp, ignore_errors=True)
        _append_event(root, label, result if not (dry_run and result == "ok") else "dry-run", tip)
    if not dry_run and cfg.mode != "pr":
        _resolve_failed(root, cfg, label)
    verb = "simulado" if dry_run else "integrado"
    where = f"en PR a {cfg.branch}" if cfg.mode == "pr" else f"en {cfg.branch}"
    print(f"{verb} {' '.join(code[:SHORT] for code in codes)} {tip[:SHORT]} {where}")
    return 0


def _resolve_failed(root: Path, cfg: IntegrateConfig, current: str) -> None:
    """Move to ``done`` the failed integrate jobs whose closing commit is already in the remote branch."""
    failed = queue_dir(root) / "failed"
    if not failed.is_dir():
        return
    if _run(["git", "fetch", "-q", cfg.remote_url, cfg.branch], root).returncode != 0:
        return
    remote = _run(["git", "rev-parse", "FETCH_HEAD"], root).stdout.strip()
    if not remote:
        return
    for path in sorted(failed.glob("*.json")):
        try:
            job = _read_job(path)
            if job.get("kind") != "integrate" or not job.get("task_id"):
                continue
            found = _run(["git", "log", "-1", "--format=%H", f"--grep=^Task-Id: {job['task_id']}$", cfg.branch], root)
            sha = found.stdout.strip() if found.returncode == 0 else ""
            if not sha or _run(["git", "merge-base", "--is-ancestor", sha, remote], root).returncode != 0:
                continue
            line = f"resuelto por integrate {current}: {sha} ya en origin/{cfg.branch}\n"
            if job.get("log"):
                log = Path(str(job["log"]))
                log.parent.mkdir(parents=True, exist_ok=True)
                existing = log.read_text(encoding="utf-8") if log.is_file() else ""
                with log.open("a", encoding="utf-8") as handle:
                    handle.write(("\n" if existing and not existing.endswith("\n") else "") + line)
            done = queue_dir(root) / "done"
            done.mkdir(parents=True, exist_ok=True)
            path.rename(done / path.name)
            print(f"integrate fallido resuelto: {job.get('id', path.stem)}")
        except (OSError, ValueError):
            continue


def _make_integration_copy(root: Path, cfg: IntegrateConfig, tip: str, temps: list[Path]) -> tuple[Path, Path]:
    work = Path(tempfile.mkdtemp(prefix="deskops-integrate-"))
    temps.append(work)
    (work / "owner.pid").write_text(f"{os.getpid()}\n", encoding="utf-8")
    copy = work / "copia"
    _git_step(root, "clone", "-q", "--no-hardlinks", str(root), str(copy), step="copia")
    _git_step(copy, "checkout", "-q", "--detach", tip, step="copia")
    _git_step(copy, "remote", "set-url", "origin", cfg.remote_url, step="copia")
    _git_step(copy, "fetch", "-q", "origin", cfg.branch, step="copia")
    return work, copy


def _check_fast_forward(copy: Path, remote_ref: str, tip: str) -> None:
    if _run(["git", "merge-base", "--is-ancestor", "HEAD", remote_ref], copy).returncode == 0:
        raise AlreadyIntegrated()
    if _run(["git", "merge-base", "--is-ancestor", remote_ref, "HEAD"], copy).returncode != 0:
        raise StepFailed("fast-forward", f"{remote_ref} no es ancestro de {tip[:SHORT]}")


def _run_integration_suites(
    copy: Path, cfg: IntegrateConfig, label: str, validation: list[str] | None, logs: Path, remote_ref: str
) -> None:
    changed = _git_step(copy, "diff", "--name-only", remote_ref, "HEAD", step="suite").splitlines()
    if any(not path.startswith(DESK_ONLY_PREFIXES) for path in changed if path):
        _run_suite(cfg, copy, logs / f"integrate-{label}.log")
    for index, command in enumerate(validation or []):
        try:
            _run_suite(
                cfg.model_copy(update={"suite": ["sh", "-c", command]}),
                copy,
                logs / f"integrate-{label}-fase-{index}.log",
            )
        except StepFailed as exc:
            raise StepFailed("validacion", f"{command}: {exc.detail}") from exc


def _check_committed_store(copy: Path, work: Path) -> None:
    store_text = _show(copy, "HEAD", ".sldb/store.yaml")
    if store_text is None:
        raise StepFailed("store", ".sldb/store.yaml ausente en el commit")
    committed_store = work / "committed-store"
    committed_store.mkdir()
    (committed_store / "store.yaml").write_text(store_text, encoding="utf-8")
    from sldb.api import DeclaredStore

    try:
        store = DeclaredStore.at(committed_store).load_declaration()
    except Exception as exc:  # noqa: BLE001 - una declaración ilegible es un fallo del gate «store»
        raise StepFailed("store", f".sldb/store.yaml no se lee: {exc}") from exc
    for path in _collect_paths(store.model_dump()):
        if path.startswith("../"):
            continue
        if _run(["git", "cat-file", "-e", f"HEAD:{path.rstrip('/') or '.'}"], copy).returncode != 0:
            raise StepFailed("store", f"ruta ausente en el commit: {path}")


def _check_graph_gate(copy: Path, work: Path, remote_ref: str, find_missing: GraphMissingChecker | None) -> None:
    base = work / "base"
    _git_step(copy, "worktree", "add", "-q", "--detach", str(base), remote_ref, step="graph")
    try:
        if find_missing is None:
            raise StepFailed(
                "graph",
                "integrate needs a find_missing checker (ops.graph.checks, injected by "
                "deskops.operations) to run the graph gate.",
            )
        tip_missing = _missing_count(copy, find_missing)
        base_missing = _missing_count(base, find_missing)
    except StepFailed:
        raise
    except Exception as exc:  # noqa: BLE001 - a graph that cannot be read is a failed gate
        raise StepFailed("graph", f"{type(exc).__name__}: {exc}") from exc
    if tip_missing > base_missing:
        raise StepFailed("graph", f"faltantes {tip_missing} en el tip > {base_missing} en {remote_ref}")


def _phase_closing_commit(
    root: Path, copy: Path, tip: str, phase_id: str | None, task_ids: list[str], closing_commit: str
) -> str:
    name = (
        _run(["git", "config", "--get", "user.name"], root).stdout.strip()
        or _run(["git", "log", "-1", "--format=%an", tip], root).stdout.strip()
    )
    email = (
        _run(["git", "config", "--get", "user.email"], root).stdout.strip()
        or _run(["git", "log", "-1", "--format=%ae", tip], root).stdout.strip()
    )
    body = "\n".join([f"Fase: {phase_id}", *[f"Task-Id: {task_id}" for task_id in task_ids]])
    _git_step(
        copy,
        "-c",
        f"user.name={name}",
        "-c",
        f"user.email={email}",
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        closing_commit,
        "-m",
        body,
        step="commit-fase",
    )
    pushed_tip = _git_step(copy, "rev-parse", "HEAD", step="commit-fase")
    print(f"commit de cierre de fase: {pushed_tip[:SHORT]}")
    return pushed_tip


def _integration_pushes(
    copy: Path, remote_ref: str, pushed_tip: str, codes: list[str], phase_id: str | None, branch: str
) -> list[str]:
    pushes: list[str] = []
    if phase_id is None:
        code = codes[0]
        code_in_origin = _run(["git", "merge-base", "--is-ancestor", code, remote_ref], copy).returncode == 0
        if code_in_origin:
            print(f"código ya en origin: {code[:SHORT]}")
        code_ff = (
            not code_in_origin and _run(["git", "merge-base", "--is-ancestor", remote_ref, code], copy).returncode == 0
        )
        if not code_in_origin and not code_ff:
            print(f"código va con el tip: {code[:SHORT]}")
        pushes = [f"git push origin {code}:{branch}"] if code_ff else []
    pushes.append(f"git push origin {pushed_tip}:{branch}")
    return pushes


def _steps(
    root: Path,
    config: DeskConfig,
    cfg: IntegrateConfig,
    label: str,
    task_ids: list[str],
    tip: str,
    codes: list[str],
    dry_run: bool,
    temps: list[Path],
    log_root: Path | None = None,
    validation: list[str] | None = None,
    closing_commit: str | None = None,
    phase_id: str | None = None,
    find_missing: GraphMissingChecker | None = None,
) -> str:
    """The gates and pushes; ``root`` is the repo holding the tip, ``log_root`` where runs/ logs go.

    Returns the pushed sha: ``tip``, or the phase closing commit created over it when the phase
    declares one. ``label`` names the suite log and the event (a task id, or a phase id)."""
    branch = cfg.branch
    remote_ref = f"origin/{branch}"
    reason = wait_reason(config)
    if reason:
        raise StepFailed("memoria", reason)
    work, copy = _make_integration_copy(root, cfg, tip, temps)
    _check_fast_forward(copy, remote_ref, tip)
    logs = (log_root or root) / "runs" / "queue" / "logs"
    _run_integration_suites(copy, cfg, label, validation, logs, remote_ref)
    _check_committed_store(copy, work)
    _check_graph_gate(copy, work, remote_ref, find_missing)
    pushed_tip = _phase_closing_commit(root, copy, tip, phase_id, task_ids, closing_commit) if closing_commit else tip
    env = dict(os.environ)
    env.update(cfg.push_env)
    if cfg.mode == "pr":
        _open_pr(root, copy, cfg, task_ids[0], tip, codes[0], env, dry_run)
        return tip
    pushes = _integration_pushes(copy, remote_ref, pushed_tip, codes, phase_id, branch)
    if dry_run:
        for line in pushes:
            print(f"dry-run: {line}")
    else:
        for line in pushes:
            _git_step(copy, *line.split()[1:], step="push", env=env)
    if cfg.tools_checkout and not dry_run:
        tools = Path(cfg.tools_checkout)
        _git_step(tools, "fetch", "origin", step="herramientas")
        _git_step(tools, "checkout", "--detach", remote_ref, step="herramientas")
    return pushed_tip


def _task_title(root: Path, tip: str, task_id: str) -> str:
    """First ``# `` heading of the last recorded version of the task document (task id when none)."""
    task_rel = f"desk/tasks/{task_id}.md"
    text = _show(root, "HEAD", task_rel)
    if text is None:
        before = _run(["git", "log", "-1", "--format=%H", f"{tip}^", "--", task_rel], root)
        revision = before.stdout.strip() if before.returncode == 0 else ""
        text = _show(root, revision, task_rel) if revision else None
    for line in (text or "").splitlines():
        if line.startswith("# "):
            return line[2:].strip() or task_id
    return task_id


def _open_pr(
    root: Path,
    copy: Path,
    cfg: IntegrateConfig,
    task_id: str,
    tip: str,
    code: str,
    env: dict[str, str],
    dry_run: bool,
) -> None:
    """pr mode: push the tip as ``task/<id>`` and open the PR to ``cfg.branch`` unless one is open already."""
    from deskops.runtime.dispatch import task_branch

    head = task_branch(task_id)
    title = _task_title(root, tip, task_id)
    closeout = _git_step(copy, "log", "-1", "--format=%B", tip, step="pr")
    body = f"Task-Id: {task_id}\n\nCodigo: {code}\nCierre: {tip}\n\n{closeout}\n"
    push = f"git push origin {tip}:refs/heads/{head}"
    create = f"gh pr create --base {cfg.branch} --head {head} --title {title!r}"
    if dry_run:
        print(f"dry-run: {push}")
        print(f"dry-run: {create}")
        return
    _git_step(copy, *push.split()[1:], step="push", env=env)
    listed = _run(
        [
            "gh",
            "pr",
            "list",
            "--head",
            head,
            "--base",
            cfg.branch,
            "--state",
            "open",
            "--json",
            "url",
            "--jq",
            ".[0].url",
        ],
        copy,
        env,
    )
    if listed.returncode != 0:
        raise StepFailed("pr", f"gh pr list: {' '.join((listed.stderr or listed.stdout).split())}")
    url = listed.stdout.strip()
    if not url or url == "null":
        made = _run(
            ["gh", "pr", "create", "--base", cfg.branch, "--head", head, "--title", title, "--body", body], copy, env
        )
        if made.returncode != 0:
            raise StepFailed("pr", f"gh pr create: {' '.join((made.stderr or made.stdout).split())}")
        url = made.stdout.strip().splitlines()[-1] if made.stdout.strip() else ""
    print(f"PR: {url}")
