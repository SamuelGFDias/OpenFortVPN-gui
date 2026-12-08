"""Ícone na bandeja do Windows: um clique conecta ou desconecta a VPN."""

import ctypes
import logging
import os
import sys
import time

import pystray
from PIL import Image, ImageDraw

from cli import wiring
from services.windows import paths
from ui_windows.tray_session import TraySession, TrayView

APP_TITLE = "OpenFortVPN"
_MUTEX_NAME = "Local\\openfortivpn-gui-tray"
_ERROR_ALREADY_EXISTS = 183
_TOOLTIP_LIMIT = 127

_COLORS = {
    "disconnected": (107, 114, 128),
    "connecting": (217, 119, 6),
    "connected": (22, 163, 74),
    "error": (220, 38, 38),
}


def draw_icon(status: str) -> Image.Image:
    """Botão de power colorido conforme o estado (desenhado em 4x e reduzido)."""
    size = 256
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((8, 8, size - 8, size - 8), fill=_COLORS[status])
    draw.arc((64, 68, 192, 196), start=-55, end=235, fill="white", width=22)
    draw.line((128, 48, 128, 128), fill="white", width=22)
    return image.resize((64, 64), Image.LANCZOS)


def describe(view: TrayView) -> str:
    profile = view.profile or "sem perfil"
    if view.status == "connected":
        since = ""
        if view.connected_since:
            since = time.strftime(" desde %H:%M", time.localtime(view.connected_since))
        return f"VPN conectada{since} — {profile}"
    if view.status == "connecting":
        return f"VPN conectando… — {profile}"
    if view.status == "error":
        return f"VPN com erro: {(view.error or '')[:150]}"
    return f"VPN desconectada — {profile}"


class TrayApp:
    def __init__(self) -> None:
        self._session = TraySession(
            wiring.build_controller(), on_change=self._apply, notify=self._notify
        )
        view = self._session.view
        self._icon = pystray.Icon(
            "openfortivpn-gui",
            icon=draw_icon(view.status),
            title=self._tooltip(view),
            menu=self._build_menu(),
        )

    def run(self) -> None:
        def setup(icon: pystray.Icon) -> None:
            icon.visible = True
            self._session.start_thread()

        self._icon.run(setup=setup)

    def _build_menu(self) -> pystray.Menu:
        session = self._session
        return pystray.Menu(
            pystray.MenuItem(lambda _: describe(session.view), None, enabled=False),
            pystray.MenuItem(
                lambda _: "Desconectar" if session.view.status == "connected" else "Conectar",
                lambda: session.request_toggle(),
                default=True,
                enabled=lambda _: session.view.status != "connecting"
                and session.view.profile is not None,
            ),
            pystray.MenuItem(
                "Cancelar conexão",
                lambda: session.request_cancel(),
                visible=lambda _: session.view.status == "connecting",
            ),
            pystray.MenuItem(
                "Perfil",
                pystray.Menu(lambda: [self._profile_item(n) for n in session.view.profiles]),
                enabled=lambda _: session.view.status in ("disconnected", "error"),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Abrir log da conexão", lambda: self._open_log()),
            pystray.MenuItem(
                lambda _: "Sair (a VPN continua ativa)"
                if session.view.status == "connected"
                else "Sair",
                lambda: self._quit(),
            ),
        )

    def _profile_item(self, name: str) -> pystray.MenuItem:
        session = self._session
        return pystray.MenuItem(
            name,
            lambda: session.request_profile(name),
            checked=lambda _: session.view.profile == name,
            radio=True,
        )

    def _apply(self, view: TrayView) -> None:
        self._icon.icon = draw_icon(view.status)
        self._icon.title = self._tooltip(view)
        self._icon.update_menu()

    def _tooltip(self, view: TrayView) -> str:
        return describe(view)[:_TOOLTIP_LIMIT]

    def _notify(self, message: str) -> None:
        self._icon.notify(message[:200], APP_TITLE)

    def _open_log(self) -> None:
        log = paths.log_path()
        if os.path.isfile(log):
            os.startfile(log)  # noqa: S606 - arquivo fixo, escrito pelo componente elevado
        else:
            self._notify("Ainda não há log de conexão")

    def _quit(self) -> None:
        self._session.request_stop()
        self._icon.stop()


def main() -> int:
    # pythonw.exe não tem console: erros vão para um arquivo.
    logging.basicConfig(
        filename=os.path.join(paths.request_dir(), "tray.log"),
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    mutex = kernel32.CreateMutexW(None, False, _MUTEX_NAME)
    if ctypes.get_last_error() == _ERROR_ALREADY_EXISTS:
        return 0
    try:
        TrayApp().run()
    except Exception:
        logging.getLogger(__name__).exception("a bandeja encerrou com erro")
        raise
    finally:
        if mutex:
            kernel32.CloseHandle(ctypes.c_void_p(mutex))
    return 0


if __name__ == "__main__":
    sys.exit(main())
