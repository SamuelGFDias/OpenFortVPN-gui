# openfortivpn-gui

[![CI](https://github.com/SamuelGFDias/OpenFortVPN-gui/actions/workflows/ci.yml/badge.svg)](https://github.com/SamuelGFDias/OpenFortVPN-gui/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/SamuelGFDias/OpenFortVPN-gui)](https://github.com/SamuelGFDias/OpenFortVPN-gui/releases/latest)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)

Um botão para ligar e desligar a VPN SSL da Fortinet (FortiGate) sem abrir o FortiClient.
Funciona no **Linux** (janela + ícone de bandeja, ou widget do KDE Plasma) e no **Windows**
(ícone na área de notificação), além de uma linha de comando para scripts.

| Plataforma | Interface | Cliente VPN usado |
|---|---|---|
| Linux (GNOME, KDE, XFCE…) | janela GTK3 + ícone de bandeja | [openfortivpn](https://github.com/adrienverge/openfortivpn) |
| KDE Plasma 6 | widget no painel ou na área de trabalho | openfortivpn |
| Windows 10/11 | ícone perto do relógio | [OpenConnect](https://www.infradead.org/openconnect/) 9.21 (`--protocol=fortinet`) |

**Recursos:** um clique conecta e outro desconecta · ícone muda de cor conforme o estado ·
aviso quando a conexão cai · vários perfis · histórico e tempo de conexão (Linux) · CLI com
saída JSON · senha nunca reenviada automaticamente quando recusada (evita bloqueio da conta).

> Projeto independente, sem relação com a Fortinet. Suporta login com usuário e senha; SSO/SAML
> e token (OTP) ainda não são suportados.

## Sumário

- [Instalação no Windows](#instalação-no-windows)
- [Instalação no Linux](#instalação-no-linux)
- [Widget do KDE Plasma](#widget-do-kde-plasma)
- [Perfis de conexão](#perfis-de-conexão)
- [Uso](#uso)
- [Arquivos e logs](#arquivos-e-logs)
- [Desinstalar](#desinstalar)
- [Segurança](#segurança)
- [Desenvolvimento](#desenvolvimento)
- [Licença](#licença)

## Instalação no Windows

Num PowerShell **comum** (não como administrador):

```powershell
irm https://github.com/SamuelGFDias/OpenFortVPN-gui/releases/latest/download/install-windows.ps1 | iex
```

Para o ícone abrir junto com o Windows:

```powershell
& ([scriptblock]::Create((irm https://github.com/SamuelGFDias/OpenFortVPN-gui/releases/latest/download/install-windows.ps1))) -IniciarComWindows
```

O instalador:

1. instala o Python 3.13 para o seu usuário (via `winget`), se ainda não houver Python;
2. baixa o app e o OpenConnect da release e confere os hashes;
3. copia o app para `%LOCALAPPDATA%\Programs\OpenFortVPN-gui`;
4. pergunta servidor, porta e usuário (ou usa os perfis que já existirem), mostra o
   certificado do servidor para você confirmar e guarda a senha no **Gerenciador de
   Credenciais** do Windows;
5. pede **uma** confirmação de administrador para instalar o componente que cria o túnel;
6. cria o atalho no menu Iniciar e abre o ícone.

> **Confirme o certificado.** O instalador mostra o SHA-256 do certificado do servidor e pede
> `SIM`. Compare com a linha `trusted-cert` de um perfil do openfortivpn que já funcione, ou
> confirme com quem administra a VPN.

Para atualizar, rode o mesmo comando. Para rever o script antes de executar:

```powershell
irm https://github.com/SamuelGFDias/OpenFortVPN-gui/releases/latest/download/install-windows.ps1 -OutFile install-windows.ps1
notepad install-windows.ps1
powershell -ExecutionPolicy Bypass -File install-windows.ps1
```

<details>
<summary>Instalação manual (a partir do código)</summary>

1. Instale o Python 3.10+ e clone o repositório.
2. Baixe o `openconnect-9.21-win64.zip` da [última release](https://github.com/SamuelGFDias/OpenFortVPN-gui/releases/latest)
   e extraia na pasta `openconnect` dentro do projeto.
3. Rode `powershell -ExecutionPolicy Bypass -File windows\install.ps1` (opcional:
   `-IniciarComWindows`, `-OpenConnectDir <pasta>`).

O app roda a partir da pasta do projeto, então não a mova depois de instalar.
</details>

## Instalação no Linux

1. **Dependências do sistema:**

   ```bash
   # Debian/Ubuntu
   sudo apt install openfortivpn python3-gi gir1.2-gtk-3.0 gir1.2-appindicator3-0.1
   # Fedora
   sudo dnf install openfortivpn python3-gobject gtk3 libappindicator-gtk3
   # Arch
   sudo pacman -S openfortivpn python-gobject gtk3 libappindicator-gtk3
   ```

2. **O app** (instala em `~/.local/share/openfortivpn-gui`, sem sudo):

   ```bash
   curl -fsSL https://github.com/SamuelGFDias/OpenFortVPN-gui/releases/latest/download/install-linux.sh | sh
   ```

   Opções: `| sh -s -- --autostart` abre o ícone ao entrar na sessão; `--plasma-widget` instala
   o widget do KDE. Para atualizar, rode de novo.

3. **Permissão para o `openfortivpn` sem senha.** O app nunca pede senha de administrador: ele
   usa `sudo -n`. Crie a regra com `sudo visudo -f /etc/sudoers.d/openfortivpn-gui`:

   ```
   seu_usuario ALL=(root) NOPASSWD: /usr/bin/openfortivpn, /usr/bin/kill, /usr/bin/pkill -x openfortivpn
   ```

   Confira os caminhos com `command -v openfortivpn kill pkill`. Leia o aviso em
   [Segurança](#segurança) antes.

4. **Um perfil** (veja [Perfis de conexão](#perfis-de-conexão)) e abra **OpenFortVPN GUI** pelo
   menu de aplicativos.

Instalação manual: clone o repositório e crie o link
`ln -s "$(pwd)/openfortivpn-gui" ~/.local/bin/openfortivpn-gui`.

## Widget do KDE Plasma

Um botão de power no painel do Plasma 6, com quatro estados (desconectado, conectando,
conectado, erro). Ele chama o comando `openfortivpn-gui`, que precisa estar no `PATH`.

```bash
curl -fsSL https://github.com/SamuelGFDias/OpenFortVPN-gui/releases/latest/download/install-linux.sh | sh -s -- --plasma-widget
```

Depois: clique com o botão direito no painel → **Adicionar widgets** → *openfortivpn-gui*. Nas
configurações do widget dá para usar o perfil padrão ou fixar um perfil.

## Perfis de conexão

Os perfis usam o formato de configuração do `openfortivpn`, um arquivo `.conf` por conexão:

```ini
host = vpn.exemplo.com.br
port = 443
username = seu.usuario
password = sua-senha
trusted-cert = 0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
```

| | Onde ficam |
|---|---|
| Linux | `~/.config/openfortivpn-gui/profiles/` (pode criar e editar pela janela do app) e `/etc/openfortivpn/` (somente leitura) |
| Windows | `%USERPROFILE%\.config\openfortivpn-gui\profiles\` (o instalador cria). A senha **não** fica no arquivo: vai para o Gerenciador de Credenciais |

`trusted-cert` é o SHA-256 do certificado do servidor; sem ele, o `openfortivpn` mostra o valor
na primeira tentativa. No Windows, depois de criar ou mudar um perfil, rode o instalador de novo.

## Uso

- **Bandeja:** um clique conecta ou desconecta. No Windows, o botão direito abre o menu (trocar
  de perfil, cancelar uma conexão, abrir o log, sair).
- **Janela (Linux):** botão "Ligar VPN", aba de histórico, criação e edição de perfis.
  `openfortivpn-gui --minimized` abre só o ícone.

### Linha de comando

```bash
openfortivpn-gui status            # estado atual
openfortivpn-gui connect trabalho  # conecta e espera confirmar (timeout padrão: 20 s)
openfortivpn-gui disconnect
openfortivpn-gui --version
```

Todos aceitam `--json`. Saída: `0` sucesso, `1` falha (com `error.code` e `error.message`), `2`
uso inválido. O contrato do JSON está em
[`specs/001-add-cli-interface/contracts/`](specs/001-add-cli-interface/contracts/).
No Windows, use `%LOCALAPPDATA%\Programs\OpenFortVPN-gui\.venv\Scripts\python.exe openfortivpn-gui status`.

## Arquivos e logs

| | Linux | Windows |
|---|---|---|
| Estado e histórico | `~/.config/openfortivpn-gui/` | `%USERPROFILE%\.config\openfortivpn-gui\` |
| Log da conexão | `$XDG_RUNTIME_DIR/openfortivpn-gui/` (ou `~/.cache/openfortivpn-gui/`) | `%ProgramData%\OpenFortVPN-gui\openconnect.log` |
| Erros do ícone | — | `%USERPROFILE%\.cache\openfortivpn-gui\tray.log` |

**Certificado mudou?** A conexão é recusada de propósito. Confirme a troca com o administrador da
VPN, atualize ou apague a linha `trusted-cert` do perfil e (no Windows) rode o instalador.

## Desinstalar

- **Windows:** `powershell -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\Programs\OpenFortVPN-gui\windows\uninstall.ps1"`.
  Remove a tarefa, o componente elevado, as senhas guardadas e os atalhos; depois apague a pasta
  `%LOCALAPPDATA%\Programs\OpenFortVPN-gui` e, se quiser, os perfis.
- **Linux:** apague `~/.local/share/openfortivpn-gui`, `~/.local/bin/openfortivpn-gui`, os
  arquivos `openfortivpn-gui.desktop` em `~/.local/share/applications` e `~/.config/autostart`,
  e a regra em `/etc/sudoers.d/`. Widget: `kpackagetool6 --type Plasma/Applet --remove local.openfortivpn.gui.widget`.

## Segurança

- **Linux:** a regra do sudoers acima equivale a dar acesso de root à sua conta. Use só em um
  computador pessoal.
- **Windows:** a senha fica no Gerenciador de Credenciais e a autenticação roda sem
  privilégios; o componente elevado só conecta aos servidores registrados na instalação.

Modelo de ameaça completo e como relatar vulnerabilidades: [`SECURITY.md`](SECURITY.md).

## Desenvolvimento

Arquitetura em camadas (`core/` → `services/` → `controller/` → `ui/`, `ui_windows/`, `cli/`),
sem etapa de build. Ambiente, testes, convenções e como publicar uma versão em
[`CONTRIBUTING.md`](CONTRIBUTING.md); decisões de arquitetura em [`AGENTS.md`](AGENTS.md) e
[`specs/`](specs/). Mudanças por versão no [`CHANGELOG.md`](CHANGELOG.md).

## Licença

[MIT](LICENSE) © Samuel Dias.

O pacote do OpenConnect distribuído nas releases para Windows contém software de terceiros com
licenças próprias: OpenConnect e bibliotecas (LGPL 2.1 e outras licenças livres) e `wintun.dll`
(© WireGuard LLC, redistribuído sem modificação). Os textos e links para o código-fonte estão no
`NOTICE.txt` e na pasta `licenses/` do pacote.
