# Phase 1 — Data Model: Widget de Plasma para VPN

Este componente não introduz persistência própria além da configuração nativa de instância de
plasmoid (KConfigXT, por `contents/config/main.xml`) e do estado volátil mantido em memória por
cada instância do widget enquanto o `plasmashell` roda. Não há banco de dados, arquivo próprio, nem
reaproveitamento de `~/.config/openfortivpn-gui/*` (o widget nunca lê arquivos internos da
aplicação principal — FR-003/FR-018).

## Entidade: Estado do botão (`widgetState`)

Propriedade QML em memória (`main.qml`), não persistida — recalculada a cada início do widget via
a primeira consulta de `status --json`.

| Valor | Significado | Transições de entrada |
|---|---|---|
| `"disconnected"` | Nenhuma sessão VPN ativa | estado inicial (antes do 1º `status`); `status` retorna `state: "disconnected"`; clique a partir de `"error"` volta para cá antes de tentar conectar |
| `"connecting"` | Uma invocação de `connect` está em andamento | clique em `"disconnected"` ou `"error"` (com perfil resolvido com sucesso) |
| `"connected"` | Sessão VPN ativa | `connect` retorna sucesso (`state: "connected"`); `status` periódico retorna `state: "connected"` (ex.: conectado por fora, tray ou janela) |
| `"error"` | Falha transitória — perfil inexistente, nenhum perfil, timeout/falha da CLI | perfil resolvido não está em `profiles`; nenhum perfil existe; timeout de invocação; `connect`/`status`/`disconnect` retornam `ErrorPayload`; `stderr`/exit code inesperado |

Transições **não** cobertas por este enum (tratadas como no-op, FR-007): clique enquanto
`widgetState == "connecting"`.

Campo auxiliar (não um "estado" adicional, só o texto do tooltip): `errorDetail: string` —
mensagem resumida em PT-BR exibida no tooltip quando `widgetState == "error"` (mapeamento de causa
→ texto em `contracts/plasmoid-cli-contract.md`).

## Entidade: Modo de resolução de perfil do widget (configuração por instância)

Persistida pelo próprio Plasma via KConfigXT (`contents/config/main.xml`), por instância de
widget — cada cópia do plasmoid no painel/desktop tem sua própria cópia independente destes dois
campos.

| Campo XML | Tipo | Default | Significado |
|---|---|---|---|
| `UseDefaultProfile` | `Bool` | `true` | `true` = modo "perfil padrão atual" (FR-009, comportamento ao adicionar o widget pela primeira vez); `false` = modo "perfil específico" |
| `FixedProfile` | `String` | `""` | Nome do perfil fixo escolhido nas configurações; só tem efeito quando `UseDefaultProfile == false`; ignorado (não lido) quando `true` |

Regra de mutualidade (FR-008): exatamente uma das duas opções está ativa a qualquer momento,
governada só por `UseDefaultProfile` — não existe um terceiro valor combinando os dois, nem um
estado "nenhum modo selecionado" (o default cobre a ausência de configuração).

**Resolução do perfil efetivo a cada clique de conectar** (função pura em `main.qml`, sem cache —
FR-010, FR-011, FR-012):

```text
se UseDefaultProfile:
    perfil = (consulta status --json agora).selected_profile   # null possível
senão:
    perfil = FixedProfile
```

`perfil` resultante é então validado contra `(consulta status --json agora).profiles` antes de
disparar `connect` (FR-013/FR-014) — a mesma consulta de `status --json` feita para resolver o modo
"padrão atual" já traz `profiles`; no modo "perfil específico", uma consulta de `status --json`
equivalente é feita só para obter `profiles` e validar `FixedProfile` contra ela (nunca se confia
em uma lista de perfis obtida em um momento anterior/cacheada).

## Entidade: Perfil padrão compartilhado

Não é armazenada nem definida pelo widget — é só o campo `selected_profile` do `StatusPayload`
(`specs/001-add-cli-interface/contracts/status-schema.json`), mantido pela aplicação principal
(`VpnController.selected_profile`, compartilhado entre tray e janela). O widget é
exclusivamente leitor desse campo, nunca escritor (nenhum comando `openfortivpn-gui` invocado por
este widget altera `selected_profile` — nem `connect` nem `disconnect` o fazem, conforme contrato
já existente da feature 001).

## Relação entre entidades

```text
┌─────────────────────────┐        lê (status --json)        ┌──────────────────────────┐
│ Aplicação principal      │ ───────────────────────────────► │ Widget (por instância)    │
│ (VpnController real,     │                                  │  - widgetState             │
│  fonte de verdade única) │                                  │  - errorDetail             │
│  - selected_profile      │                                  │  - config: UseDefaultProfile│
│  - profiles              │                                  │           FixedProfile     │
│  - state/session         │ ◄─────────────────────────────── │                             │
└─────────────────────────┘   dispara (connect/disconnect)    └──────────────────────────┘
```

Nenhuma seta de "escrita direta" existe fora da CLI — todo o contato widget → aplicação passa por
`openfortivpn-gui <subcomando> --json` como processo externo (FR-003, FR-018), nunca leitura de
arquivo nem D-Bus.
