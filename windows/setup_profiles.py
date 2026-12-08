"""Cadastro interativo usado por `install.ps1`: perfil, certificado e senha.

Para cada perfil em `~/.config/openfortivpn-gui/profiles/`:
- confere (ou pede para confirmar) o certificado do servidor, gravado como `trusted-cert`;
- guarda a senha no Gerenciador de Credenciais e a remove do arquivo, se estiver lá;
e escreve em `--output` o mapa `host:porta -> pin` que o instalador registra.

`--remover-senhas` apaga as senhas guardadas (usado por `uninstall.ps1`).
"""

import argparse
import getpass
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.profile_config import (  # noqa: E402
    build_profile_config,
    parse_profile_config,
    sanitize_profile_filename,
    validate_new_profile,
)
from services.runtime_paths import resolve_user_profile_dir  # noqa: E402
from services.server_certificate import (  # noqa: E402
    certificate_sha256,
    fetch_certificate,
    normalize_trusted_cert,
    public_key_pin,
)
from services.windows.credential_store import (  # noqa: E402
    WindowsCredentialStore,
    credential_target,
)
from services.windows.openconnect_backend import server_key  # noqa: E402


class SetupError(Exception):
    pass


def list_profiles(profile_dir: str) -> list[str]:
    try:
        entries = os.listdir(profile_dir)
    except OSError:
        return []
    return sorted(e for e in entries if e == "config" or e.endswith(".conf"))


def create_profile(profile_dir: str, ask=input) -> str:
    print("\nNenhum perfil encontrado. Vamos criar um.")
    while True:
        name = ask("Nome do perfil [vpn]: ").strip() or "vpn"
        host = ask("Servidor (sem https://): ").strip()
        port = ask("Porta [443]: ").strip() or "443"
        error = validate_new_profile(name, host, port)
        if error is None:
            break
        print(error)
    username = ask("Usuário: ").strip()
    filename = sanitize_profile_filename(name)
    os.makedirs(profile_dir, exist_ok=True)
    _save(os.path.join(profile_dir, filename), build_profile_config(host, port, username, ""))
    return filename


def configure_profile(
    path: str, store, fetch=fetch_certificate, ask=input, ask_secret=getpass.getpass
) -> tuple[str, str]:
    """Confere certificado e senha de um perfil. Devolve (`host:porta`, pin)."""
    with open(path, encoding="utf-8-sig") as f:
        fields = parse_profile_config(f.read())
    host = fields.get("host", "")
    port = fields.get("port", "") or "443"
    username = fields.get("username", "")
    if not host or not username:
        raise SetupError("o perfil precisa ter host e username")

    print(f"\nPerfil {os.path.basename(path)}: {username} em {host}:{port}")
    try:
        der = fetch(host, int(port))
    except (OSError, ValueError) as exc:
        raise SetupError(f"não foi possível obter o certificado do servidor: {exc}") from None
    fingerprint = certificate_sha256(der)
    pin = public_key_pin(der)

    trusted = fields.get("trusted-cert")
    if trusted:
        if normalize_trusted_cert(trusted) != fingerprint:
            raise SetupError(
                "o certificado do servidor NÃO confere com o trusted-cert do perfil.\n"
                f"  perfil:   {trusted}\n  servidor: {fingerprint}\n"
                "Confirme com o administrador da VPN antes de alterar o perfil."
            )
        print("Certificado confere com o trusted-cert do perfil.")
    else:
        print(
            "O perfil ainda não tem um certificado confiável. O servidor apresentou:\n"
            f"  SHA-256 do certificado: {fingerprint}\n"
            f"  pin do OpenConnect:     {pin}\n"
            "Compare o SHA-256 com a linha 'trusted-cert' do seu perfil no Linux, ou\n"
            "confirme com o administrador da VPN."
        )
        if ask("Digite SIM para confiar neste certificado: ").strip().upper() != "SIM":
            raise SetupError("certificado não confirmado")
        fields["trusted-cert"] = fingerprint

    target = credential_target(host, port, username)
    password = fields.get("password", "")
    if password:
        print("Movendo a senha do arquivo para o Gerenciador de Credenciais.")
    elif store.read(target):
        password = ask_secret("Senha (Enter mantém a já cadastrada): ")
    else:
        password = ask_secret("Senha da VPN: ")
        if not password:
            raise SetupError("senha vazia")
    if password:
        store.write(target, username, password)

    # build_profile_config sem senha: ela passa a existir só no Gerenciador de Credenciais.
    _save(path, build_profile_config(host, port, username, "", extra=fields))
    return server_key(host, port), pin


def remove_passwords(profile_dir: str, store) -> None:
    for name in list_profiles(profile_dir):
        with open(os.path.join(profile_dir, name), encoding="utf-8-sig") as f:
            fields = parse_profile_config(f.read())
        if fields.get("host") and fields.get("username"):
            store.delete(
                credential_target(
                    fields["host"], fields.get("port", "") or "443", fields["username"]
                )
            )


def _save(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cadastro de perfis da VPN no Windows")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--output", help="arquivo JSON com os servidores confirmados")
    group.add_argument("--remover-senhas", action="store_true")
    args = parser.parse_args(argv)

    profile_dir = resolve_user_profile_dir()
    store = WindowsCredentialStore()
    if args.remover_senhas:
        remove_passwords(profile_dir, store)
        return 0

    print(f"Pasta de perfis: {os.path.normpath(profile_dir)}")
    names = list_profiles(profile_dir) or [create_profile(profile_dir)]
    servers: dict[str, str] = {}
    for name in names:
        try:
            server, pin = configure_profile(os.path.join(profile_dir, name), store)
        except SetupError as exc:
            print(f"Perfil {name} ignorado: {exc}", file=sys.stderr)
            continue
        servers[server] = pin

    if not servers:
        print("Nenhum perfil ficou pronto; nada será instalado.", file=sys.stderr)
        return 1
    with open(args.output, "w", encoding="ascii") as f:
        json.dump(servers, f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
