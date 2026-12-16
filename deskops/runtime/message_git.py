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


def commitear_nota(root: Path, paths: list[Path], stem: str, target_project: str) -> str:
    """Commitea en ``root`` la nota y su track; devuelve el sha del commit.

    Solo stagea y commitea ``paths`` (la nota y el store destino), con rutas
    explícitas: cambios ajenos en otras rutas, o en el index, quedan intactos.
    """
    _git(root, "add", "-A", "--", *[str(path) for path in paths])
    staged = _git(root, "diff", "--cached", "--quiet")
    if staged.returncode == 0:
        raise _refuse(root, "la nota no dejó cambios para commitear.")
    message = f"desk: nota {stem} para {target_project} [skip ci]"
    committed = _git(root, "commit", "-q", "-m", message, "--", *[str(path) for path in paths])
    if committed.returncode != 0:
        detail = (committed.stderr or committed.stdout).strip()
        raise _refuse(root, f"no se pudo commitear la nota ({detail or 'commit falló'}).")
    return _git(root, "rev-parse", "HEAD").stdout.strip()
