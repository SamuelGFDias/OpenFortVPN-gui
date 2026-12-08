# Changelog

Todas as mudanças relevantes deste projeto ficam registradas aqui. O formato segue o
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto usa
[versionamento semântico](https://semver.org/lang/pt-BR/).

## [Não lançado]

## [1.0.1] - 2026-12-08

### Corrigido

- O instalador de uma linha do Windows (`irm ... | iex`) falhava na primeira linha e ignorava
  `-IniciarComWindows`: o arquivo tinha BOM e acentos, que o `irm` não decodifica. Agora ele é
  ASCII puro, e a montagem da release recusa um instalador `.ps1` que não seja.

## [1.0.0] - 2026-12-08

Primeira versão publicada.

### Adicionado

- Janela e ícone de bandeja (GTK3 + AppIndicator) para ligar e desligar túneis `openfortivpn`,
  com tempo de conexão, histórico de 7 dias e criação/edição de perfis.
- Linha de comando `status`, `connect` e `disconnect`, com saída JSON de contrato estável e
  `--version`.
- Inicialização minimizada na bandeja (`--minimized`).
- Widget para o KDE Plasma 6 com botão único de conectar/desconectar.
- Suporte a Windows: ícone na área de notificação usando o OpenConnect (protocolo `fortinet`),
  senha no Gerenciador de Credenciais e componente elevado por tarefa agendada, sem aviso de
  administrador no dia a dia.
- Instaladores de uma linha para Windows e Linux, publicados em cada release com hashes
  conferidos.

[Não lançado]: https://github.com/SamuelGFDias/OpenFortVPN-gui/compare/v1.0.1...HEAD
[1.0.1]: https://github.com/SamuelGFDias/OpenFortVPN-gui/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/SamuelGFDias/OpenFortVPN-gui/releases/tag/v1.0.0
