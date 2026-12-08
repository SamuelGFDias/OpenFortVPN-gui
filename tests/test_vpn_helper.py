"""O componente elevado (windows/vpn-helper.ps1) precisa recusar pedidos forjados.

Roda o script de verdade, sem elevação, com pastas temporárias; nenhum caso chega a iniciar o
OpenConnect.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="componente exclusivo do Windows")

HELPER = Path(__file__).resolve().parent.parent / "windows" / "vpn-helper.ps1"
SESSION_ID = "11111111-2222-3333-4444-555555555555"
PIN = "pin-sha256:" + "A" * 43 + "="


@pytest.fixture
def dirs(tmp_path):
    install, data, request = tmp_path / "install", tmp_path / "data", tmp_path / "request"
    for d in (install, data, request):
        d.mkdir()
    (install / "servers.json").write_text(json.dumps({"vpn.example.com:10443": PIN}))
    return install, data, request


def run_helper(dirs, request: dict | None) -> tuple[int, dict | None]:
    install, data, request_dir = dirs
    if request is not None:
        (request_dir / "request.json").write_text(json.dumps(request))
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-File", str(HELPER), "-InstallDir", str(install), "-DataDir", str(data),
         "-RequestDir", str(request_dir)],
        capture_output=True,
        timeout=60,
    )
    status_path = data / "status.json"
    status = json.loads(status_path.read_text(encoding="utf-8-sig")) if status_path.exists() else None
    return result.returncode, status


def request(server="vpn.example.com:10443", cookie="SVPNCOOKIE=abc", session_id=SESSION_ID):
    return {"id": session_id, "server": server, "cookie": cookie}


@pytest.mark.parametrize(
    "fields",
    [
        {"server": "vpn.example.com:10443 --script=calc.exe"},
        {"server": "vpn.example.com:10443\n--script=x"},
        {"cookie": "SVPNCOOKIE=abc\nSVPNCOOKIE=def"},
        {"cookie": "SVPNCOOKIE=abc def"},
        {"cookie": "outro=abc"},
    ],
)
def test_pedido_mal_formado_e_recusado(dirs, fields):
    code, status = run_helper(dirs, request(**fields))
    assert code == 2
    assert status == {"id": SESSION_ID, "state": "error", "error": "invalid_request"}


def test_servidor_fora_da_lista_do_instalador_e_recusado(dirs):
    code, status = run_helper(dirs, request(server="evil.example.com:443"))
    assert code == 2
    assert status["error"] == "unknown_server"


def test_sem_openconnect_instalado(dirs):
    code, status = run_helper(dirs, request())
    assert code == 2
    assert status["error"] == "openconnect_missing"


@pytest.mark.parametrize("session_id", ["", "../../x", "1111"])
def test_identificador_invalido_nao_gera_status(dirs, session_id):
    code, status = run_helper(dirs, request(session_id=session_id))
    assert code == 2
    assert status is None


def test_sem_pedido_nao_faz_nada(dirs):
    code, status = run_helper(dirs, None)
    assert code == 2
    assert status is None
