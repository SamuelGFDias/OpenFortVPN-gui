# Phase 0 — Research: Widget de Plasma para VPN

## §1. Versão-alvo do Plasma/QML e mecanismo de invocação da CLI

**Decision**: Plasma 6 (`X-Plasma-API-Minimum-Version: "6.0"`), QML sem números de versão nos
imports (idioma padrão dos módulos Qt6/KF6 — `import org.kde.plasma.plasmoid`, sem `2.0` etc.),
usando `PlasmoidItem` (`org.kde.plasma.plasmoid`) como raiz do `main.qml`, e o `DataSource` do
motor `"executable"` exposto pelo QML module `org.kde.plasma.plasma5support` para invocar
`openfortivpn-gui status/connect/disconnect` como processo externo, sem backend C++/Python
auxiliar.

**Rationale**:
- O ambiente de desenvolvimento e (presumivelmente) o ambiente real de uso do autor já roda
  `plasmashell 6.7.4` (Fedora 44) — confirmado via `plasmashell --version` durante o research desta
  feature. Não há razão para mirar Plasma 5 (EOL como linha de desenvolvimento ativa da KDE desde
  2024) em um projeto pessoal iniciado em 2026.
- O nome real do QML module instalado neste sistema é `org.kde.plasma.plasma5support`
  (confirmado em `/usr/lib64/qt6/qml/org/kde/plasma/plasma5support/qmldir`) — **não**
  `org.kde.plasma5support` como um chute ingênuo sugeriria. `plasma5support` é o nome do
  *framework* (sucessor do `Plasma::DataEngine` do KF5 `plasma-framework`), portado para KF6/Qt6
  sob o namespace `org.kde.plasma.*` como os demais módulos QML de Plasma 6 (`org.kde.plasma.core`,
  `org.kde.plasma.plasmoid` etc., todos confirmados no mesmo diretório de instalação).
- O `DataSource` do engine `"executable"` é a forma idiomática documentada pela KDE para plasmoids
  QML puro invocarem comandos de shell e lerem `stdout`/`stderr`/exit code de forma assíncrona e
  declarativa, sem travar a `plasmashell` (thread única de QML) — API estável desde Plasma 5,
  preservada por compatibilidade no `plasma5support` de Plasma 6 exatamente para esse caso de uso
  (plasmoids que shelam para uma ferramenta de linha de comando existente, como é o caso aqui:
  `openfortivpn-gui status/connect/disconnect`).
- Alternativa descartada — backend C++/QML plugin dedicado: adicionaria um passo de compilação
  (CMake) ao pacote, violando o espírito do Princípio VI da constitution do projeto ("Sem Build
  Step") aplicado por analogia ao novo componente — o projeto inteiro (incluindo esta feature) é
  deliberadamente "sem build step", só arquivos interpretados/declarativos.
- Alternativa descartada — Python QML plugin (PySide6): o sistema tem PySide6 instalado (usado só
  para o binário `qmllint`, ver §5), mas registrar um plugin QML em Python exigiria embutir um
  processo Python adicional rodando dentro do `plasmashell`, acoplamento desnecessário quando o
  `DataSource` "executable" já resolve o problema (rodar `openfortivpn-gui` como processo externo)
  sem nenhuma dependência nova.

**API do `DataSource` "executable" usada nesta feature** (documentada há anos pela KDE, estável
entre Plasma 5 e 6 — o widget não introduz nada além do padrão já conhecido):

```qml
import org.kde.plasma.plasma5support as Plasma5Support

Plasma5Support.DataSource {
    id: executable
    engine: "executable"
    connectedSources: []
    onNewData: (sourceName, data) => {
        exited(sourceName, data["exit code"], data["stdout"], data["stderr"])
        disconnectSource(sourceName)   // permite reexecutar o mesmo comando depois
    }
    signal exited(string sourceName, int exitCode, string stdout, string stderr)
    function exec(cmd) {
        connectSource(cmd)
    }
}
```

`connectSource(cmd)` inicia o processo (`cmd` interpretado por shell); `disconnectSource(cmd)`
antes do processo terminar mata o processo em execução — usado aqui como mecanismo de timeout
(§3).

## §2. Estrutura de diretórios do pacote plasmoid

**Decision**: novo diretório `plasma-widget/package/` na raiz do repositório, seguindo a
convenção padrão de pacote de plasmoid (`KPackageStructure: "Plasma/Applet"`), confirmada contra
pacotes reais já instalados no sistema (`/usr/share/plasma/plasmoids/org.kde.plasma.vault/`):

```text
plasma-widget/
└── package/
    ├── metadata.json                    # KPlugin.Id = local.openfortivpn.gui.widget
    └── contents/
        ├── ui/
        │   ├── main.qml                 # PlasmoidItem raiz — estado, polling, DataSource
        │   ├── PowerButtonVisual.qml    # visual do botão (ícone + 4 estados), reusado por
        │   │                            # compact e full representation
        │   └── configGeneral.qml        # painel de configurações (perfil fixo | padrão atual)
        └── config/
            ├── main.xml                 # esquema KConfigXT: UseDefaultProfile, FixedProfile
            └── config.qml               # declara a única página de config (Geral)
```

**Rationale**:
- `plasma-widget/` na raiz (não dentro de `ui/`, `services/` etc.) porque é um componente
  totalmente separado da aplicação GTK — roda em processo próprio, dentro do `plasmashell`, nunca
  importado pelo código Python do projeto. Mantê-lo fora das pastas Python evita qualquer confusão
  de que faça parte da árvore de import da aplicação principal.
- `package/` como subdiretório (em vez de `metadata.json` direto em `plasma-widget/`) é a
  convenção que o próprio `kpackagetool6 --install <path>` espera: `<path>` deve apontar para o
  diretório que *contém* `metadata.json` e `contents/`, então isolar isso em `package/` deixa claro
  qual caminho passar ao instalar, sem confundir com possíveis arquivos de documentação/tooling que
  venham a existir em `plasma-widget/` no futuro (ex.: um script de instalação auxiliar).
- `PowerButtonVisual.qml` como componente próprio (em vez de duplicar o QML do botão dentro de
  `compactRepresentation` e de `fullRepresentation` em `main.qml`) porque o widget precisa
  funcionar tanto fixado no painel (`compactRepresentation`, ícone pequeno) quanto na área de
  trabalho (`fullRepresentation`, mostrado diretamente, redimensionável) — ver §4 da spec
  ("fixável no painel ou na área de trabalho"), e ambos os contextos mostram o mesmo botão único,
  sem nenhuma diferença de comportamento entre eles.
- `config.qml` + `configGeneral.qml` (dois arquivos) em vez de um `config.qml` único: é a
  convenção padrão de pacotes de plasmoid da KDE (`config.qml` só declara a lista de páginas via
  `ConfigModel`/`ConfigCategory`; a página em si vive em `configGeneral.qml` — nome convencional
  para "a aba principal e única de configurações", usado por dezenas de plasmoids oficiais).

**`X-KDE-PluginInfo-Name` / `Id`**: `local.openfortivpn.gui.widget` — domínio reverso coerente com
o `application_id="local.openfortivpn.gui"` já fixado em `ui/application.py` (ver AGENTS.md,
seção "Decisões relevantes"), com o sufixo `.widget` identificando este como o plasmoid
companheiro da mesma aplicação, não a aplicação em si.

## §3. Polling e timeouts

**Decision**:

| Constante | Valor | Onde vive |
|---|---|---|
| `statusPollIntervalMs` | 4000 (4s) | `Timer` em `main.qml`, ativo sempre exceto durante `connecting` |
| `statusTimeoutMs` | 5000 (5s) | timeout de watchdog para `status --json` |
| `connectTimeoutMs` | 25000 (25s) | timeout de watchdog para `connect <perfil> --json --timeout 20` |
| `disconnectTimeoutMs` | 10000 (10s) | timeout de watchdog para `disconnect --json` |

**Rationale**:
- `status --json` é síncrono e sem *side effect* (contrato: sempre exit 0, sem polling interno —
  ver `contracts/cli-commands.md` da feature 001), então uma resposta lenta é sempre anômala
  (processo Python frio, disco lento, sistema sob carga) — 5s é generoso para esse caso sem deixar
  o widget preso por muito tempo caso a CLI trave de verdade.
- 4s de intervalo de polling é o meio-termo entre "poucos segundos" (SC-002 da spec) e não gerar um
  processo `openfortivpn-gui status` novo a cada 1s indefinidamente enquanto o widget existe no
  painel — mesma ordem de grandeza usada por outros applets de monitoramento leve do próprio Plasma
  (ex.: applets de rede/bateria tipicamente atualizam na casa de poucos segundos, não a cada
  segundo).
- `connect <perfil>` **já bloqueia internamente** até 20s por padrão (`DEFAULT_CONNECT_TIMEOUT` em
  `cli/commands.py`, feature 001) fazendo polling de `controller.tick()` a cada 1s antes de
  retornar `connect_timeout` como `ErrorPayload` — ou seja, mesmo numa falha de timeout a CLI
  sempre termina e imprime JSON válido dentro de ~20s. O widget passa explicitamente
  `--timeout 20` na invocação (em vez de confiar no default da CLI) para não ficar refém de uma
  mudança futura no valor default de `cli/commands.py` sem que o widget saiba — e usa
  `connectTimeoutMs = 25000` (5s de margem sobre os 20s já esperados) como watchdog de segurança
  no lado do widget, cobrindo apenas o caso realmente anômalo de o processo não retornar
  *nem mesmo* dentro do que a própria CLI já garante.
- `disconnect --json` não faz polling interno (`disconnect_command` em `cli/commands.py` é
  imediato: valida estado, chama `stop_connection()` e retorna) — 10s é uma margem de segurança
  generosa para I/O de processo (`sudo -n kill`), não uma expectativa real de demora.
- Enquanto uma invocação de `connect`/`disconnect` está em andamento (estado "conectando"), o
  `Timer` de polling periódico de `status` é pausado — evita rodar dois processos
  `openfortivpn-gui` concorrentes sem necessidade (o resultado da própria invocação de
  `connect`/`disconnect` já traz o `StatusPayload` atualizado ao concluir) e evita qualquer
  ambiguidade sobre qual resposta deve “vencer” caso status e connect retornem quase ao mesmo
  tempo.
- Timeout de watchdog é implementado matando o processo via `executable.disconnectSource(cmd)`
  antes que ele termine sozinho (comportamento documentado do engine `"executable"": desconectar
  uma fonte cujo processo ainda não terminou o mata) — nenhuma dependência nova, só o mecanismo já
  descrito em §1.

## §4. Resolução do executável `openfortivpn-gui`

**Decision**: assumir que `openfortivpn-gui` está no `PATH` do usuário (mesma премissa das
Assumptions da spec) e invocá-lo pelo nome simples (`"openfortivpn-gui status --json"`), sem
caminho absoluto embutido no QML.

**Rationale**: a spec já declara essa suposição fora de escopo para resolução alternativa
("a instalação/descoberta do executável está fora do escopo desta especificação"); o
`DataSource` "executable" do Plasma resolve o comando através do `$PATH` do processo
`plasmashell`, que herda o ambiente da sessão gráfica do usuário — o mesmo `$PATH` onde o
usuário já instala `openfortivpn-gui` via symlink em `~/.local/bin/` (ver AGENTS.md). Não há
tentativa de localizar o binário por caminhos alternativos (`/usr/local/bin`, `~/.local/bin`
hardcoded etc.) — se o `$PATH` da sessão gráfica não contiver o diretório do symlink por algum
motivo de configuração do usuário, o sintoma observável é um erro de "comando não encontrado" no
`stderr`/exit code não-zero da primeira invocação, tratado exatamente pelo mesmo caminho de erro
genérico de "falha ao invocar a CLI" (FR-015) — não é um caso especial a mais para o widget
diferenciar.

## §5. Ferramentas de validação disponíveis no ambiente

**Decision (achado de research, não uma escolha de arquitetura)**: `qmllint` (binário real) não
está disponível neste ambiente — só existe um link simbólico quebrado
(`/usr/lib/python3.14/site-packages/PySide6/qmllint` → `/usr/lib64/qt6/bin/qmllint`, alvo
inexistente) e um plugin `libquicklintplugin.so`/`libqdslintplugin.so` sem um executável CLI que os
carregue. `kpackagetool6` **está** disponível (`/usr/bin/kpackagetool6`, pacote
`kf6-kpackage-6.29.0`), assim como uma sessão `plasmashell 6.7.4` real — mas instalar o pacote via
`kpackagetool6 --install` escreveria em `~/.local/share/plasma/plasmoids/` do usuário real desta
máquina, fora dos caminhos autorizados para esta tarefa (`plasma-widget/**` e
`specs/003-kde-plasma-widget/**`); por isso a instalação/validação ao vivo não foi executada por
este processo — fica documentada como passo manual em `quickstart.md`, a ser feito pelo próprio
usuário. A validação nesta feature ficou limitada a: (a) todo JSON/XML do pacote é sintaticamente
válido (`python3 -m json.tool`, `xmllint --noout` ou equivalente); (b) inspeção manual do QML
contra a documentação/exemplos reais de plasmoids já instalados no sistema (ex.:
`org.kde.plasma.vault`, usado como referência de imports e estrutura de `metadata.json` real desta
versão de Plasma); (c) `kpackagetool6 --type Plasma/Applet --hash <caminho absoluto>` — validação
estrutural somente leitura (gera um SHA1 do conteúdo do pacote sem instalar nada; não escreve em
disco fora do próprio pacote) rodada com sucesso contra
`plasma-widget/package` (SHA1 `7e658c8ef96edf51298dcd29ac65283484e27ad1`). Nota: esse comando exige
caminho **absoluto** — com caminho relativo ele falha (exit code 9) mesmo com a estrutura do
pacote correta, comportamento confirmado comparando com o mesmo comando contra um plasmoid real já
instalado (`org.kde.plasma.vault`).
