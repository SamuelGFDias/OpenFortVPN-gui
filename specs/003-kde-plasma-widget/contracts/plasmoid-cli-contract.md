# Contrato — invocação da CLI pelo widget de Plasma

Este documento não redefine o contrato da CLI em si (`specs/001-add-cli-interface/contracts/`,
imutável por esta feature) — documenta apenas como o widget QML a invoca e como cada saída se
traduz em `widgetState`/tooltip. É a interface nova introduzida por esta feature (o "consumidor
QML" da CLI já existente).

## Comandos invocados, literalmente

| Situação | Comando | Timeout de watchdog (§3 `research.md`) |
|---|---|---|
| Polling periódico e resolução de "perfil padrão atual" | `openfortivpn-gui status --json` | 5000 ms |
| Popular a lista de perfis do painel de configurações | `openfortivpn-gui status --json` | 5000 ms |
| Clique em estado `disconnected`/`error` | `openfortivpn-gui connect <perfil> --json --timeout 20` | 25000 ms |
| Clique em estado `connected` | `openfortivpn-gui disconnect --json` | 10000 ms |

`<perfil>` é sempre um nome já validado contra `profiles` (nunca digitado livremente — FR-019) e
sempre passado como argumento isolado do `cmd` (sem necessidade de escaping além de aspas simples
ao redor do nome, já que nomes de perfil são nomes de arquivo `sanitize_profile_filename()`-limpos
pela própria aplicação principal — sem espaços/metacaracteres de shell).

## Mapeamento de saída → `widgetState`

| Situação observada | `widgetState` resultante | `errorDetail` (tooltip, PT-BR) |
|---|---|---|
| `status` exit 0, `state: "disconnected"` | `disconnected` | — |
| `status` exit 0, `state: "connecting"` | `connecting` | — |
| `status` exit 0, `state: "connected"` | `connected` | — |
| `connect` disparado, aguardando conclusão | `connecting` | — |
| `connect` exit 0, `state: "connected"` | `connected` | — |
| `disconnect` disparado, aguardando conclusão | `connecting` (ver nota) | — |
| `disconnect` exit 0, `state: "disconnected"` | `disconnected` | — |
| Perfil resolvido (fixo ou padrão) não está em `profiles` | `error` | "Perfil não encontrado" |
| `profiles` vazio (nenhum perfil no sistema) | `error` | "Nenhum perfil configurado" |
| Modo "padrão atual" com `selected_profile: null` | `error` | "Nenhum perfil configurado" |
| `error.code == "profile_not_found"` | `error` | "Perfil não encontrado" |
| `error.code == "already_connected"` | consulta `status` de novo (ver nota) | "Já existe uma conexão ativa" (transitório) |
| `error.code == "not_connected"` | consulta `status` de novo (ver nota) | "Nenhuma conexão para desconectar" (transitório) |
| `error.code == "connect_timeout"` | `error` | "Tempo esgotado ao conectar" |
| `error.code == "sudo_denied"` | `error` | "Permissão negada (sudo)" |
| `error.code == "internal_error"` | `error` | "Falha ao conectar" / "Falha ao desconectar" (conforme comando) |
| Timeout de watchdog do processo (§3) estourado | `error` | "Falha ao consultar o status" (status) / "Tempo esgotado ao conectar" (connect) / "Falha ao desconectar" (disconnect) |
| Exit code != 0 sem JSON parseável em `stdout`, ou processo não encontrado (`openfortivpn-gui` fora do `PATH`) | `error` | "Falha ao consultar o status" |

**Nota sobre `already_connected`/`not_connected`**: são condições de corrida legítimas (ex.: outra
via — tray/janela — já conectou/desconectou entre o último `status` e o clique no widget), não uma
falha real de configuração do widget. Em vez de exibir erro, o tratamento é reconsultar `status
--json` imediatamente e adotar o `widgetState` real resultante (`connected` ou `disconnected`,
conforme o caso) — o usuário só vê o estado correto, sem um "erro" espúrio por algo que já foi
resolvido por outra via.

## Idioma

Todo `errorDetail`/tooltip exibido ao usuário é PT-BR (Princípio IV da constitution, já vigente
para toda mensagem de UI do projeto). Os identificadores QML internos (`widgetState`, nomes de
propriedade, nomes de arquivo) seguem inglês, como o restante do código-fonte do projeto.
