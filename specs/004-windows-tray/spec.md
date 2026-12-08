# Botão da VPN no Windows (bandeja)

## Objetivo

Ter no Windows o mesmo botão de conectar/desconectar do widget do KDE (`003-kde-plasma-widget`).

## Requisitos

- Ícone na área de notificação com quatro estados: desconectado, conectando, conectado, erro.
- Um clique conecta ou desconecta; cliques durante a conexão são ignorados (há "Cancelar" no
  menu).
- Escolha de perfil pelo menu; os perfis usam o mesmo formato `.conf` do Linux.
- Os subcomandos `status`, `connect` e `disconnect` funcionam com o mesmo contrato JSON.
- Conectar não pede senha de administrador no dia a dia.
- A senha da VPN não fica em texto plano.
- Senha recusada nunca é reenviada automaticamente (risco de bloqueio da conta).
- A queda do túnel é percebida e notificada.
- A versão Linux continua com o mesmo comportamento.

## Fora do escopo

Janela principal, histórico na interface e criação de perfil pela interface no Windows;
token/OTP; SSO; IPv6 no endereço do servidor.
