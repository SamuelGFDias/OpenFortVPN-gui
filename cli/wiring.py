"""Wiring do `VpnController` com as implementações concretas de `services/`.

Compartilhado entre a GUI (`ui/application.py`, `ui_windows/tray.py`) e a CLI
(`cli/dispatch.py`), para não haver duas fontes de verdade sobre "como montar o controller" —
ver `specs/001-add-cli-interface/research.md` §2. Não importa `gi`/`Gtk` em nenhum momento,
para que o modo CLI funcione sem display gráfico.
"""

import sys

from controller.vpn_controller import VpnController
from services.filesystem_profile_source import FilesystemProfileSource
from services.json_state_store import JsonAppStateStore, JsonHistoryStore


def build_controller() -> VpnController:
    if sys.platform == "win32":
        return _build_windows_controller()

    from services.openfortivpn_backend import OpenfortivpnBackend
    from services.sysfs_tunnel_detector import SysfsTunnelDetector

    return VpnController(
        backend=OpenfortivpnBackend(),
        detector=SysfsTunnelDetector(),
        profile_source=FilesystemProfileSource(),
        app_state_store=JsonAppStateStore(),
        history_store=JsonHistoryStore(),
    )


def _build_windows_controller() -> VpnController:
    from services.runtime_paths import resolve_user_profile_dir
    from services.windows.adapter_tunnel_detector import AdapterTunnelDetector
    from services.windows.openconnect_backend import OpenconnectBackend

    # No Windows só há perfis do usuário: "/etc/openfortivpn" viraria uma pasta na raiz do
    # disco, que qualquer usuário da máquina poderia criar.
    user_dir = resolve_user_profile_dir()
    return VpnController(
        backend=OpenconnectBackend(),
        detector=AdapterTunnelDetector(),
        profile_source=FilesystemProfileSource(admin_dir=user_dir, user_dir=user_dir),
        app_state_store=JsonAppStateStore(),
        history_store=JsonHistoryStore(),
    )
