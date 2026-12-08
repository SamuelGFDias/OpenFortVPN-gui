"""Leitura e fingerprints do certificado TLS do servidor VPN.

Há dois formatos de fingerprint em jogo, e eles **não são comparáveis entre si**:

- `trusted-cert` (formato do openfortivpn, usado nos perfis `.conf`): SHA-256 do certificado
  inteiro, em hexadecimal.
- `pin-sha256:` (formato do OpenConnect): SHA-256 apenas da chave pública
  (SubjectPublicKeyInfo), em base64.

Os dois são derivados aqui do mesmo certificado, para que o perfil continue no formato do
openfortivpn e o OpenConnect receba o pin correspondente.
"""

import base64
import hashlib
import socket
import ssl

_SEQUENCE = 0x30
_VERSION_TAG = 0xA0


def fetch_certificate(host: str, port: int, timeout: float = 10.0) -> bytes:
    """Devolve o certificado (DER) apresentado pelo servidor, sem validá-lo.

    Não envia nenhuma credencial; quem chama decide se confia no que recebeu.
    """
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    with socket.create_connection((host, port), timeout=timeout) as sock:
        with context.wrap_socket(sock, server_hostname=host) as tls:
            der = tls.getpeercert(binary_form=True)
    if not der:
        raise OSError("o servidor não apresentou certificado")
    return der


def certificate_sha256(der: bytes) -> str:
    return hashlib.sha256(der).hexdigest()


def normalize_trusted_cert(value: str) -> str:
    return value.replace(":", "").strip().lower()


def public_key_pin(der: bytes) -> str:
    digest = hashlib.sha256(_subject_public_key_info(der)).digest()
    return "pin-sha256:" + base64.b64encode(digest).decode("ascii")


def _read_element(data: bytes, offset: int) -> tuple[int, int, int]:
    """Lê um elemento DER. Devolve (tag, início do conteúdo, fim do elemento)."""
    if offset + 2 > len(data):
        raise ValueError("certificado truncado")
    tag = data[offset]
    length = data[offset + 1]
    content = offset + 2
    if length & 0x80:
        size = length & 0x7F
        if size == 0 or content + size > len(data):
            raise ValueError("tamanho DER inválido")
        length = int.from_bytes(data[content : content + size], "big")
        content += size
    end = content + length
    if end > len(data):
        raise ValueError("certificado truncado")
    return tag, content, end


def _subject_public_key_info(der: bytes) -> bytes:
    # Certificate ::= SEQUENCE { tbsCertificate, ... }
    # tbsCertificate ::= SEQUENCE { [0] version OPTIONAL, serialNumber, signature, issuer,
    #                               validity, subject, subjectPublicKeyInfo, ... }
    tag, content, _ = _read_element(der, 0)
    if tag != _SEQUENCE:
        raise ValueError("não é um certificado DER")
    tag, offset, _ = _read_element(der, content)
    if tag != _SEQUENCE:
        raise ValueError("não é um certificado DER")

    tag, _, end = _read_element(der, offset)
    if tag == _VERSION_TAG:
        offset = end
    for _field in ("serialNumber", "signature", "issuer", "validity", "subject"):
        _, _, offset = _read_element(der, offset)

    tag, _, end = _read_element(der, offset)
    if tag != _SEQUENCE:
        raise ValueError("chave pública não encontrada no certificado")
    return der[offset:end]
