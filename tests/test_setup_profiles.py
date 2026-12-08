import importlib.util
import os

import pytest

from tests.test_server_certificate import DER

_PATH = os.path.join(os.path.dirname(__file__), "..", "windows", "setup_profiles.py")
_SPEC = importlib.util.spec_from_file_location("setup_profiles", _PATH)
setup_profiles = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(setup_profiles)

FINGERPRINT = "69b11a71fb7f7c4b3d4aa1787fbe1cc910c4ad2c25e0f59e4c3b5e6e93728740"


class Store:
    def __init__(self, saved=None):
        self.saved = dict(saved or {})

    def read(self, target):
        return self.saved.get(target)

    def write(self, target, username, secret):
        self.saved[target] = secret


def configure(path, store, answer="SIM", secret="digitada"):
    return setup_profiles.configure_profile(
        str(path),
        store,
        fetch=lambda host, port: DER,
        ask=lambda prompt: answer,
        ask_secret=lambda prompt: secret,
    )


def test_move_senha_do_arquivo_para_o_cofre_e_preserva_campos(tmp_path):
    profile = tmp_path / "t.conf"
    profile.write_text(
        f"host = vpn\nport = 10443\nusername = u\npassword = antiga\n"
        f"trusted-cert = {FINGERPRINT}\nset-dns = 0\n"
    )
    store = Store()

    server, pin = configure(profile, store, answer="nao")

    assert server == "vpn:10443"
    assert pin.startswith("pin-sha256:")
    assert store.saved == {"openfortivpn-gui:u@vpn:10443": "antiga"}
    content = profile.read_text()
    assert "antiga" not in content and "password" not in content
    assert "set-dns = 0" in content and FINGERPRINT in content


def test_certificado_novo_exige_confirmacao(tmp_path):
    profile = tmp_path / "t.conf"
    profile.write_text("host = vpn\nusername = u\n")
    store = Store()

    with pytest.raises(setup_profiles.SetupError, match="não confirmado"):
        configure(profile, store, answer="s")
    assert store.saved == {}

    server, _ = configure(profile, store)
    assert server == "vpn:443"
    assert f"trusted-cert = {FINGERPRINT}" in profile.read_text()


def test_trusted_cert_divergente_nao_pede_senha(tmp_path):
    profile = tmp_path / "t.conf"
    profile.write_text("host = vpn\nusername = u\ntrusted-cert = " + "0" * 64 + "\n")
    store = Store()

    with pytest.raises(setup_profiles.SetupError, match="NÃO confere"):
        configure(profile, store)
    assert store.saved == {}
