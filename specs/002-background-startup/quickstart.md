# Quickstart: Validação da Inicialização em Segundo Plano

Pré-requisito: dependências instaladas (`requirements.txt` + `requirements/dev.txt`), ambiente
gráfico disponível (display X11/Wayland com suporte a `Gtk.Application`/AppIndicator3) para os
cenários manuais abaixo. Os testes automatizados (passo 0) não exigem display.

## 0. Testes automatizados (parsing e decisão, sem display)

```bash
python3 -m pytest tests/test_cli_dispatch.py -v
```

**Esperado**: todos os testes passam, incluindo os novos casos cobrindo
`extract_minimized_flag()` (presença/ausência da flag, em qualquer posição de `argv`, combinada ou
não com os subcomandos `status`/`connect`/`disconnect`).

## 1. Início normal — sem regressão (US2 / FR-006)

```bash
./openfortivpn-gui
```

**Esperado**: janela principal aparece imediatamente na tela, como antes desta feature (SC-003).
Fechar com Ctrl+C ou pelo botão de fechar (a janela minimiza para o tray, comportamento já
existente).

## 2. Início minimizado (US1 / FR-001, FR-002, FR-004)

```bash
./openfortivpn-gui --minimized
```

**Esperado**:
- Nenhuma janela principal aparece na tela (SC-001).
- O ícone de bandeja aparece e fica ativo, com todas as ações do menu disponíveis (FR-002).
- Nenhuma VPN é conectada automaticamente — o ícone reflete "desconectado" se nenhuma sessão
  estava ativa por fora (FR-004).

## 3. Mostrar a janela a partir do modo minimizado (FR-005 / SC-002)

Com o processo do passo 2 ainda rodando, clicar em "Mostrar" no menu de bandeja.

**Esperado**: a janela principal aparece, com o mesmo conteúdo/comportamento que teria se o app
tivesse sido iniciado sem a flag (perfis, estado de conexão, histórico).

## 4. `--minimized` combinado com subcomando de CLI (edge case / FR-008)

```bash
./openfortivpn-gui status --minimized
./openfortivpn-gui status --minimized --json
```

**Esperado**: comportamento idêntico a `./openfortivpn-gui status` / `./openfortivpn-gui status
--json` — nenhuma interface gráfica é aberta, nenhum erro de "argumento não reconhecido" (exit
code 2), a flag não tem efeito perceptível nesse contexto.

## 5. Reattach com `--minimized` (edge case)

Com uma VPN já conectada por fora (ex.: sessão iniciada anteriormente e ainda ativa), iniciar:

```bash
./openfortivpn-gui --minimized
```

**Esperado**: nenhuma janela aparece, mas o ícone de bandeja reflete "conectado" corretamente
(mesmo mecanismo de reattach usado quando a janela está visível) — SC-004.

## Smoke test visual (opcional)

`dev/render_smoke.sh` renderiza a janela principal via Xvfb para inspeção de CSS/layout — não é
aplicável a este cenário (o objetivo do modo minimizado é justamente a janela não aparecer), então
não requer alteração para esta feature.
