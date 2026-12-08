"""`VpnBackend` para Windows, usando o OpenConnect com o protocolo `fortinet`.

O trabalho é dividido por privilégio:

1. A autenticação roda sem elevação (`openconnect --authenticate`): a senha sai do
   Gerenciador de Credenciais e nunca passa pelo componente elevado.
2. O cookie de sessão é entregue, num arquivo de pedido, à tarefa agendada elevada
   (`windows/vpn-helper.ps1`), que cria o adaptador e mantém o túnel.

O servidor e o pin do certificado usados pelo componente elevado vêm de `servers.json`,
gravado pelo instalador numa pasta só de administrador — o pedido não pode escolhê-los.
"""

import json
import os
import re
import subprocess
import time
import uuid
from collections.abc import Callable

from core.interfaces.vpn_backend import VpnBackend
from core.models.connect_outcome import ConnectOutcome
from core.models.vpn_start_error import VpnStartError
from services.command_runner import CommandRunner, SubprocessCommandRunner
from services.json_utils import load_json
from services.profile_config import parse_profile_config
from services.windows import paths
from services.windows.credential_store import WindowsCredentialStore, credential_target
from services.windows.process_list import process_matches

AUTH_TIMEOUT_SECONDS = 30
START_TIMEOUT_SECONDS = 20.0
PREVIOUS_EXIT_TIMEOUT_SECONDS = 20.0
_POLL_SECONDS = 0.25
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_COOKIE_RE = re.compile(r"^COOKIE='(SVPNCOOKIE=[^'\s]+)'\s*$", re.MULTILINE)
_INSTALL_HINT = "execute windows\\install.ps1"

_HELPER_ERRORS = {
    "invalid_request": "o pedido de conexão foi rejeitado pelo componente elevado",
    "unknown_server": f"servidor não registrado — {_INSTALL_HINT} novamente",
    "openconnect_missing": f"OpenConnect não encontrado — {_INSTALL_HINT}",
    "helper_failed": "o componente elevado falhou",
}


def server_key(host: str, port: str) -> str:
    return f"{host.strip()}:{port.strip() or '443'}"


class OpenconnectBackend(VpnBackend):
    def __init__(
        self,
        command_runner: CommandRunner | None = None,
        credential_store=None,
        openconnect_path: str | None = None,
        servers_path: str | None = None,
        status_path: str | None = None,
        log_path: str | None = None,
        request_dir: str | None = None,
        is_openconnect: Callable[[int], bool] | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._runner = command_runner or SubprocessCommandRunner()
        self._credentials = credential_store or WindowsCredentialStore()
        self._openconnect = openconnect_path or paths.openconnect_path()
        self._servers_path = servers_path or paths.servers_path()
        self._status_path = status_path or paths.status_path()
        self._log_path = log_path or paths.log_path()
        request_dir = request_dir or paths.request_dir()
        self._request_path = os.path.join(request_dir, "request.json")
        self._stop_path = os.path.join(request_dir, "stop")
        self._is_openconnect = is_openconnect or (
            lambda pid: process_matches(pid, "openconnect.exe")
        )
        self._sleep = sleep
        self._clock = clock

    # -- VpnBackend -----------------------------------------------------------------

    def start(self, profile_path: str) -> int:
        fields = self._read_profile(profile_path)
        host = fields.get("host", "")
        port = fields.get("port", "") or "443"
        username = fields.get("username", "")
        if not host or not username:
            raise VpnStartError("o perfil precisa de host e username")

        server = server_key(host, port)
        pin = self._registered_pin(server)
        password = self._password(fields, host, port, username)

        self._wait_previous_session()
        cookie = self._authenticate(server, username, password, pin)
        return self._launch_tunnel(server, cookie)

    def stop(self, pid: int | None) -> None:
        # O app não tem permissão para encerrar o processo elevado: pede ao próprio
        # componente elevado, identificando a sessão para não atingir uma futura.
        session_id = self._read_status().get("id")
        if session_id:
            self._write_stop(session_id)

    def is_running(self, pid: int | None) -> bool:
        status = self._read_status()
        if pid is None:
            pid = status.get("pid")
        if not isinstance(pid, int) or pid <= 0:
            return False
        if pid == status.get("pid") and self._stop_requested(status.get("id")):
            # O encerramento leva alguns segundos; já não conta como conexão ativa.
            return False
        return self._is_openconnect(pid)

    def poll_outcome(self, pid: int) -> ConnectOutcome | None:
        status = self._read_status()
        if status.get("pid") != pid or self._is_openconnect(pid):
            return None
        exit_code = status.get("exit_code")
        if exit_code == 0:
            return ConnectOutcome(succeeded=True, exit_code=0)
        return ConnectOutcome(succeeded=False, exit_code=exit_code, message=self._tail_log())

    # -- etapas de start() ----------------------------------------------------------

    def _read_profile(self, profile_path: str) -> dict[str, str]:
        try:
            with open(profile_path, encoding="utf-8-sig") as f:
                return parse_profile_config(f.read())
        except OSError:
            raise VpnStartError("não foi possível ler o perfil") from None

    def _registered_pin(self, server: str) -> str:
        data = load_json(self._servers_path, {})
        pin = data.get(server) if isinstance(data, dict) else None
        if not pin:
            raise VpnStartError(f"servidor {server} não registrado — {_INSTALL_HINT}")
        return pin

    def _password(self, fields: dict[str, str], host: str, port: str, username: str) -> str:
        password = self._credentials.read(credential_target(host, port, username))
        password = password or fields.get("password", "")
        if not password:
            raise VpnStartError(f"senha não cadastrada — {_INSTALL_HINT}")
        return password

    def _wait_previous_session(self) -> None:
        pid = self._read_status().get("pid")
        deadline = self._clock() + PREVIOUS_EXIT_TIMEOUT_SECONDS
        while isinstance(pid, int) and pid > 0 and self._is_openconnect(pid):
            if self._clock() >= deadline:
                raise VpnStartError("a sessão anterior ainda não terminou")
            self._sleep(_POLL_SECONDS)

    def _authenticate(self, server: str, username: str, password: str, pin: str) -> str:
        # Uma única tentativa (`--non-inter`): repetir senha errada pode bloquear a conta.
        args = [
            self._openconnect,
            "--protocol=fortinet",
            "--authenticate",
            "--non-inter",
            "--passwd-on-stdin",
            f"--user={username}",
            f"--servercert={pin}",
            server,
        ]
        try:
            result = self._runner.run(
                args,
                input=(password + "\n").encode("utf-8"),
                capture_output=True,
                timeout=AUTH_TIMEOUT_SECONDS,
                creationflags=_NO_WINDOW,
            )
        except FileNotFoundError:
            raise VpnStartError(f"OpenConnect não encontrado — {_INSTALL_HINT}") from None
        except subprocess.TimeoutExpired:
            raise VpnStartError("o servidor não respondeu à autenticação") from None

        stdout = result.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
        match = _COOKIE_RE.search(stdout)
        if result.returncode != 0 or match is None:
            stderr = result.stderr.decode("utf-8", errors="replace")
            raise VpnStartError(_describe_auth_failure(stderr))
        return match.group(1)

    def _launch_tunnel(self, server: str, cookie: str) -> int:
        session_id = str(uuid.uuid4())
        try:
            os.remove(self._stop_path)
        except OSError:
            pass
        with open(self._request_path, "w", encoding="ascii") as f:
            json.dump({"id": session_id, "server": server, "cookie": cookie}, f)
        try:
            result = self._runner.run(
                ["schtasks", "/Run", "/TN", paths.TASK_NAME],
                capture_output=True,
                creationflags=_NO_WINDOW,
            )
            if result.returncode != 0:
                raise VpnStartError(f"tarefa agendada indisponível — {_INSTALL_HINT}")
            return self._wait_helper(session_id)
        finally:
            # O cookie não deve ficar em disco depois de entregue (ou de falhar).
            try:
                os.remove(self._request_path)
            except OSError:
                pass

    def _wait_helper(self, session_id: str) -> int:
        deadline = self._clock() + START_TIMEOUT_SECONDS
        while self._clock() < deadline:
            status = self._read_status()
            if status.get("id") == session_id:
                if status.get("state") == "error":
                    code = status.get("error")
                    raise VpnStartError(_HELPER_ERRORS.get(code, _HELPER_ERRORS["helper_failed"]))
                pid = status.get("pid")
                if isinstance(pid, int) and pid > 0:
                    return pid
            self._sleep(_POLL_SECONDS)
        self._write_stop(session_id)
        raise VpnStartError("o componente elevado não respondeu")

    # -- arquivos -------------------------------------------------------------------

    def _read_status(self) -> dict:
        data = load_json(self._status_path, {})
        return data if isinstance(data, dict) else {}

    def _write_stop(self, session_id: str) -> None:
        with open(self._stop_path, "w", encoding="ascii") as f:
            f.write(session_id)

    def _stop_requested(self, session_id: str | None) -> bool:
        try:
            with open(self._stop_path, encoding="ascii") as f:
                return bool(session_id) and f.read().strip() == session_id
        except OSError:
            return False

    def _tail_log(self) -> str | None:
        try:
            with open(self._log_path, "rb") as f:
                f.seek(0, os.SEEK_END)
                f.seek(max(0, f.tell() - 2000))
                tail = f.read().decode("utf-8", errors="replace")
        except OSError:
            return None
        lines = [line.strip() for line in tail.splitlines() if line.strip()]
        return lines[-1][:120] if lines else None


def _describe_auth_failure(stderr: str) -> str:
    lowered = stderr.lower()
    # "certificate verify failed: signer not found" aparece mesmo com o pin correto
    # (certificado privado); só a linha de divergência indica certificado trocado.
    if any(
        "match" in line and ("servercert" in line or "certificate" in line)
        for line in lowered.splitlines()
    ):
        return "o certificado do servidor mudou — confira com o administrador antes de continuar"
    if "failed to connect" in lowered or "could not resolve" in lowered:
        return "não foi possível alcançar o servidor"
    return "autenticação recusada — confira usuário e senha (não há nova tentativa automática)"
