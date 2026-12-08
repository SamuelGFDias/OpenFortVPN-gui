# Plano e decisões

## Cliente VPN

`openfortivpn` não tem versão oficial para Windows. É usado o OpenConnect v9.21
(`--protocol=fortinet`, suporte descrito como experimental pelo projeto) com Wintun. Os hashes
dos arquivos aceitos estão em `windows/openconnect-v9.21.sha256`.

## Separação de privilégios

| Parte | Privilégio | O que recebe |
|-------|------------|--------------|
| Autenticação (`openconnect --authenticate`) | usuário | senha, pela entrada padrão |
| Tarefa agendada → `vpn-helper.ps1` → OpenConnect | administrador | só `host:porta` e cookie de sessão |

Arquivos trocados:

- `%USERPROFILE%\.cache\openfortivpn-gui\request.json` (app → elevado): `id`, `server`,
  `cookie`; apagado pelo app assim que o pedido é atendido.
- `%USERPROFILE%\.cache\openfortivpn-gui\stop` (app → elevado): `id` da sessão a encerrar.
- `%ProgramData%\OpenFortVPN-gui\status.json` e `openconnect.log` (elevado → app); usuários só
  leem. O componente elevado não grava nem apaga nada em pastas do usuário.

Proteções do componente elevado: roda de `Program Files`; só conecta a servidores de
`servers.json`, com o pin de lá; valida o formato do pedido; dá ao OpenConnect um ambiente
criado do zero (o `vpnc-script` monta comandos com variáveis de ambiente); o instalador
acrescenta `/D` ao `cmd` do `vpnc-script` para ignorar o AutoRun do registro do usuário.

Risco aceito: qualquer programa do próprio usuário pode acionar a tarefa e criar ou derrubar o
túnel para um servidor já registrado (precisa de um cookie válido para conectar). Como em todo
atalho elevado por tarefa agendada, o UAC não é uma barreira de segurança forte.

## Desvios da constitution

- **II (sudo não interativo)**: não existe `sudo` no fluxo; o equivalente é a tarefa agendada
  sob demanda, que também nunca pede senha.
- **VI (sem build step / dependências mínimas)**: continua sem build; há dependências `pip` só
  no Windows (`pystray`, `Pillow`) e um instalador, necessário por causa do componente elevado.
- **Stack (GTK3)**: a camada `ui/` não roda no Windows; `ui_windows/` é a interface lá.

A constitution não foi emendada.

## Ainda não validado

Depende de executar o instalador com administrador e conectar na VPN real: permissões em
`%ProgramData%`, registro e acionamento da tarefa agendada sem elevação, criação do adaptador e
rotas pelo componente elevado.
