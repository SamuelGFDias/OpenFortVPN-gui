# Phase 0 Research: Inicialização em Segundo Plano

Nenhum item da spec ficou marcado como `NEEDS CLARIFICATION` — a única clarificação necessária
(nome exato da flag) já foi resolvida na seção "Clarifications" do `spec.md` (`--minimized`). Os
itens abaixo documentam as decisões de implementação que o plano precisa fixar antes do desenho
(Phase 1), por não terem uma resposta única óbvia a partir da spec sozinha.

## 1. Onde extrair `--minimized` de `argv`

**Decision**: Extrair `--minimized` de `argv` num passo dedicado, dentro de `cli/dispatch.py`
(função `extract_minimized_flag(argv) -> tuple[bool, list[str]]`), chamado pelo entrypoint
(`openfortivpn-gui`) **antes** de `is_cli_invocation()` e antes de qualquer parse dos subcomandos
`status`/`connect`/`disconnect`. A função devolve `(True, argv_sem_a_flag)` se `--minimized`
estiver presente em qualquer posição de `argv`, ou `(False, argv)` inalterado caso contrário.

**Rationale**: FR-008 exige que `--minimized` combinado com um subcomando existente (`status
--minimized`, por exemplo) não gere erro nem mude o comportamento do subcomando. Os subparsers de
`status`/`connect`/`disconnect` (`cli/dispatch.build_parser()`) não declaram `--minimized` como
argumento válido — se a flag chegasse até `argparse.parse_args()` dentro do fluxo desses
subcomandos, resultaria em exit code 2 ("argumento não reconhecido"), violando FR-008. Removendo
a flag de `argv` num passo anterior e comum a ambos os modos (CLI e GUI), nem `is_cli_invocation()`
nem `build_parser()` nunca a veem — o subcomando roda exatamente como rodaria sem a flag.

**Alternatives considered**:
- Declarar `--minimized` em cada subparser (`status`, `connect`, `disconnect`) e também num parser
  de nível GUI: rejeitado por duplicar a declaração em 3+ lugares e por exigir um "parser" de modo
  GUI que hoje não existe (o modo GUI não passa por `argparse` nenhum — só `VpnApp().run(None)`).
- Deixar `--minimized` fora de `argv` só quando `is_cli_invocation()` for `False` (checagem
  condicional): rejeitado porque `is_cli_invocation()` decide justamente olhando `argv[0]` — com
  `--minimized` na frente (`openfortivpn-gui --minimized status`), a ordem im-portaria de forma não
  intuitiva; extrair a flag primeiro, de forma independente de posição, evita esse acoplamento de
  ordem.

## 2. Como `VpnApp` recebe a decisão de iniciar minimizada

**Decision**: `VpnApp.__init__` ganha um parâmetro `minimized: bool = False`, armazenado em
`self._minimized`. Em `do_activate()`, a chamada `self.win.show_all()` (hoje incondicional) passa a
ser `if not self._minimized: self.win.show_all()`. O restante de `do_activate()` (construção da
janela, do stack, do tray, `controller.initialize()`, `_render()`, `GLib.timeout_add_seconds`)
permanece idêntico e incondicional — a janela é sempre *construída* (só não é *mostrada*), para que
`self.win.present()` (chamado por `show_win()`, cabeado ao item "Mostrar" do tray) funcione
normalmente a qualquer momento depois, sem lógica adicional de criação tardia.

**Rationale**: é a menor mudança possível em `do_activate()` — não introduz um segundo caminho de
inicialização, só condiciona a única chamada que efetivamente desenha a janela na tela
(`show_all()`). `Gtk.ApplicationWindow` sem `show_all()`/`show()` simplesmente não é mapeada pelo
window manager (fica "oculta"), o que já é o comportamento usado por `on_delete()`
(`self.win.hide()`) para o botão de fechar — `present()` depois reverte isso normalmente, como já
acontece hoje ao reabrir a janela pelo tray após fechá-la.

**Alternatives considered**:
- Não construir a janela/stack até o primeiro `show_win()`: rejeitado por exigir mover toda a
  construção de widgets de `do_activate()` para um método separado, aumentando a complexidade da
  mudança sem necessidade — a spec não exige lazy-init, só janela não visível.
- Guardar `minimized` como atributo de classe/global: rejeitado — `VpnApp` já é instanciada uma vez
  por processo (`app = VpnApp(); app.run(None)`), passar pelo construtor é suficiente e mais
  explícito para teste.

## 3. Testabilidade sem GTK real

**Decision**: cobrir via `pytest` apenas (a) `extract_minimized_flag()` em `cli/dispatch.py` —
puro, sem GTK — e (b) o efeito da flag `minimized` sobre a *decisão* de chamar `show_all()`,
extraindo essa decisão para um método/propriedade simples e testável de `VpnApp`
(`_should_show_window() -> bool`, ou equivalente, testado sem instanciar um `Gtk.Application` real
quando possível) ou, alternativamente, validando via inspeção do atributo `self._minimized` logo
após `__init__` (sem chamar `do_activate()`, que exige GTK inicializado). A opção final de menor
atrito é decidida na implementação, respeitando o Princípio V (não testar GTK real).

**Rationale**: Princípio V da constitution — `ui/` não é coberta por teste automatizado que
dependa de renderização gráfica real; a validação funcional completa (janela realmente invisível
na tela) é responsabilidade do smoke test manual/CT-005 do `quickstart.md`, não de `pytest`.
