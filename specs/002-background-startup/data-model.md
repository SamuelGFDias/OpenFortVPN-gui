# Phase 1 Data Model: Inicialização em Segundo Plano

Esta feature não introduz nenhuma entidade persistida nem estrutura de dados nova em
`core/models/` — FR-007 exige explicitamente que o modo de inicialização não seja persistido. O
único "dado" novo é um valor efêmero, existente apenas durante a vida do processo.

## Modo de inicialização (`minimized: bool`)

| Campo | Tipo | Origem | Vida útil |
|---|---|---|---|
| `minimized` | `bool` | Presença da flag `--minimized` em `sys.argv[1:]`, extraída por `cli.dispatch.extract_minimized_flag()` | Único processo/invocação — nunca lido de nem escrito em disco |

**Valores possíveis**:
- `False` (padrão/ausência da flag): comportamento atual, janela principal exibida imediatamente
  ao ativar a aplicação (`VpnApp.do_activate()` chama `self.win.show_all()`).
- `True` (flag presente): `VpnApp` inicia sem exibir a janela principal — janela construída
  normalmente, mas `show_all()` não é chamado; tray ativo e funcional; estado da VPN refletido no
  tray como em qualquer outra inicialização (`controller.initialize()` + `_render()` continuam
  incondicionais).

**Transições**: nenhuma transição de estado formal — é um valor fixo determinado uma única vez, na
inicialização do processo (`VpnApp.__init__`), sem mutação posterior. A janela pode ser mostrada
depois via `show_win()` (ação do usuário no tray), mas isso não altera o valor de `minimized` —
apenas chama `self.win.present()`, exatamente como já acontece hoje quando o usuário reabre a
janela após fechá-la (`on_delete()` → `self.win.hide()` → tray "Mostrar" → `present()`).

**Validação**: nenhuma — é um booleano de presença/ausência (`action="store_true"`, mesmo padrão
de `--json` em `cli/dispatch.build_parser()`), sem valor associado, sem estado inválido possível.

**Relação com entidades existentes**: nenhuma. Não afeta `ConnectionState`, `ConnectionSession`,
`HistoryRecord`, `ConnectOutcome` nem `ControllerEvent` — o `VpnController` e toda a camada abaixo
de `ui/` são inteiramente alheios a este valor (Princípio I da constitution).
