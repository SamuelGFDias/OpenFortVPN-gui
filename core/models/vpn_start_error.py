class VpnStartError(Exception):
    """Falha antes de existir um processo de túnel (ex.: autenticação recusada).

    A mensagem é exibida ao usuário, portanto deve ser escrita em português.
    """
