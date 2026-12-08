"""Estado da bandeja e execução das ações, sem dependência de `pystray`.

O `VpnController` não é thread-safe e `start_connection()` bloqueia durante a
autenticação; por isso todas as chamadas a ele passam por uma única thread de trabalho.
A interface só enfileira ações (`request_*`) e lê `view`.
"""

import logging
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from controller.vpn_controller import VpnController
from core.models.connection_state import ConnectionState
from core.models.controller_event import ControllerEvent

CONNECT_TIMEOUT_SECONDS = 45.0
TICK_SECONDS = 1.0

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class TrayView:
    status: str  # "disconnected" | "connecting" | "connected" | "error"
    profile: str | None
    profiles: tuple[str, ...]
    connected_since: float | None = None
    error: str | None = None


class TraySession:
    def __init__(
        self,
        controller: VpnController,
        on_change: Callable[[TrayView], None],
        notify: Callable[[str], None],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._controller = controller
        self._on_change = on_change
        self._notify = notify
        self._clock = clock
        self._actions: queue.Queue[Callable[[], None] | None] = queue.Queue()
        self._error: str | None = None
        self._connect_deadline: float | None = None
        # Um clique aguardando execução: um segundo clique não pode virar uma segunda
        # tentativa de senha.
        self._connect_pending = False
        self._view = self._build_view()

    @property
    def view(self) -> TrayView:
        return self._view

    # -- chamadas pela interface (qualquer thread) ----------------------------------

    def request_toggle(self) -> None:
        # Mesmo comportamento do widget do KDE: cliques durante a conexão são ignorados.
        if self._connect_pending:
            return
        status = self._view.status
        if status == "connected":
            self._actions.put(self.disconnect)
        elif status in ("disconnected", "error"):
            # Muda o ícone já no clique, antes da thread de trabalho começar.
            self._connect_pending = True
            self._publish_connecting()
            self._actions.put(self.connect)

    def request_cancel(self) -> None:
        self._actions.put(self.disconnect)

    def request_profile(self, name: str) -> None:
        self._actions.put(lambda: self._select(name))

    def request_stop(self) -> None:
        self._actions.put(None)

    # -- thread de trabalho ---------------------------------------------------------

    def run(self) -> None:
        self._safely(self.initialize)
        next_tick = self._clock()
        while True:
            try:
                action = self._actions.get(timeout=max(0.0, next_tick - self._clock()))
            except queue.Empty:
                self._safely(self.tick)
                next_tick = self._clock() + TICK_SECONDS
                continue
            if action is None:
                return
            self._safely(action)

    def start_thread(self) -> threading.Thread:
        thread = threading.Thread(target=self.run, name="vpn-worker", daemon=True)
        thread.start()
        return thread

    def initialize(self) -> None:
        self._controller.initialize()
        self._publish()

    def connect(self) -> None:
        if self._controller.state != ConnectionState.DISCONNECTED:
            self._connect_pending = False
            self._publish()
            return
        self._error = None
        self._connect_pending = True
        self._publish_connecting()
        try:
            self._handle(self._controller.start_connection())
        finally:
            self._connect_pending = False
        if self._controller.state == ConnectionState.CONNECTING:
            self._connect_deadline = self._clock() + CONNECT_TIMEOUT_SECONDS
        self._publish()

    def disconnect(self) -> None:
        self._error = None
        self._connect_deadline = None
        if self._controller.state != ConnectionState.DISCONNECTED:
            self._handle(self._controller.stop_connection())
        self._publish()

    def tick(self) -> None:
        self._handle(self._controller.tick())
        if self._controller.state != ConnectionState.CONNECTING:
            self._connect_deadline = None
        elif self._connect_deadline is not None and self._clock() >= self._connect_deadline:
            self._connect_deadline = None
            self._controller.stop_connection()
            self._fail("tempo esgotado aguardando a conexão subir")
        self._publish()

    # -- internos -------------------------------------------------------------------

    def _select(self, name: str) -> None:
        if self._controller.state == ConnectionState.DISCONNECTED:
            self._controller.select_profile(name)
        self._publish()

    def _safely(self, action: Callable[[], None]) -> None:
        try:
            action()
        except Exception as exc:  # a thread de trabalho não pode morrer em silêncio
            logger.exception("falha ao executar ação da bandeja")
            message = f"erro inesperado: {exc}"
            if message != self._error:
                self._fail(message)
            self._publish()

    def _handle(self, events: list[ControllerEvent]) -> None:
        for event in events:
            if event.kind == "connected":
                self._error = None
                self._notify("VPN conectada")
            elif event.kind == "disconnected":
                self._notify("VPN desconectada")
            elif event.kind == "connect_failed":
                self._fail(event.reason or "motivo desconhecido")

    def _fail(self, reason: str) -> None:
        self._error = reason
        self._notify(f"Falha na VPN: {reason}")

    def _publish_connecting(self) -> None:
        view = self._view
        self._set_view(TrayView("connecting", view.profile, view.profiles))

    def _publish(self) -> None:
        self._set_view(self._build_view())

    def _set_view(self, view: TrayView) -> None:
        if view != self._view:
            self._view = view
            self._on_change(view)

    def _build_view(self) -> TrayView:
        controller = self._controller
        state = controller.state
        since = None
        if self._connect_pending:
            status = "connecting"
        elif state == ConnectionState.CONNECTED:
            status = "connected"
            since = controller.session.started_at if controller.session else None
        elif state == ConnectionState.CONNECTING:
            status = "connecting"
        else:
            status = "error" if self._error else "disconnected"
        return TrayView(
            status=status,
            profile=controller.selected_profile,
            profiles=tuple(controller.profiles),
            connected_since=since,
            error=self._error if status == "error" else None,
        )
