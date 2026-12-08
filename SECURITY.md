# Segurança

## Como relatar uma vulnerabilidade

Não abra uma issue pública. Use o relato privado do GitHub:
**Security → Report a vulnerability** neste repositório. Descreva o problema, como reproduzir e
o impacto. A resposta inicial vem em até 7 dias.

Recebem correções a versão mais recente e a `main`.

## Modelo de ameaça

O app controla uma VPN, então parte dele precisa de privilégios de administrador. O que cada
plataforma confia:

### Linux

O app executa `sudo -n openfortivpn -c <perfil>`, `sudo -n kill` e `sudo -n pkill -x openfortivpn`.
A regra do sudoers que permite isso sem senha **equivale a dar acesso de root à sua conta**: o
`openfortivpn` aceita opções de configuração que executam programas (ex.: `pppd-plugin`) e o
`kill` atinge qualquer processo. Use apenas em um computador pessoal, para o seu próprio
usuário.

Os perfis guardam a senha em texto puro (modo `0600`), no mesmo formato do `openfortivpn`.

### Windows

- A autenticação roda **sem** elevação; a senha fica no Gerenciador de Credenciais e nunca chega
  ao componente elevado.
- O componente elevado (`windows/vpn-helper.ps1`, executado por uma tarefa agendada) fica em
  `Program Files`, só conecta a servidores registrados na instalação, com o pin do certificado
  registrado ali, e valida o formato de tudo o que recebe.
- Os binários do OpenConnect são conferidos, arquivo por arquivo, contra
  `windows/openconnect-v9.21.sha256` antes de ir para `Program Files`.
- Risco aceito: qualquer programa da sua conta pode acionar a tarefa e conectar ou desconectar
  a VPN para um servidor já registrado (conectar exige um cookie de sessão válido). Como em todo
  atalho elevado por tarefa agendada, o UAC não é uma barreira forte.

Detalhes em [`specs/004-windows-tray/plan.md`](specs/004-windows-tray/plan.md).

### Instaladores de uma linha

`irm … | iex` e `curl … | sh` executam um script baixado da internet. Os scripts de cada release
têm os hashes dos arquivos que baixam embutidos, mas se preferir, baixe o script, leia e só
então execute — o README mostra como.
