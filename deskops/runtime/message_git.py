"""Entrega por git de una nota de inbox: guarda del checkout destino y commit.

`message send` escribe en el checkout que el registro nombra para el desk
destino. Si ese checkout es un repo git con origin (upstream de la rama o
`origin/<rama>`), la nota solo se escribe cuando está
limpio y al día con su origin, y queda commiteada allí (nota y su track en el
store); si está sucio, atrás o en HEAD detached se niega antes de escribir,
nombrando el checkout. Un destino sin repo git, o sin origin contra el que
contrastar, conserva el comportamiento histórico: la nota se escribe sin commit.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from deskops.runtime.git import _git


def _refuse(root: Path, reason: str) -> ValueError:
    return ValueError(f"message send: no se escribió la nota en el checkout destino {root}: {reason}")


def git_root(repo_root: Path) -> Path | None:
    """Raíz del repo git que contiene a ``repo_root``, o None si no es un checkout git."""
    result = _git(repo_root, "rev-parse", "--show-toplevel")
    if result.returncode != 0:
        return None
    top = result.stdout.strip()
    return Path(top).resolve() if top else None


def _upstream_ref(root: Path, branch: str) -> str | None:
    """Ref contra la que se mide el atraso: el upstream de la rama o `origin/<rama>`."""
    upstream = _git(root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    if upstream.returncode == 0 and upstream.stdout.strip():
        return upstream.stdout.strip()
    origin_branch = f"origin/{branch}"
    check = _git(root, "rev-parse", "--verify", "--quiet", f"refs/remotes/{origin_branch}^{{commit}}")
    return origin_branch if check.returncode == 0 else None


def _check_fresh(root: Path, branch: str) -> None:
    """Niega el envío si el checkout está atrás respecto de su origin (tras un fetch)."""
    upstream = _upstream_ref(root, branch)
    if upstream is None:
        return
    remote = upstream.split("/", 1)[0]
    fetched = _git(root, "fetch", "-q", remote)
    if fetched.returncode != 0:
        detail = (fetched.stderr or fetched.stdout).strip()
        raise _refuse(root, f"no se pudo consultar su origin '{remote}' ({detail or 'fetch falló'})")
    behind = _git(root, "rev-list", "--count", f"HEAD..{upstream}")
    count = behind.stdout.strip() if behind.returncode == 0 else ""
    if count not in {"", "0"}:
        raise _refuse(
            root,
            f"está {count} commit(s) atrás de {upstream} (`git pull --ff-only` en ese checkout).",
        )


def _relative(top: Path, path: Path) -> str:
    return os.path.relpath(path.resolve(), top)


def verificar_checkout(repo_root: Path, entrega: list[Path]) -> Path | None:
    """Guarda previa a escribir: repo git limpio en ``entrega``, en una rama, al día y con identidad.

    ``entrega`` son las rutas que esta entrega va a escribir y commitear (la
    nota nueva y el store). Devuelve la raíz git del destino, o None cuando no
    es un repo git con origin. Ante un checkout git con origin que no cumple,
    levanta ValueError nombrándolo, sin escribir nada.
    """
    root = repo_root.resolve()
    top = git_root(root)
    if top is None:
        return None
    branch = _git(root, "symbolic-ref", "--short", "-q", "HEAD").stdout.strip()
    if not branch:  # symbolic-ref falla solo en HEAD detached; una rama sin commits (unborn) es una rama
        raise _refuse(root, "está en HEAD detached; commitear allí perdería la nota.")
    if _upstream_ref(root, branch) is None:
        return None
    # Sucio = cambios sin commitear en las rutas que esta entrega escribe. El
    # resto del checkout (otras notas del inbox incluidas) es trabajo de otra
    # sesión: no bloquea, porque el commit lleva solo esas rutas.
    rutas = [_relative(top, path) for path in entrega]
    status = _git(root, "status", "--porcelain", "-uno", "--", *rutas)
    if status.returncode != 0:
        raise _refuse(root, f"no se pudo leer su estado git: {status.stderr.strip()}")
    if status.stdout.strip():
        first = status.stdout.strip().splitlines()[0]
        raise _refuse(
            root,
            f"tiene sin commitear lo que esta entrega toca (p. ej. '{first}'); "
            "commitea o descarta esos cambios antes de enviar.",
        )
    for key in ("user.name", "user.email"):
        if _git(root, "config", "--get", key).returncode != 0:
            raise _refuse(root, f"falta identidad git ({key}); configúrala antes de enviar.")
    _check_fresh(root, branch)
    return top


def commitear_nota(
    root: Path, paths: list[Path], stem: str, target_project: str, store_before: str | None = None
) -> str:
    """Commitea en ``root`` la nota y solo sus líneas del store; devuelve el sha.

    Usa un índice propio: lo que otra sesión tenga sin commitear (en el index o
    en el mismo ``store.yaml``) queda intacto y no entra al commit.
    """
    note, *rest = paths
    message = f"desk: nota {stem} para {target_project} [skip ci]"
    try:
        return _commit_only_note(root, note, rest[0] if rest else None, store_before, message, _git)
    except ValueError as exc:
        raise _refuse(root, str(exc)) from exc


def _store_with_only(top: Path, store: Path, before: str, git) -> str | None:
    """HEAD's store plus only what this delivery changed (``before`` -> worktree).

    Another session may have ``store.yaml`` modified without committing; a
    three-way merge carries this note's tracking and nothing of that session.
    """
    store_rel = os.path.relpath(store.resolve(), top)
    head = git(top, "show", f"HEAD:{store_rel}")
    if head.returncode != 0:
        return None
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        ours, base, theirs = (Path(tmp) / name for name in ("head", "before", "after"))
        ours.write_text(head.stdout, encoding="utf-8")
        base.write_text(before, encoding="utf-8")
        theirs.write_text(store.read_text(encoding="utf-8"), encoding="utf-8")
        merged = subprocess.run(
            ["git", "merge-file", "-p", str(ours), str(base), str(theirs)], capture_output=True, text=True, check=False
        )
    if merged.returncode != 0:
        raise ValueError("el store.yaml sin commitear choca con el seguimiento de la nota; commitéalo antes de enviar.")
    return merged.stdout


def _commit_only_note(top: Path, note: Path, store: Path | None, before: str | None, message: str, git) -> str:
    """Commit the note and its own store lines with a private index; the new sha.

    The checkout's index and the rest of a dirty ``store.yaml`` stay as they were,
    so another session's uncommitted work neither blocks the note nor leaks into it.
    """
    import tempfile

    old = git(top, "rev-parse", "HEAD").stdout.strip()
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(tmp) / "index"), "LC_ALL": "C"}

        def run(*argv: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                ["git", *argv], cwd=top, env=env, input=stdin, capture_output=True, text=True, check=False
            )

        run("read-tree", "HEAD")
        rels = [os.path.relpath(note.resolve(), top)]
        run("add", "--", rels[0])
        if store is not None and store.is_file():
            store_rel = os.path.relpath(store.resolve(), top)
            content = None if before is None else _store_with_only(top, store, before, git)
            if content is None:
                run("add", "--", store_rel)
            else:
                blob = run("hash-object", "-w", "--stdin", "--path", store_rel, stdin=content).stdout.strip()
                run("update-index", "--add", "--cacheinfo", f"100644,{blob},{store_rel}")
            rels.append(store_rel)
        tree = run("write-tree").stdout.strip()
        if tree == git(top, "rev-parse", "HEAD^{tree}").stdout.strip():
            raise ValueError("la nota no dejó cambios para commitear.")
        sha = run("commit-tree", tree, "-p", old, "-m", message).stdout.strip()
    if not sha or git(top, "update-ref", "-m", message, "HEAD", sha, old).returncode != 0:
        raise ValueError("no se pudo commitear la nota (HEAD cambió durante la entrega).")
    git(top, "reset", "-q", "--", *rels)
    return sha
