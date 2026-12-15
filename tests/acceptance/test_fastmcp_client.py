"""Los comandos cliente de FastMCP contra `sldb mcp` con la extensión mínima de deskops.

Verificado con fastmcp 4.2.9 y mcp 2.3.0 (los comandos ya no son los de la v3 que nombra la
tarea: `call`, `generate-cli`, `inspect` e `install` siguen existiendo). Resultado y límites
en `docs/mcp-fastmcp.md`; en resumen:

- `fastmcp call --command "<python -m sldb mcp ... --extension deskops.surfaces.mcp_extension:register>"`
  llega a las herramientas de la extensión (y a las del servidor).
- `fastmcp generate-cli <mcp.json>` produce `cli.py` y `SKILL.md` que invocan la sonda, con la
  forma `cli.py call-tool <herramienta> --arg ...` (dos niveles, no una plana por herramienta).
- `fastmcp inspect` solo acepta un `.py` que exporta el objeto servidor (o un `fastmcp.json`);
  un MCPConfig se rechaza y el comando `sldb mcp` no es inspeccionable tal cual.
- `fastmcp install claude-code` también solo acepta el `.py` (un MCPConfig se rechaza) y lo
  instala como `uv run ... fastmcp run <srv.py>` SIN `--transport stdio`: el valor por defecto
  de `fastmcp run` es streamable-http (puerto 8000), así que sin corregirlo a mano la entrada
  que deja en Claude Code no sirve por stdio. Con `--transport stdio` sí responde.

Sin el binario `fastmcp` (o sin el extra `mcp` de sldb) estos tests se saltan; la extensión
`deskops.surfaces.mcp_extension` se importa igual, así que su ausencia es un fallo, no un salto.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import deskops.surfaces.mcp_extension as mcp_extension

REPO = Path(__file__).resolve().parent.parent
STORE = REPO / ".sldb"
EXTENSION = "deskops.surfaces.mcp_extension:register"
FASTMCP = shutil.which("fastmcp")

pytestmark = pytest.mark.skipif(
    FASTMCP is None or importlib.util.find_spec("mcp") is None,
    reason="fastmcp y el extra mcp de sldb no están instalados en este entorno",
)


@pytest.fixture(scope="module")
def server_command() -> str:
    """El comando stdio de `sldb mcp` con la extensión mínima de deskops (nivel 0)."""
    return " ".join(
        [
            sys.executable,
            "-m",
            "sldb",
            "mcp",
            "--store",
            str(STORE),
            "--level",
            "0",
            "--actor",
            "agent:fastmcp-test",
            "--extension",
            EXTENSION,
        ]
    )


@pytest.fixture(scope="module")
def server_py(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Un `.py` que exporta el servidor ya construido: lo que `inspect` e `install` aceptan."""
    path = tmp_path_factory.mktemp("fastmcp") / "srv.py"
    path.write_text(
        "from sldb.mcp.server import build_server\n"
        "from deskops.surfaces.mcp_extension import register\n\n"
        f"server = build_server({str(STORE)!r}, level=0, actor='agent:fastmcp-test', extensions=[register])\n"
    )
    return path


@pytest.fixture(scope="module")
def mcp_config(tmp_path_factory: pytest.TempPathFactory, server_command: str) -> Path:
    """El MCPConfig JSON de ese mismo servidor, con nombre propio."""
    path = tmp_path_factory.mktemp("fastmcp-config") / "mcp.json"
    argv = server_command.split()
    path.write_text(json.dumps({"mcpServers": {"sldb-deskops": {"command": argv[0], "args": argv[1:]}}}))
    return path


def run_fastmcp(*args: str, env: dict[str, str] | None = None, timeout: int = 180) -> subprocess.CompletedProcess:
    """Corre el binario `fastmcp` con `args` y devuelve el proceso terminado."""
    return subprocess.run(
        [FASTMCP, *args], capture_output=True, text=True, timeout=timeout, env=env or os.environ.copy()
    )


def test_extension_registers_probe_tools() -> None:
    """La extensión conserva las herramientas de sonda: `register` existe y es llamable."""
    assert callable(mcp_extension.register)


def test_fastmcp_call_reaches_the_extension_tool(server_command: str) -> None:
    """`fastmcp call --command ... deskops_probe_ping` devuelve la respuesta de la sonda."""
    done = run_fastmcp("call", "--command", server_command, "deskops_probe_ping", "message=hola", "--json")

    assert done.returncode == 0, done.stderr + done.stdout
    answer = json.loads(done.stdout)
    assert answer["is_error"] is False
    assert answer["structured_content"] == {"pong": "hola", "level": 0, "actor": "agent:fastmcp-test"}


def test_fastmcp_generate_cli_invokes_the_extension_tool(mcp_config: Path, tmp_path: Path) -> None:
    """`fastmcp generate-cli <mcp.json>` deja `cli.py` y un SKILL.md que invocan la sonda."""
    done = run_fastmcp("generate-cli", str(mcp_config), "--output", str(tmp_path / "cli.py"), "--force")

    assert done.returncode == 0, done.stderr + done.stdout
    skill = (tmp_path / "SKILL.md").read_text()
    assert "deskops_probe_ping" in skill and "call-tool deskops_probe_ping" in skill
    called = subprocess.run(
        [sys.executable, str(tmp_path / "cli.py"), "call-tool", "deskops_probe_ping", "--message", "desde-cli"],
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert called.returncode == 0, called.stderr + called.stdout
    assert json.loads(called.stdout) == {"pong": "desde-cli", "level": 0, "actor": "agent:fastmcp-test"}


def test_fastmcp_inspect_only_accepts_a_python_file(server_py: Path, mcp_config: Path) -> None:
    """`inspect` lee el `.py` que exporta el servidor; un MCPConfig no es inspeccionable."""
    done = run_fastmcp("inspect", f"{server_py}:server", "--skip-env")

    assert done.returncode == 0, done.stderr + done.stdout
    assert "deskops_probe_ping" in done.stdout or "Tools:" in done.stdout
    as_json = run_fastmcp("inspect", f"{server_py}:server", "--format", "mcp", "--skip-env")
    assert as_json.returncode == 0, as_json.stderr + as_json.stdout
    assert "deskops_probe_ping" in as_json.stdout

    rejected = run_fastmcp("inspect", str(mcp_config))
    assert rejected.returncode != 0
    assert (
        "not supported" in rejected.stdout + rejected.stderr
        or "Could not load module" in rejected.stdout + rejected.stderr
    )


def test_fastmcp_install_claude_code(server_py: Path, mcp_config: Path, tmp_path: Path) -> None:
    """`install claude-code` rechaza el MCPConfig y, con el `.py`, deja una entrada sin stdio.

    La entrada instalada es `uv run ... fastmcp run <srv.py>` sin `--transport stdio`, así que
    tal cual arranca streamable-http (puerto 8000) y no el stdio que Claude Code habla: el
    límite queda fijado aquí hasta que install lo escriba bien o se instale a mano el comando
    `python -m sldb mcp ... --extension ...`.
    """
    rejected = run_fastmcp("install", "claude-code", str(mcp_config))
    assert rejected.returncode != 0 and "not supported" in rejected.stdout + rejected.stderr

    claude = shutil.which("claude")
    if claude is None:
        pytest.skip("no hay binario `claude` para instalar el servidor en Claude Code")
    import sldb.api

    # sldb es un paquete namespace (Polylith): sin __file__ propio. Su api vive en
    # <repo>/components/sldb/api/__init__.py, así que la raíz del repo está tres niveles arriba.
    sldb_root = Path(sldb.api.__file__).resolve().parents[3]
    fake_home = tmp_path / "home"
    fake_home.mkdir(exist_ok=True)
    env = os.environ.copy()
    env["HOME"] = str(fake_home)
    done = run_fastmcp(
        "install",
        "claude-code",
        str(server_py),
        "--with-editable",
        str(REPO),
        "--with-editable",
        str(sldb_root),
        env=env,
    )

    assert done.returncode == 0, done.stderr + done.stdout
    config = json.loads((fake_home / ".claude.json").read_text())
    entries = [
        entry
        for project in config.get("projects", {}).values()
        for entry in project.get("mcpServers", {}).values()
        if str(server_py) in entry.get("args", [])
    ]
    assert entries, config
    [entry] = entries
    assert entry["command"] == "uv" and "fastmcp" in entry["args"] and str(server_py) in entry["args"]
    assert "--transport" not in entry["args"] and "stdio" not in entry["args"]
