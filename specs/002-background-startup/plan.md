# Implementation Plan: Inicialização em Segundo Plano

**Branch**: `002-background-startup` | **Date**: 2026-09-07 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/002-background-startup/spec.md`

## Summary

Adicionar uma flag booleana `--minimized` ao executável `openfortivpn-gui`, que faz `VpnApp`
(`ui/application.py`) iniciar sem exibir a janela principal — só o tray (`TrayIndicator`) fica
ativo, com o estado real da VPN refletido normalmente (sem conectar nada automaticamente). A
janela continua acessível a qualquer momento via "Mostrar" no menu de bandeja, já cabeado a
`self.show_win`. É uma mudança pequena e de baixo risco arquitetural: um novo argumento de
`argparse` no entrypoint (reconhecido *antes* do dispatch CLI vs GUI já existente, para não colidir
com `status`/`connect`/`disconnect`) e uma condicional em `VpnApp.do_activate()` que pula
`self.win.show_all()` quando iniciado minimizado. Nenhuma mudança em `controller/`, `services/` ou
`core/` — a máquina de estados e a detecção de estado da VPN não sabem nem precisam saber que a
janela está oculta.

## Technical Context

**Language/Version**: Python 3 — mesma versão já usada pelo restante do projeto, sem pin explícito
de versão.

**Primary Dependencies**: Nenhuma dependência nova. `argparse` (stdlib), já usado em
`cli/dispatch.py`. Reaproveita `VpnApp`, `TrayIndicator` e `VpnController` já existentes.

**Storage**: Nenhuma. FR-007 exige explicitamente que o modo de inicialização não seja persistido
— determinado exclusivamente pela flag em cada invocação.

**Testing**: `pytest`, seguindo o padrão de `tests/test_cli_dispatch.py` para o parsing de argv.
A decisão de exibir ou não a janela (`do_activate`) não é coberta por teste automatizado GTK real
(Princípio V da constitution) — só a lógica de decisão (parsing de `--minimized` e o valor
booleano resultante que `VpnApp` recebe) é testada.

**Target Platform**: Linux desktop, mesmo ambiente da GUI e do autostart do KDE Plasma citado na
motivação da spec.

**Project Type**: Extensão pequena de aplicação desktop single-project existente — não introduz
novo pacote nem nova stack.

**Performance Goals**: N/A — não há requisito de performance associado a esta feature.

**Constraints**: FR-006 exige zero regressão de comportamento quando a flag não é passada; FR-008
exige que `--minimized` não afete os subcomandos `status`/`connect`/`disconnect` já existentes
(que já não abrem GUI). A detecção de `--minimized` MUST ocorrer sem importar `gi`/`Gtk` antes da
decisão CLI vs GUI já existente no entrypoint, para não regredir o Princípio I quanto ao ponto em
que GTK é importado.

**Scale/Scope**: Uso pessoal, single-machine — mudança de um argumento booleano e uma condicional.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Avaliação |
|---|---|
| I. Camadas Desacopladas via Contratos ABC | **PASS** — `--minimized` só afeta `ui/application.py` (decide se a janela é exibida); `controller/`, `services/` e `core/` permanecem inalterados. O parsing da flag em si vive fora de `ui/`, mas não introduz nenhuma dependência nova de `gi`/`Gtk` em `cli/` — só um pré-filtro de argv no entrypoint, sem importar `VpnApp`. |
| II. Sudo Não-Interativo, Nunca Pede Senha | **PASS** (N/A) — nenhuma operação privilegiada nova; FR-004 exige explicitamente que nenhuma VPN seja conectada automaticamente no modo minimizado. |
| III. Perfis Administrados Somente-Leitura | **PASS** (N/A) — feature não toca em perfis. |
| IV. Interface em Português (PT-BR) | **PASS** (N/A direto) — `--minimized` é um argumento de linha de comando (convenção já em inglês, como `--json`), não uma mensagem de UI para usuário final. Nenhum texto novo voltado ao usuário é introduzido. |
| V. Testes por Contrato, Não por Framework de UI | **PASS** — a nova lógica testável (parsing de `--minimized` no entrypoint/`cli/dispatch.py`, e o valor booleano que controla `show_all()`) é coberta por `pytest` sem depender de GTK real; a renderização visual da janela oculta/visível continua fora do escopo de teste automatizado, coberta apenas por smoke test manual se necessário. |
| VI. Sem Build Step | **PASS** (N/A) — nenhuma dependência nova, nenhum build step introduzido. |

Nenhuma violação — tabela de Complexity Tracking não se aplica.

**Re-check pós-Phase 1 (design)**: `data-model.md` e `quickstart.md` revisados contra os 6
princípios — nenhuma violação nova. Não há contrato formal de interface externa nova (a flag é
documentada em `data-model.md`/`quickstart.md`, não em `contracts/`, por não expor um schema de
dados como `status --json` — decisão de escopo consistente com o tamanho da feature).

## Project Structure

### Documentation (this feature)

```text
specs/002-background-startup/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── checklists/
│   └── requirements.md  # já existente (pré-plan)
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
openfortivpn-gui               # entrypoint existente — reconhece --minimized antes do dispatch CLI vs GUI

cli/
└── dispatch.py                # existente — ganha parse_startup_flags()/função equivalente para extrair
                                # --minimized de argv antes de decidir is_cli_invocation(); não afeta
                                # os subparsers de status/connect/disconnect

ui/
└── application.py             # existente — VpnApp.__init__/do_activate ganham parâmetro `minimized`
                                # (default False); quando True, pula self.win.show_all()

controller/                    # existente, inalterado
services/                      # existente, inalterado
core/                           # existente, inalterado

tests/
└── test_cli_dispatch.py       # existente — ganha casos cobrindo o parsing de --minimized
```

**Structure Decision**: nenhum pacote novo. A flag é reconhecida no ponto de entrada (reaproveitando
`cli/dispatch.py`, que já é o único módulo que processa `argv` antes de decidir entre CLI e GUI, sem
importar `gi`/`Gtk`) e o efeito é aplicado em `ui/application.py`, o único pacote que já lida com
`Gtk.Application`/janela/tray — consistente com o Princípio I.

## Complexity Tracking

*Não aplicável — nenhuma violação de Constitution Check.*
