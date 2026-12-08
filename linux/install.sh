#!/bin/sh
# Instalador de uma linha do openfortivpn-gui para Linux.
#
#   curl -fsSL https://github.com/@REPOSITORY@/releases/latest/download/install-linux.sh | sh
#
# Opções (depois de "sh -s --"):
#   --autostart       abre o ícone de bandeja (minimizado) ao entrar na sessão
#   --plasma-widget   instala ou atualiza o widget do KDE Plasma 6
#
# Este arquivo é um modelo: a pipeline de release (tools/build_release.py) preenche a versão e
# o hash. Ele não usa sudo e não altera nada fora da sua pasta pessoal.
set -eu

VERSION='@VERSION@'
BASE="https://github.com/@REPOSITORY@/releases/download/@VERSION@"
ARCHIVE='@APP_TARGZ@'
ARCHIVE_SHA256='@APP_TARGZ_SHA256@'

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
DEST="$DATA_HOME/openfortivpn-gui"
BIN_DIR="$HOME/.local/bin"

autostart=0
plasma=0
for arg in "$@"; do
    case "$arg" in
        --autostart) autostart=1 ;;
        --plasma-widget) plasma=1 ;;
        *) echo "opção desconhecida: $arg" >&2; exit 2 ;;
    esac
done

case "$VERSION" in
    @*) echo "Este é o modelo do repositório. Use o install-linux.sh publicado na release." >&2; exit 1 ;;
esac

fail() { echo "erro: $*" >&2; exit 1; }
command -v curl >/dev/null 2>&1 || fail "curl não encontrado"
command -v tar >/dev/null 2>&1 || fail "tar não encontrado"
command -v sha256sum >/dev/null 2>&1 || fail "sha256sum não encontrado"

echo "openfortivpn-gui $VERSION"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT INT TERM

echo "Baixando $ARCHIVE..."
curl -fsSL -o "$tmp/$ARCHIVE" "$BASE/$ARCHIVE"
echo "$ARCHIVE_SHA256  $tmp/$ARCHIVE" | sha256sum -c - >/dev/null 2>&1 \
    || fail "o arquivo baixado não confere com o hash da release; nada foi instalado"
tar -xzf "$tmp/$ARCHIVE" -C "$tmp"

mkdir -p "$DATA_HOME" "$BIN_DIR"
rm -rf "$DEST.new"
mv "$tmp/openfortivpn-gui" "$DEST.new"
rm -rf "$DEST"
mv "$DEST.new" "$DEST"
chmod +x "$DEST/openfortivpn-gui"
ln -sfn "$DEST/openfortivpn-gui" "$BIN_DIR/openfortivpn-gui"

desktop_entry() {
    cat <<EOF
[Desktop Entry]
Type=Application
Name=OpenFortVPN GUI
Comment=Ligar e desligar a VPN openfortivpn
Exec=$BIN_DIR/openfortivpn-gui$1
Icon=network-vpn
Categories=Network;
Terminal=false
EOF
}
mkdir -p "$DATA_HOME/applications"
desktop_entry "" > "$DATA_HOME/applications/openfortivpn-gui.desktop"
if [ "$autostart" = 1 ]; then
    mkdir -p "$CONFIG_HOME/autostart"
    desktop_entry " --minimized" > "$CONFIG_HOME/autostart/openfortivpn-gui.desktop"
fi

if [ "$plasma" = 1 ]; then
    command -v kpackagetool6 >/dev/null 2>&1 || fail "kpackagetool6 não encontrado (o widget exige KDE Plasma 6)"
    if kpackagetool6 --type Plasma/Applet --show local.openfortivpn.gui.widget >/dev/null 2>&1; then
        kpackagetool6 --type Plasma/Applet --upgrade "$DEST/plasma-widget/package"
    else
        kpackagetool6 --type Plasma/Applet --install "$DEST/plasma-widget/package"
    fi
fi

echo
echo "Instalado em $DEST (comando: $BIN_DIR/openfortivpn-gui)."

missing=""
command -v openfortivpn >/dev/null 2>&1 || missing="$missing openfortivpn"
python3 - <<'EOF' 2>/dev/null || missing="$missing python3-gi/GTK3/AppIndicator"
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("AppIndicator3", "0.1")
from gi.repository import AppIndicator3, Gtk
EOF
if [ -n "$missing" ]; then
    echo
    echo "Ainda faltam dependências do sistema:$missing"
    echo "  Debian/Ubuntu: sudo apt install openfortivpn python3-gi gir1.2-gtk-3.0 gir1.2-appindicator3-0.1"
    echo "  Fedora:        sudo dnf install openfortivpn python3-gobject gtk3 libappindicator-gtk3"
    echo "  Arch:          sudo pacman -S openfortivpn python-gobject gtk3 libappindicator-gtk3"
fi
case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) echo; echo "Adicione $BIN_DIR ao PATH para usar o comando openfortivpn-gui (e o widget do KDE)." ;;
esac
echo
echo "Falta configurar o sudo sem senha e criar um perfil: veja a seção Linux do README."
