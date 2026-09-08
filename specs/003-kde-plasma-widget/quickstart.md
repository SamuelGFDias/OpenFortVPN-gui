# Quickstart — Widget de Plasma para VPN

Guia de validação manual do plasmoid `local.openfortivpn.gui.widget`
(`plasma-widget/package/`). Não há suíte automatizada para este componente (ver `plan.md` —
Testing) — esta é a forma real de confirmar que o widget funciona, no seu próprio KDE Plasma.

## Pré-requisitos

- KDE Plasma 6 rodando (`plasmashell --version` ≥ 6.0). Testado nesta feature contra
  `plasmashell 6.7.4` (Fedora 44).
- `openfortivpn-gui` já instalado e no `PATH` da sua sessão gráfica (o mesmo symlink em
  `~/.local/bin/openfortivpn-gui` já usado pela GUI/tray — confirme com `which openfortivpn-gui`
  num terminal da própria sessão Plasma, não só num terminal separado, já que `$PATH` pode diferir
  entre sessão gráfica e shell de login).
- Ao menos um perfil de VPN configurado (`openfortivpn-gui status --json` deve listar algo em
  `profiles`) para exercitar os cenários de sucesso; teste também sem nenhum perfil para o estado
  de erro correspondente (Edge Cases da spec).

## 1. Validação estática (sem instalar no Plasma)

Rodar a partir da raiz do repositório:

```bash
python3 -m json.tool plasma-widget/package/metadata.json > /dev/null && echo "metadata.json OK"
xmllint --noout plasma-widget/package/contents/config/main.xml && echo "main.xml OK"
```

Se `qmllint` estiver disponível no seu sistema (não estava no ambiente onde esta feature foi
desenvolvida — ver `research.md` §5):

```bash
qmllint plasma-widget/package/contents/ui/*.qml
```

## 2. Instalar o plasmoid localmente

```bash
kpackagetool6 --type Plasma/Applet --install plasma-widget/package
```

Para atualizar depois de editar os arquivos (não precisa remover antes):

```bash
kpackagetool6 --type Plasma/Applet --upgrade plasma-widget/package
```

Para remover:

```bash
kpackagetool6 --type Plasma/Applet --remove local.openfortivpn.gui.widget
```

Alternativa para iteração rápida sem reinstalar a cada mudança, rodando o plasmoid isolado numa
janela própria (fora do painel/desktop real) — útil durante desenvolvimento, mas note que
`plasmoidviewer` não simula 100% o comportamento de estar fixado no painel (ex.: diferença entre
`compactRepresentation`/`fullRepresentation`):

```bash
plasmoidviewer --applet plasma-widget/package
```

(`plasmoidviewer` não estava disponível no ambiente onde esta feature foi desenvolvida — se não
existir no seu sistema, ele normalmente vem no pacote `plasma5support`/`plasma-sdk` ou equivalente
da sua distribuição.)

## 3. Adicionar o widget ao painel ou à área de trabalho

1. Clique direito no painel → "Adicionar widgets…" (ou clique direito na área de trabalho →
   "Adicionar widgets…").
2. Procure por "openfortivpn-gui" (nome definido em `metadata.json`).
3. Arraste para o painel (ícone pequeno, `compactRepresentation`) **ou** para a área de trabalho
   (ícone redimensionável, `fullRepresentation`) — teste os dois locais, já que a spec exige
   suporte a ambos.

## 4. Roteiro de validação funcional (cobre as User Stories da spec)

### US1 — perfil padrão, sem configuração manual (P1)

1. Com o widget recém-adicionado (sem abrir suas configurações) e nenhuma VPN conectada, clique
   no botão.
2. **Esperado**: botão muda para o estado "conectando" imediatamente.
3. **Esperado**: ao concluir, botão mostra "conectado"; abra a janela principal ou o menu de
   bandeja e confirme que ambos também mostram "conectado" para o mesmo perfil.
4. Clique de novo no widget.
5. **Esperado**: desconecta, volta a "desconectado" em todos os lugares (widget, tray, janela).
6. Conecte pela **janela principal** (não pelo widget) e observe o widget nos ~4s seguintes.
7. **Esperado**: widget reflete "conectado" sem qualquer clique nele (FR-004/SC-002).

### US2 — perfil fixo (P2)

1. Abra as configurações do widget (clique direito → "Configurar…").
2. Selecione "Perfil específico", escolha um perfil pela lista (deve listar os mesmos perfis de
   `openfortivpn-gui status --json`), salve.
3. Troque o "perfil padrão" da aplicação principal pelo tray ou pela janela para um perfil
   diferente do escolhido no widget.
4. Clique no widget para conectar.
5. **Esperado**: conecta ao perfil configurado no widget, não ao novo perfil padrão da aplicação
   (FR-012).
6. Feche e reabra as configurações do widget.
7. **Esperado**: "Perfil específico" continua selecionado, com o mesmo nome de perfil (FR-008,
   Acceptance Scenario 3 da US2).

### US3 — voltar para "perfil padrão atual" (P3)

1. Com o widget ainda configurado com perfil fixo (passo anterior), reabra as configurações,
   selecione "Usar o perfil padrão atual", salve.
2. Troque o perfil padrão da aplicação pelo tray/janela.
3. Clique no widget.
4. **Esperado**: conecta ao perfil padrão atual (o novo, não o antigo fixo) — confirma que não
   sobrou nenhum nome em cache (FR-010).

### Estados de erro (Edge Cases / FR-013 a FR-016)

- **Perfil fixo removido/renomeado**: configure um perfil fixo, depois renomeie ou apague o
  arquivo `.conf` correspondente (ou edite o nome pela janela, se aplicável) sem reconfigurar o
  widget. Clique no widget. **Esperado**: estado de erro, sem disparar `connect` (confirme
  observando `pgrep openfortivpn` ou o log da app — não deve subir nenhum processo novo); tooltip
  indica perfil não encontrado.
- **Nenhum perfil no sistema**: remova/mova temporariamente todos os `.conf` de
  `/etc/openfortivpn/` e `~/.config/openfortivpn-gui/profiles/` (ou teste numa instalação limpa).
  **Esperado**: widget entra e permanece em estado de erro, nunca tenta conectar (FR-014).
  Restaure os perfis depois.
- **CLI lenta/travada**: renomeie temporariamente o executável `openfortivpn-gui` do `PATH` (ou
  aponte um `PATH` sem ele só para a sessão de teste) e clique no widget. **Esperado**: após o
  timeout de watchdog (25s para `connect`, ver `research.md` §3), o widget cai em estado de erro
  em vez de ficar preso em "conectando" indefinidamente (FR-015). Restaure o `PATH`/binário depois
  e confirme que o próximo poll periódico (até 4s) tira o widget do erro sozinho.
- **Recuperação por novo clique**: a partir de qualquer estado de erro acima já corrigido (perfil
  restaurado, `PATH` restaurado), clique no widget novamente. **Esperado**: comporta-se como se
  estivesse "desconectado", tentando conectar de novo, sem exigir reabrir configurações (FR-016).

### Tooltip (FR-017)

Passe o mouse sobre o botão em cada um dos 4 estados e confirme que o texto exibido é PT-BR e
condizente com o estado atual (ver tabela de `contracts/plasmoid-cli-contract.md` para o texto
esperado em cada causa de erro).

## 5. Desinstalar ao final dos testes (opcional)

```bash
kpackagetool6 --type Plasma/Applet --remove local.openfortivpn.gui.widget
```

Remover o widget do painel/desktop primeiro (clique direito → "Remover") evita que o
`plasmashell` fique referenciando um plugin desinstalado até o próximo reinício.
