"""Caminhos usados no Windows. Precisam bater com `windows/install.ps1` e `vpn-helper.ps1`."""

import os

APP_DIR_NAME = "OpenFortVPN-gui"
TASK_NAME = "OpenFortVPN-gui"
ADAPTER_NAME = "OpenFortVPN"


def install_dir() -> str:
    """Pasta só gravável por administrador: binários elevados e lista de servidores."""
    return os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), APP_DIR_NAME)


def machine_data_dir() -> str:
    """Estado e logs escritos pelo componente elevado; usuários apenas leem."""
    return os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), APP_DIR_NAME)


def openconnect_path() -> str:
    return os.path.join(install_dir(), "openconnect", "openconnect.exe")


def servers_path() -> str:
    return os.path.join(install_dir(), "servers.json")


def status_path() -> str:
    return os.path.join(machine_data_dir(), "status.json")


def log_path() -> str:
    return os.path.join(machine_data_dir(), "openconnect.log")


def request_dir() -> str:
    """Pasta do usuário por onde o app entrega pedidos ao componente elevado.

    Fixada em `%USERPROFILE%` (sem `XDG_RUNTIME_DIR`) porque o script elevado resolve o
    mesmo caminho por conta própria.
    """
    path = os.path.join(os.path.expanduser("~"), ".cache", "openfortivpn-gui")
    os.makedirs(path, exist_ok=True)
    return path
