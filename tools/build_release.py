#!/usr/bin/env python3
"""Monta os arquivos de uma release em `dist/`.

Uso:  python3 tools/build_release.py v1.2.3 [--ref v1.2.3] [--repository dono/repo]

Gera:
- openfortivpn-gui-<tag>.zip / .tar.gz  — código do app (`git archive` da ref)
- openconnect-<versão>-win64.zip        — binários oficiais do OpenConnect para Windows,
                                          conferidos um a um contra o manifesto do repositório,
                                          com as licenças e o aviso de terceiros
- install-windows.ps1 / install-linux.sh — instaladores de uma linha, com a tag e os hashes
                                          dos arquivos acima já preenchidos
- SHA256SUMS

Precisa de `git` e `7z` (p7zip) no PATH. Só usa a biblioteca padrão do Python.
"""

import argparse
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "windows" / "openconnect-v9.21.sha256"
OPENCONNECT_VERSION = "9.21"
BUNDLE_NAME = f"openconnect-{OPENCONNECT_VERSION}-win64.zip"

# Fontes fixadas por hash: se mudarem, a montagem para em vez de publicar outra coisa.
OPENCONNECT_ARTIFACT = (
    "https://gitlab.com/openconnect/openconnect/-/jobs/14877945030/artifacts/download",
    "4e314f8c37c42995f87d530ce59497c6bcfd94e8dbc0a267d971cc6112294736",
)
OPENCONNECT_INSTALLER = f"openconnect-installer-MinGW64-GnuTLS-v{OPENCONNECT_VERSION}.exe"
OPENCONNECT_LICENSE = (
    f"https://gitlab.com/openconnect/openconnect/-/raw/v{OPENCONNECT_VERSION}/COPYING.LGPL",
    "dc626520dcd53a22f727af3ee42c770e56c97a64fe3adb063799d8ab032fe551",
)
WINTUN_ZIP = (
    "https://www.wintun.net/builds/wintun-0.14.1.zip",
    "07c256185d6ee3652e09fa55c0b673e2624b565e02c4b9091c79ca7d2f24ef51",
)

NOTICE = f"""OpenConnect {OPENCONNECT_VERSION} para Windows (MinGW64/GnuTLS)
=============================================

Estes arquivos são o build oficial do projeto OpenConnect, sem modificação, extraídos do
instalador publicado pelo pipeline do projeto para a tag v{OPENCONNECT_VERSION}:
  {OPENCONNECT_ARTIFACT[0]}

O openfortivpn-gui apenas os redistribui junto com o seu instalador.

- OpenConnect e bibliotecas (GnuTLS, nettle, gmp, libxml2, zlib, lz4, libstoken etc.):
  licenças livres; o OpenConnect é LGPL 2.1 (licenses/OpenConnect-COPYING.LGPL).
  Código-fonte: https://gitlab.com/openconnect/openconnect/-/tree/v{OPENCONNECT_VERSION}
- wintun.dll: Copyright WireGuard LLC, redistribuído sem modificação sob a
  "Prebuilt Binaries License" (licenses/wintun-LICENSE.txt), junto com o OpenConnect,
  que o usa somente pela API pública. https://www.wintun.net/
"""


class BuildError(Exception):
    pass


def log(message: str) -> None:
    print(message, flush=True)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, expected_sha256: str | None = None) -> bytes:
    log(f"  baixando {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "openfortivpn-gui-release"})
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read()
    if expected_sha256 and sha256(data) != expected_sha256:
        raise BuildError(f"hash inesperado para {url}: {sha256(data)}")
    return data


def read_manifest() -> dict[str, str]:
    entries = {}
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})\s+(\S+)", line.strip())
        if match:
            entries[match.group(2)] = match.group(1)
    if not entries:
        raise BuildError(f"manifesto vazio: {MANIFEST}")
    return entries


def verify_openconnect_files(directory: Path) -> None:
    for name, expected in read_manifest().items():
        path = directory / name
        if not path.is_file():
            raise BuildError(f"arquivo do OpenConnect ausente: {name}")
        if sha256_file(path) != expected:
            raise BuildError(f"arquivo do OpenConnect diferente do manifesto: {name}")


def extract_official_openconnect(work: Path, sevenzip: str) -> Path:
    """Baixa o artefato oficial e extrai o instalador NSIS sem executá-lo."""
    artifact = zipfile.ZipFile(io.BytesIO(download(*OPENCONNECT_ARTIFACT)))
    installer = work / OPENCONNECT_INSTALLER
    installer.write_bytes(artifact.read(OPENCONNECT_INSTALLER))
    target = work / "openconnect"
    subprocess.run(
        [sevenzip, "x", "-y", f"-o{target}", str(installer)],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    (target / "licenses").mkdir()
    (target / "licenses" / "OpenConnect-COPYING.LGPL").write_bytes(download(*OPENCONNECT_LICENSE))
    wintun = zipfile.ZipFile(io.BytesIO(download(*WINTUN_ZIP)))
    (target / "licenses" / "wintun-LICENSE.txt").write_bytes(wintun.read("wintun/LICENSE.txt"))
    return target


def reuse_previous_bundle(work: Path, repository: str) -> Path:
    """Plano B, se o artefato do GitLab expirar: o pacote da release anterior deste projeto."""
    url = f"https://github.com/{repository}/releases/latest/download/{BUNDLE_NAME}"
    target = work / "openconnect"
    with zipfile.ZipFile(io.BytesIO(download(url))) as bundle:
        bundle.extractall(target)
    return target


def build_openconnect_bundle(dist: Path, work: Path, repository: str | None, sevenzip: str) -> Path:
    log("OpenConnect:")
    try:
        source = extract_official_openconnect(work, sevenzip)
    except (urllib.error.URLError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        if not repository:
            raise BuildError(f"fonte oficial indisponível ({exc}) e sem --repository") from exc
        log(f"  fonte oficial indisponível ({exc}); usando o pacote da release anterior")
        shutil.rmtree(work / "openconnect", ignore_errors=True)
        source = reuse_previous_bundle(work, repository)
    verify_openconnect_files(source)

    names = list(read_manifest()) + [
        "licenses/OpenConnect-COPYING.LGPL",
        "licenses/wintun-LICENSE.txt",
    ]
    bundle = dist / BUNDLE_NAME
    with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as out:
        for name in names:
            path = source / name
            if not path.is_file():
                raise BuildError(f"arquivo ausente no pacote: {name}")
            out.write(path, name)
        out.writestr("NOTICE.txt", NOTICE)
    log(f"  {bundle.name}: {len(names) + 1} arquivos conferidos")
    return bundle


def build_app_archives(dist: Path, tag: str, ref: str) -> tuple[Path, Path]:
    log("Código do app:")
    archives = []
    for fmt in ("zip", "tar.gz"):
        out = dist / f"openfortivpn-gui-{tag}.{fmt}"
        subprocess.run(
            ["git", "-C", str(ROOT), "archive", f"--format={fmt}", "--prefix=openfortivpn-gui/",
             "-o", str(out), ref],
            check=True,
        )
        log(f"  {out.name}")
        archives.append(out)
    return archives[0], archives[1]


def render(template: Path, out: Path, values: dict[str, str]) -> None:
    text = template.read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace(f"@{key}@", value)
    leftover = re.findall(r"@[A-Z0-9_]+@", text)
    if leftover:
        raise BuildError(f"{template.name}: marcadores não preenchidos: {sorted(set(leftover))}")
    if out.suffix == ".ps1":
        # Baixado com `irm`, o texto chega sem informação de codificação: um BOM vira lixo
        # antes do `param` e acentos se corrompem. Só ASCII funciona em todos os casos.
        try:
            data = text.encode("ascii")
        except UnicodeEncodeError as exc:
            raise BuildError(f"{template.name} precisa ser ASCII puro: {exc}") from None
    else:
        data = text.encode("utf-8")
    out.write_bytes(data)


def check_version(tag: str) -> None:
    version = tag.removeprefix("v")
    namespace: dict = {}
    exec((ROOT / "core" / "version.py").read_text(encoding="utf-8"), namespace)
    if namespace["__version__"] != version:
        raise BuildError(f"core/version.py diz {namespace['__version__']}, mas a tag é {tag}")
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    if not re.search(rf"^## \[{re.escape(version)}\]", changelog, re.MULTILINE):
        raise BuildError(f"CHANGELOG.md não tem a seção [{version}]")


def release_notes(tag: str) -> str:
    version = tag.removeprefix("v")
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)", changelog,
                      re.MULTILINE | re.DOTALL)
    return match.group(1).strip() if match else ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("tag", help="tag da release, ex.: v1.2.3")
    parser.add_argument("--ref", help="ref do git a empacotar (padrão: a própria tag)")
    parser.add_argument("--repository", default=os.environ.get("GITHUB_REPOSITORY"),
                        help="dono/repo no GitHub (padrão: $GITHUB_REPOSITORY)")
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    parser.add_argument("--sevenzip", default=shutil.which("7z") or shutil.which("7za") or "7z")
    args = parser.parse_args(argv)

    if not re.fullmatch(r"v\d+\.\d+\.\d+", args.tag):
        raise BuildError("a tag precisa ter o formato vX.Y.Z")
    if not args.repository:
        raise BuildError("informe --repository (dono/repo)")
    check_version(args.tag)

    shutil.rmtree(args.dist, ignore_errors=True)
    args.dist.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        app_zip, app_targz = build_app_archives(args.dist, args.tag, args.ref or args.tag)
        bundle = build_openconnect_bundle(args.dist, Path(tmp), args.repository, args.sevenzip)

    values = {
        "VERSION": args.tag,
        "REPOSITORY": args.repository,
        "APP_ZIP": app_zip.name,
        "APP_ZIP_SHA256": sha256_file(app_zip),
        "APP_TARGZ": app_targz.name,
        "APP_TARGZ_SHA256": sha256_file(app_targz),
        "OPENCONNECT_ZIP": bundle.name,
        "OPENCONNECT_SHA256": sha256_file(bundle),
    }
    log("Instaladores:")
    render(ROOT / "windows" / "bootstrap.ps1", args.dist / "install-windows.ps1", values)
    render(ROOT / "linux" / "install.sh", args.dist / "install-linux.sh", values)
    log("  install-windows.ps1, install-linux.sh")

    files = sorted(p for p in args.dist.iterdir() if p.is_file())
    sums = "".join(f"{sha256_file(p)}  {p.name}\n" for p in files)
    (args.dist / "SHA256SUMS").write_text(sums, encoding="utf-8", newline="\n")
    (args.dist.parent / "release-notes.md").write_text(release_notes(args.tag) + "\n", encoding="utf-8")
    log(f"Pronto: {len(files) + 1} arquivos em {args.dist}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BuildError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        sys.exit(1)
