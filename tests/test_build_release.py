import importlib.util
from pathlib import Path

import pytest

_PATH = Path(__file__).resolve().parent.parent / "tools" / "build_release.py"
_SPEC = importlib.util.spec_from_file_location("build_release", _PATH)
build_release = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(build_release)

ROOT = _PATH.parent.parent
VALUES = {
    "VERSION": "v9.9.9",
    "REPOSITORY": "dono/repo",
    "APP_ZIP": "app.zip",
    "APP_ZIP_SHA256": "a" * 64,
    "APP_TARGZ": "app.tar.gz",
    "APP_TARGZ_SHA256": "b" * 64,
    "OPENCONNECT_ZIP": "oc.zip",
    "OPENCONNECT_SHA256": "c" * 64,
}


@pytest.mark.parametrize("template", ["windows/bootstrap.ps1", "linux/install.sh"])
def test_instaladores_ficam_totalmente_preenchidos(tmp_path, template):
    out = tmp_path / Path(template).name
    build_release.render(ROOT / template, out, VALUES)

    data = out.read_bytes()
    assert not data.startswith(b"\xef\xbb\xbf")
    text = data.decode("ascii" if out.suffix == ".ps1" else "utf-8")  # irm | iex exige ASCII
    assert "@" + "VERSION@" not in text
    assert "v9.9.9" in text and "dono/repo" in text


def test_marcador_sem_valor_interrompe(tmp_path):
    template = tmp_path / "t.sh"
    template.write_text("echo @VERSION@ @OUTRO@\n")
    with pytest.raises(build_release.BuildError, match="OUTRO"):
        build_release.render(template, tmp_path / "out.sh", VALUES)


def test_versao_atual_tem_secao_no_changelog():
    namespace: dict = {}
    exec((ROOT / "core" / "version.py").read_text(encoding="utf-8"), namespace)
    tag = "v" + namespace["__version__"]

    build_release.check_version(tag)
    assert build_release.release_notes(tag)


def test_tag_diferente_da_versao_e_recusada():
    with pytest.raises(build_release.BuildError, match="core/version.py"):
        build_release.check_version("v0.0.1")


def test_manifesto_do_openconnect_tem_os_binarios_principais():
    manifest = build_release.read_manifest()
    assert {"openconnect.exe", "wintun.dll", "vpnc-script-win.js"} <= set(manifest)
