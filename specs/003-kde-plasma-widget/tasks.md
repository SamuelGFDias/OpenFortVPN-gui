---

description: "Task list template for feature implementation"
---

# Tasks: Widget de Plasma para VPN

**Input**: Design documents from `/specs/003-kde-plasma-widget/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/plasmoid-cli-contract.md, quickstart.md

**Tests**: Não solicitados para este componente (decisão explícita da tarefa e de `plan.md` —
QML de plasmoid não é testável por `pytest` sem simular um `plasmashell` inteiro). Nenhuma task de
teste automatizado é gerada; a verificação é estática (JSON/XML/`qmllint`) + roteiro manual em
`quickstart.md`.

**Organization**: Tasks agrupadas por user story (US1/US2/US3, conforme `spec.md`) para permitir
implementação e verificação independentes de cada uma.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**: A qual user story esta tarefa pertence (US1, US2, US3)
- Caminhos de arquivo exatos em cada descrição

## Path Conventions

Projeto único, componente novo e independente: `plasma-widget/package/` na raiz do repositório
(ver `plan.md` — Project Structure). Nenhum arquivo Python da aplicação GTK é tocado.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Esqueleto do pacote de plasmoid — estrutura de diretórios e metadados que todo o
resto depende para existir como um plasmoid instalável.

- [x] T001 Criar a estrutura de diretórios do pacote: `plasma-widget/package/contents/ui/` e
      `plasma-widget/package/contents/config/`
- [x] T002 [P] Criar `plasma-widget/package/metadata.json` (`KPackageStructure: "Plasma/Applet"`,
      `KPlugin.Id: "local.openfortivpn.gui.widget"`, `Name`, `Description` em PT-BR, `Icon:
      "network-vpn"` como ícone default do pacote, `X-Plasma-API-Minimum-Version: "6.0"`,
      `X-Plasma-MainScript: "ui/main.qml"` — seguir a estrutura real confirmada em
      `research.md` §2 contra `/usr/share/plasma/plasmoids/org.kde.plasma.vault/metadata.json`)
- [x] T003 [P] Criar `plasma-widget/package/contents/config/main.xml` (esquema KConfigXT: grupo
      `General` com `UseDefaultProfile` — `Bool`, default `true` — e `FixedProfile` — `String`,
      default vazio — conforme `data-model.md` § "Modo de resolução de perfil do widget")
- [x] T004 [P] Criar `plasma-widget/package/contents/config/config.qml` (declara uma única
      `ConfigCategory`/página "Geral" apontando para `configGeneral.qml`, convenção padrão de
      pacote de plasmoid)

**Checkpoint**: pacote tem metadados e esquema de configuração válidos, mas nenhum QML funcional
ainda.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Infraestrutura QML compartilhada por todas as user stories — invocação da CLI,
visual do botão, e o laço de leitura/exibição de estado. Nenhuma user story pode ser considerada
completa sem esta fase.

**⚠️ CRITICAL**: nenhuma tarefa de US1/US2/US3 deve começar antes desta fase estar completa.

- [x] T005 [P] Implementar `plasma-widget/package/contents/ui/CliRunner.qml` — componente
      `QtObject` que encapsula um `Plasma5Support.DataSource` (`engine: "executable"`, import
      `org.kde.plasma.plasma5support`) com uma função `exec(cmd, timeoutMs)`, um `Timer` de
      watchdog por invocação (`disconnectSource(cmd)` ao estourar o timeout — mata o processo,
      conforme `research.md` §1/§3) e dois sinais: `finished(cmd, exitCode, stdout, stderr)` e
      `timedOut(cmd)`. Não depende de nenhum outro arquivo desta feature.
- [x] T006 [P] Implementar `plasma-widget/package/contents/ui/PowerButtonVisual.qml` — visual do
      botão de power nos 4 estados (desconectado/conectando/conectado/erro), cada um
      distinguível sem texto permanente (ex.: cor do ícone + indicador de progresso/alerta
      sobreposto conforme decidido nesta implementação), recebendo o estado atual via property
      (`property string state`) e expondo `signal clicked()` — reutilizável tanto por
      `compactRepresentation` quanto por `fullRepresentation` (FR-001, FR-002)
- [x] T007 Implementar o esqueleto de `plasma-widget/package/contents/ui/main.qml`: `PlasmoidItem`
      raiz, propriedades `widgetState` (default `"disconnected"`) e `errorDetail`, uma instância
      de `CliRunner` (T005), `compactRepresentation` e `fullRepresentation` instanciando
      `PowerButtonVisual` (T006) ligado a `widgetState`, e bindings de
      `Plasmoid.toolTipMainText`/`Plasmoid.toolTipSubText` (texto definitivo entra em T013)
- [x] T008 Implementar o `Timer` de polling periódico em `main.qml`
      (`statusPollIntervalMs = 4000`, ver `research.md` §3): a cada disparo, quando
      `widgetState != "connecting"`, invoca `CliRunner.exec("openfortivpn-gui status --json",
      5000)`, faz parse do JSON de `stdout` e atualiza `widgetState`
      (`disconnected`/`connecting`/`connected`), `selectedProfile` e `profiles` (armazenados em
      properties de `main.qml`, nunca cacheados entre cliques — só para exibição/latest-known-
      state); falha de parse/exit code inesperado/timeout leva a `widgetState = "error"` com
      `errorDetail` conforme `contracts/plasmoid-cli-contract.md`

**Checkpoint**: o widget, uma vez instalado, já reflete visualmente o estado real da VPN
(atualizado a cada ~4s) nos 4 estados — mas ainda não reage a cliques.

---

## Phase 3: User Story 1 - Ligar e desligar a VPN padrão com um clique (Priority: P1) 🎯 MVP

**Goal**: clique no botão conecta/desconecta o perfil marcado como padrão na aplicação principal,
sem nenhuma configuração manual do widget (comportamento default ao adicionar o widget).

**Independent Test**: adicionar o widget ao painel sem tocar em suas configurações, clicar para
conectar, confirmar "conectado" no widget/tray/janela; clicar de novo para desconectar; conectar
por fora (tray/janela) e observar o widget refletir sem clique — roteiro completo em
`quickstart.md` § "US1".

### Implementation for User Story 1

- [x] T009 [US1] Implementar `resolveProfile()` em `main.qml` para o modo "perfil padrão atual"
      (`cfg_UseDefaultProfile == true`): dispara `CliRunner.exec("openfortivpn-gui status
      --json", 5000)` e usa `selected_profile`/`profiles` da resposta **daquela consulta**, nunca
      de um valor armazenado de um poll anterior (FR-010, FR-011; `data-model.md` §
      "Resolução do perfil efetivo")
- [x] T010 [US1] Implementar `handleClicked()` em `main.qml`, conectado ao `signal clicked()` de
      `PowerButtonVisual` (T006) em ambas as representações: no-op se `widgetState ==
      "connecting"` (FR-007); se `"connected"`, dispara desconexão (T011); se `"disconnected"` ou
      `"error"`, resolve o perfil (T009 ou T016, conforme `cfg_UseDefaultProfile`), valida contra
      `profiles` da mesma consulta e, se válido, dispara conexão (T011) e transiciona para
      `"connecting"` — se inválido/ausente, transiciona direto para `"error"` sem disparar
      `connect` (FR-005, FR-006, FR-013, FR-014, FR-016)
- [x] T011 [US1] Implementar as invocações de `connect`/`disconnect` via `CliRunner` em
      `main.qml`: `openfortivpn-gui connect <perfil> --json --timeout 20` (timeout de watchdog
      25000 ms) e `openfortivpn-gui disconnect --json` (timeout de watchdog 10000 ms), atualizando
      `widgetState` a partir do `StatusPayload`/`ErrorPayload` retornado, conforme a tabela de
      `contracts/plasmoid-cli-contract.md`
- [x] T012 [US1] Implementar em `main.qml` o tratamento de `error.code` e de timeout de watchdog
      conforme `contracts/plasmoid-cli-contract.md`: `already_connected`/`not_connected`
      reconsultam `status --json` imediatamente (sem exibir erro); demais códigos e timeouts
      levam a `widgetState = "error"` com `errorDetail` mapeado na tabela do contrato
- [x] T013 [US1] Finalizar o binding de `Plasmoid.toolTipMainText`/`Plasmoid.toolTipSubText` em
      `main.qml`: texto curto em PT-BR por estado (ex.: "Conectado", "Desconectado",
      "Conectando…") e, em `"error"`, `errorDetail` como subtexto (FR-017)
- [x] T014 [US1] Validação manual: seguir o roteiro "US1 — perfil padrão, sem configuração
      manual" de `specs/003-kde-plasma-widget/quickstart.md` após instalar o pacote com
      `kpackagetool6` (ver quickstart § 2) — confirmar os 4 passos do roteiro e as condições de
      erro relevantes ("Nenhum perfil no sistema", "CLI lenta/travada", "Recuperação por novo
      clique") já cobertas por esta fase (FR-014, FR-015, FR-016)

**Checkpoint**: User Story 1 completa e testável isoladamente — MVP do widget.

---

## Phase 4: User Story 2 - Fixar o widget a um perfil específico (Priority: P2)

**Goal**: o painel de configurações do widget permite escolher um perfil específico pelo nome; a
partir daí, o botão sempre atua sobre ele, independentemente do perfil padrão da aplicação
principal.

**Independent Test**: configurar um perfil fixo diferente do padrão atual, trocar o padrão da
aplicação por outra via, confirmar que o widget continua usando o perfil fixo — roteiro em
`quickstart.md` § "US2".

### Implementation for User Story 2

- [x] T015 [P] [US2] Implementar
      `plasma-widget/package/contents/ui/configGeneral.qml`: dois `RadioButton` mutuamente
      exclusivos ("Usar o perfil padrão atual" / "Perfil específico:") com `checked` ligado a
      `cfg_UseDefaultProfile` (binding automático do KCM loader, sem declarar `property` — ver
      `research.md`/convenção padrão de páginas de config de plasmoid), um `ComboBox` habilitado
      só quando "Perfil específico" está marcado, populado ao abrir a página
      (`Component.onCompleted`) via uma instância própria de `CliRunner` (T005) rodando
      `openfortivpn-gui status --json` e lendo `profiles` da resposta (nunca digitação livre —
      FR-019), com `currentIndex` inicial apontando para `cfg_FixedProfile` quando já configurado,
      e escrita em `cfg_FixedProfile` ao mudar a seleção (FR-008)
- [x] T016 [US2] Implementar em `main.qml` o ramo "perfil específico" de `resolveProfile()`
      (`cfg_UseDefaultProfile == false`): usa `cfg_FixedProfile` diretamente, ignorando
      `selected_profile` da resposta de `status`, mas ainda validando `cfg_FixedProfile` contra a
      lista `profiles` da consulta mais recente antes de conectar (FR-012; depende de T009 só
      para reaproveitar a mesma consulta de `status --json` que já traz `profiles`)
- [x] T017 [US2] Confirmar/ajustar em `main.qml` que a validação de "perfil não encontrado"
      (T012) cobre igualmente o caso de `cfg_FixedProfile` apontar para um perfil removido/
      renomeado por fora (Edge Case da spec) — sem disparar `connect` com nome inválido (FR-013)
- [x] T018 [US2] Validação manual: roteiro "US2 — perfil fixo" de
      `specs/003-kde-plasma-widget/quickstart.md`, incluindo reabrir as configurações e confirmar
      que a seleção "Perfil específico" persiste com o mesmo nome (Acceptance Scenario 3 da US2)

**Checkpoint**: User Stories 1 e 2 funcionam ambas, de forma independente.

---

## Phase 5: User Story 3 - Reconfigurar o widget de volta para o perfil padrão compartilhado (Priority: P3)

**Goal**: alternar de volta para "usar o perfil padrão atual" a partir de um widget já fixado a
um perfil específico, sem remover/readicionar o widget.

**Independent Test**: com um widget já configurado em modo fixo, reabrir as configurações,
selecionar "usar o perfil padrão atual", salvar, e confirmar que o widget volta a seguir o
perfil padrão compartilhado — roteiro em `quickstart.md` § "US3".

### Implementation for User Story 3

- [x] T019 [US3] Confirmar em `configGeneral.qml` (T015) que alternar o `RadioButton` de "Perfil
      específico" de volta para "Usar o perfil padrão atual" grava `cfg_UseDefaultProfile = true`
      corretamente e que `resolveProfile()` (T009) volta a ser o ramo efetivamente usado em
      `main.qml` no clique seguinte, sem nenhum resquício de `cfg_FixedProfile` sendo lido
      enquanto `cfg_UseDefaultProfile == true` — este item é essencialmente uma verificação da
      simetria já implementada em T009/T015/T016, não código novo
- [x] T020 [US3] Validação manual: roteiro "US3 — voltar para 'perfil padrão atual'" de
      `specs/003-kde-plasma-widget/quickstart.md`

**Checkpoint**: todas as três user stories funcionam de forma independente.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: validação estática do pacote completo e atualização da documentação viva do
repositório.

- [x] T021 [P] Validar sintaxe de todo JSON/XML gerado:
      `python3 -m json.tool plasma-widget/package/metadata.json` e
      `xmllint --noout plasma-widget/package/contents/config/main.xml`
- [x] T022 [P] Rodar `qmllint` em `plasma-widget/package/contents/ui/*.qml` se disponível no
      ambiente; se indisponível, confirmar que a limitação já registrada em `research.md` § 5
      continua válida (não é um bloqueio de entrega)
- [x] T023 Complementar `AGENTS.md` (raiz do repositório) com uma seção descrevendo o novo
      componente `plasma-widget/` (o que é, como se comunica com a CLI, onde vive a configuração
      por instância) — sem reescrever a seção já existente sobre a flag `--minimized`
- [x] T024 Executar o checklist final: percorrer FR-001 a FR-019 de `spec.md` e confirmar, um a
      um, qual task desta lista o implementa (rastreabilidade de cobertura completa antes de
      considerar a feature pronta)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: sem dependências — pode começar imediatamente
- **Foundational (Phase 2)**: depende da Phase 1 — bloqueia todas as user stories
- **User Story 1 (Phase 3)**: depende só da Phase 2
- **User Story 2 (Phase 4)**: depende da Phase 2; T016/T017 dependem tecnicamente de T009 (mesma
  função `resolveProfile()`/mesma validação de T012), mas a US2 é testável isoladamente do ponto
  de vista do usuário assim que T015-T018 estão prontas — US1 não precisa estar "aceita" para US2
  ser implementada, só a Foundational
- **User Story 3 (Phase 5)**: depende de T009 e T015 (Phase 3/4) já existirem — é a única user
  story que não é implementável de forma isolada de código novo, por natureza (é a direção
  inversa do toggle que a US2 já implementa); mesmo assim tem seu próprio critério de teste
  independente (roteiro de verificação dedicado)
- **Polish (Phase 6)**: depende de todas as user stories desejadas estarem completas

### Parallel Opportunities

- T002, T003, T004 (Phase 1) — arquivos distintos, sem dependência entre si
- T005, T006 (Phase 2) — arquivos distintos (`CliRunner.qml`, `PowerButtonVisual.qml`), sem
  dependência entre si; ambos são pré-requisito de T007
- T021, T022 (Phase 6) — verificações independentes

---

## Implementation Strategy

### MVP First (User Story 1)

1. Completar Phase 1 (Setup) e Phase 2 (Foundational)
2. Completar Phase 3 (US1) — T009 a T014
3. **Parar e validar**: rodar o roteiro "US1" de `quickstart.md` num KDE Plasma real
4. Esse é o MVP utilizável do widget — conectar/desconectar o perfil padrão com um clique

### Incremental Delivery

1. Setup + Foundational → pacote instalável, mostrando estado real (sem clique ainda)
2. + US1 → MVP funcional (perfil padrão, um clique) → validar com quickstart
3. + US2 → perfil fixo por instância → validar com quickstart
4. + US3 → reversão para perfil padrão → validar com quickstart
5. + Polish → validação estática completa + `AGENTS.md` atualizado
