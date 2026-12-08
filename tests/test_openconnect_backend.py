import json
import subprocess

import pytest

from core.models.vpn_start_error import VpnStartError
from services.windows.openconnect_backend import OpenconnectBackend

PIN = "pin-sha256:" + "A" * 43 + "="
COOKIE_LINE = b"COOKIE='SVPNCOOKIE=abc+/=='\r\nHOST='10.0.0.1'\r\n"


class FakeCredentials:
    def __init__(self, password="segredo"):
        self.password = password

    def read(self, target):
        return self.password


class Machine:
    """Simula o openconnect de autenticação, o schtasks e o componente elevado."""

    def __init__(self, tmp_path):
        self.tmp_path = tmp_path
        self.status_path = tmp_path / "status.json"
        self.request_path = tmp_path / "request.json"
        self.stop_path = tmp_path / "stop"
        self.log_path = tmp_path / "openconnect.log"
        self.profile = tmp_path / "trabalho.conf"
        self.profile.write_text("host = 10.0.0.1\nport = 10443\nusername = alguem\n")
        (tmp_path / "servers.json").write_text(json.dumps({"10.0.0.1:10443": PIN}))

        self.calls = []
        self.requests = []
        self.alive = set()
        self.auth_result = subprocess.CompletedProcess([], 0, COOKIE_LINE, b"")
        self.task_returncode = 0
        self.helper_reply = {"state": "running", "pid": 500}
        self.now = 0.0

    def run(self, args, **kwargs):
        self.calls.append((args, kwargs))
        if args[0] != "schtasks":
            return self.auth_result
        if self.task_returncode == 0 and self.helper_reply is not None:
            request = json.loads(self.request_path.read_text())
            self.requests.append(request)
            self.write_status(id=request["id"], **self.helper_reply)
            if "pid" in self.helper_reply:
                self.alive.add(self.helper_reply["pid"])
        return subprocess.CompletedProcess(args, self.task_returncode, b"", b"")

    def popen(self, args, **kwargs):
        raise AssertionError("não usado")

    def write_status(self, **status):
        self.status_path.write_text(json.dumps(status))

    def sleep(self, seconds):
        self.now += seconds

    def backend(self, credentials=None):
        return OpenconnectBackend(
            command_runner=self,
            credential_store=credentials or FakeCredentials(),
            openconnect_path="openconnect.exe",
            servers_path=str(self.tmp_path / "servers.json"),
            status_path=str(self.status_path),
            log_path=str(self.log_path),
            request_dir=str(self.tmp_path),
            is_openconnect=lambda pid: pid in self.alive,
            sleep=self.sleep,
            clock=lambda: self.now,
        )


@pytest.fixture
def machine(tmp_path):
    return Machine(tmp_path)


def test_start_autentica_com_senha_pela_entrada_padrao_e_aciona_a_tarefa(machine):
    pid = machine.backend().start(str(machine.profile))

    assert pid == 500
    auth_args, auth_kwargs = machine.calls[0]
    assert "--authenticate" in auth_args and "--non-inter" in auth_args
    assert f"--servercert={PIN}" in auth_args
    assert "segredo" not in " ".join(auth_args)
    assert auth_kwargs["input"] == b"segredo\n"
    assert machine.calls[1][0] == ["schtasks", "/Run", "/TN", "OpenFortVPN-gui"]
    assert machine.requests[0]["server"] == "10.0.0.1:10443"
    assert machine.requests[0]["cookie"] == "SVPNCOOKIE=abc+/=="
    assert "segredo" not in json.dumps(machine.requests[0])
    assert not machine.request_path.exists()


def test_senha_recusada_tenta_uma_unica_vez_e_nao_aciona_a_tarefa(machine):
    machine.auth_result = subprocess.CompletedProcess(
        [], 1, b"", b"Server certificate verify failed: signer not found\nFailed to complete authentication\n"
    )
    with pytest.raises(VpnStartError, match="autenticação recusada"):
        machine.backend().start(str(machine.profile))
    assert len(machine.calls) == 1


def test_certificado_diferente_do_registrado(machine):
    machine.auth_result = subprocess.CompletedProcess(
        [], 1, b"", b"None of the 1 fingerprint(s) specified via --servercert match server's certificate: x\n"
    )
    with pytest.raises(VpnStartError, match="certificado do servidor mudou"):
        machine.backend().start(str(machine.profile))


def test_servidor_nao_registrado_nao_envia_a_senha(machine):
    machine.profile.write_text("host = outro\nusername = alguem\n")
    with pytest.raises(VpnStartError, match="não registrado"):
        machine.backend().start(str(machine.profile))
    assert machine.calls == []


def test_sem_senha_cadastrada(machine):
    with pytest.raises(VpnStartError, match="senha não cadastrada"):
        machine.backend(FakeCredentials(password=None)).start(str(machine.profile))


def test_tarefa_indisponivel_apaga_o_pedido_com_o_cookie(machine):
    machine.task_returncode = 1
    with pytest.raises(VpnStartError, match="tarefa agendada"):
        machine.backend().start(str(machine.profile))
    assert not machine.request_path.exists()


def test_componente_elevado_sem_resposta_pede_parada(machine):
    machine.helper_reply = None
    with pytest.raises(VpnStartError, match="não respondeu"):
        machine.backend().start(str(machine.profile))
    assert machine.stop_path.exists()
    assert not machine.request_path.exists()


def test_erro_do_componente_elevado_vira_mensagem(machine):
    machine.helper_reply = {"state": "error", "error": "unknown_server"}
    with pytest.raises(VpnStartError, match="servidor não registrado"):
        machine.backend().start(str(machine.profile))


def test_stop_pede_parada_da_sessao_atual_e_deixa_de_contar_como_ativa(machine):
    backend = machine.backend()
    pid = backend.start(str(machine.profile))
    assert backend.is_running(pid) and machine.backend().is_running(None)

    machine.backend().stop(None)

    assert machine.stop_path.read_text() == machine.requests[0]["id"]
    assert not backend.is_running(pid)
    assert not machine.backend().is_running(None)


def test_nova_conexao_espera_a_sessao_anterior_encerrar(machine):
    machine.write_status(id="antiga", pid=400, state="running")
    machine.alive.add(400)
    with pytest.raises(VpnStartError, match="sessão anterior"):
        machine.backend().start(str(machine.profile))
    assert machine.calls == []


def test_poll_outcome_traz_a_ultima_linha_do_log(machine):
    machine.write_status(id="x", pid=500, state="exited", exit_code=1)
    machine.log_path.write_text("Connected\nCookie was rejected by server\n")

    outcome = machine.backend().poll_outcome(500)

    assert not outcome.succeeded
    assert outcome.exit_code == 1
    assert outcome.message == "Cookie was rejected by server"


def test_sem_status_nao_ha_conexao(machine):
    assert not machine.backend().is_running(None)
