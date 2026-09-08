---

description: "Task list template for feature implementation"
---

# Tasks: Inicialização em Segundo Plano

**Input**: Design documents from `/specs/002-background-startup/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, quickstart.md

**Tests**: Incluídas — o Princípio V da constitution exige cobertura via `pytest` para tudo fora
de `ui/` que seja testável sem GTK real; o parsing de `--minimized` (`cli/dispatch.py`) é
exatamente esse caso. A decisão de exibir/ocultar a janela real em `ui/application.py` não tem
teste automatizado que dependa de renderização GTK (mesmo Princípio), só validação manual via
`quickstart.md`.

**Organization**: Tarefas agrupadas por user story (spec.md). US1 = iniciar minimizado (P1),
US2 = preservar comportamento sem a flag (P2, não-regressão).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência de tarefa incompleta)
- **[Story]**: US1 = iniciar com `--minimized`, US2 = iniciar sem flag (não-regressão)

## Path Conventions

Projeto único existente — nenhum pacote novo. Arquivos tocados: `cli/dispatch.py`,
`openfortivpn-gui` (entrypoint), `ui/application.py`, `tests/test_cli_dispatch.py` e/ou um novo
`tests/test_application_minimized.py`, conforme `plan.md` § Project Structure.

---

## Phase 1: Setup

**Purpose**: nenhum esqueleto novo é necessário — todos os arquivos tocados já existem.

- [x] T001 Nenhuma ação de setup necessária (feature reaproveita `cli/dispatch.py`,
  `openfortivpn-gui` e `ui/application.py` já existentes; sem pacote novo).

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: extrair a função de parsing de `--minimized`, compartilhada pelas duas user stories
(é o mesmo código de decisão que roda em qualquer invocação, com ou sem a flag).

**⚠️ CRITICAL**: nenhuma user story começa antes desta fase estar completa.

- [x] T002 Adicionar `extract_minimized_flag(argv: list[str]) -> tuple[bool, list[str]]` em
  `cli/dispatch.py` (`research.md` §1): devolve `(True, argv_sem_a_flag)` se `"--minimized"`
  estiver presente em qualquer posição de `argv`, ou `(False, argv)` inalterado caso contrário.
  Função pura, sem `import gi`/`Gtk`, seguindo o estilo dos demais helpers do módulo.
- [x] T003 Atualizar o entrypoint `openfortivpn-gui` (raiz) para chamar
  `extract_minimized_flag(sys.argv[1:])` **antes** de `is_cli_invocation()`, usando o `argv`
  filtrado (sem `--minimized`) tanto para `is_cli_invocation()`/`cli_main()` quanto para decidir
  o modo GUI — preservando o `sys.path.insert` e a ordem de imports já existente (checagem de CLI
  antes de `from ui.application import VpnApp`).

**Checkpoint**: `extract_minimized_flag()` testável isoladamente; entrypoint ainda não usa o
booleano resultante em `VpnApp` (isso é US1).

---

## Phase 3: User Story 1 - Iniciar automaticamente com o login sem interromper a tela (Priority: P1) 🎯 MVP

**Goal**: `openfortivpn-gui --minimized` inicia sem exibir a janela principal, com tray ativo e
refletindo o estado real da VPN, sem conectar nada automaticamente.

**Independent Test**: executar `openfortivpn-gui --minimized` e confirmar visualmente que nenhuma
janela aparece, mas o ícone de bandeja fica visível e funcional (`quickstart.md` passo 2).

### Tests for User Story 1

- [x] T004 [P] [US1] Em `tests/test_cli_dispatch.py`, adicionar casos para
  `extract_minimized_flag()`: presença isolada (`["--minimized"]` → `(True, [])`), ausência
  (`["status"]` → `(False, ["status"])`), presença antes de subcomando
  (`["--minimized", "status"]` → `(True, ["status"])`), presença depois de subcomando
  (`["status", "--minimized"]` → `(True, ["status"])`), combinada com `--json`
  (`["status", "--minimized", "--json"]` → `(True, ["status", "--json"])`), e `argv` vazio
  (`[]` → `(False, [])`).
- [x] T005 [P] [US1] Criar `tests/test_application_minimized.py` cobrindo, sem instanciar GTK
  real além do necessário: `VpnApp(minimized=True)` armazena a decisão (ex.: `app._minimized is
  True`) e `VpnApp(minimized=False)`/`VpnApp()` (default) armazenam `False` — validando a
  interface do construtor descrita em `research.md` §2 e `data-model.md`, sem chamar
  `do_activate()` (que exige um `Gtk.Application` registrado/display).

### Implementation for User Story 1

- [x] T006 [US1] Em `ui/application.py`, adicionar o parâmetro `minimized: bool = False` a
  `VpnApp.__init__`, armazenado em `self._minimized` (`research.md` §2, `data-model.md`).
- [x] T007 [US1] Em `ui/application.py`, `VpnApp.do_activate()`: trocar a chamada incondicional
  `self.win.show_all()` por `if not self._minimized: self.win.show_all()` — sem nenhuma outra
  mudança no corpo do método (construção da janela/stack/tray, `controller.initialize()`,
  `_handle_events`, `_refresh_history()`, `_render()` e `GLib.timeout_add_seconds` continuam
  incondicionais, para que o tray reflita o estado real e `show_win()`/`present()` funcionem
  depois normalmente).
- [x] T008 [US1] Atualizar o entrypoint `openfortivpn-gui` (raiz) para instanciar
  `VpnApp(minimized=minimized)` usando o booleano de `extract_minimized_flag()` (T003) quando cai
  no modo GUI.

**Checkpoint**: US1 completa e testável de forma independente — `--minimized` sozinho já entrega
o valor da feature (SC-001, SC-002, SC-004).

---

## Phase 4: User Story 2 - Preservar o comportamento atual para inícios normais (Priority: P2)

**Goal**: `openfortivpn-gui` sem argumentos continua exibindo a janela principal imediatamente,
sem nenhuma diferença perceptível de comportamento (não-regressão, FR-006).

**Independent Test**: executar `openfortivpn-gui` sem argumentos e confirmar que a janela aparece
imediatamente, como antes desta feature (`quickstart.md` passo 1).

### Tests for User Story 2

- [x] T009 [P] [US2] Em `tests/test_cli_dispatch.py`, confirmar que `is_cli_invocation()` e
  `build_parser()` permanecem com o comportamento exato de antes desta feature quando `argv` não
  contém `--minimized` (reaproveita os testes já existentes — apenas garantir que nenhum caso
  quebrou após T002/T003; sem novo assert além dos já cobertos, a menos que a revisão encontre
  lacuna).
- [x] T010 [US2] Confirmar (via os testes de T005) que `VpnApp()` sem argumento — a forma como
  `openfortivpn-gui` instancia hoje e como `if __name__ == "__main__":` no final de
  `ui/application.py` continua instanciando — resulta em `self._minimized is False`, preservando
  FR-006.

### Implementation for User Story 2

- [x] T011 [US2] Revisar `openfortivpn-gui` (T003/T008) e `ui/application.py` (T006/T007) para
  confirmar que, com `argv` sem `--minimized`, o caminho de execução é byte-a-byte idêntico ao
  existente antes desta feature (mesma ordem de import, `is_cli_invocation()` recebendo o mesmo
  `argv`, `VpnApp(minimized=False)` equivalente a `VpnApp()`, `show_all()` sempre chamado). Nenhuma
  mudança de código esperada nesta task além de eventual ajuste de nomes de variável para deixar
  isso explícito — é uma revisão de não-regressão, não uma nova implementação.

**Checkpoint**: as duas user stories completas — feature pronta para os cenários manuais restantes
do `quickstart.md` (passos 4 e 5, edge cases de FR-008 e reattach).

---

## Phase 5: Polish & Cross-Cutting Concerns

**Purpose**: acabamento e validação final, fora do escopo de uma user story específica.

- [x] T012 [P] Rodar `ruff` (ou o linter configurado em `requirements/dev.txt`) sobre
  `cli/dispatch.py`, `openfortivpn-gui`, `ui/application.py` e os arquivos de teste tocados;
  corrigir achados.
- [x] T013 Rodar `python3 -m pytest tests/test_cli_dispatch.py tests/test_application_minimized.py
  -v` e confirmar 100% de sucesso.
- [x] T014 Atualizar `AGENTS.md` (seção "Arquitetura / fluxo", parágrafo sobre "Interface CLI
  programática (issue #8...)") para documentar a flag `--minimized`: onde é reconhecida
  (`extract_minimized_flag()` em `cli/dispatch.py`, antes de `is_cli_invocation()`), o que faz em
  `ui/application.py` (`VpnApp(minimized=...)`, pula `show_all()`), e que não é persistida
  (FR-007).

---

## Dependencies & Execution Order

- **Setup (Phase 1)**: nenhuma dependência — não há tarefas de fato.
- **Foundational (Phase 2)**: depende do Setup (trivial); bloqueia todas as user stories.
- **User Stories (Phase 3, Phase 4)**: dependem de Foundational completo. US1 (P1) é o MVP e pode
  ser entregue e validado sozinha. US2 (P2) depende logicamente de US1 existir (é uma verificação
  de não-regressão sobre o mesmo código alterado por US1), mas seus testes (T009) podem ser
  escritos em paralelo a US1 por tocarem arquivos diferentes dos de implementação de US1.
- **Polish (Phase 5)**: depende de todas as user stories completas.

```
Phase 1 (Setup) → Phase 2 (Foundational) → Phase 3 (US1) → Phase 4 (US2) → Phase 5 (Polish)
```

## Parallel Example

Dentro da Phase 3 (US1), T004 e T005 tocam arquivos de teste diferentes e não dependem uma da
outra — podem ser feitas em paralelo. T006/T007/T008 (implementação) têm dependência sequencial
leve (mesmo arquivo `ui/application.py` em T006/T007) e devem seguir a ordem listada.

## Implementation Strategy

**MVP = User Story 1 (Phase 1 → 2 → 3)**: entrega o valor completo descrito na motivação da spec
(autostart do KDE sem abrir janela). User Story 2 (Phase 4) é uma verificação de não-regressão
sobre o mesmo diff, não uma entrega incremental de valor novo — mas deve ser concluída antes de
considerar a feature pronta, por ser condição de aceitação explícita (FR-006, SC-003).
