import ssl

import pytest

from services import server_certificate

# Certificado autoassinado gerado só para este teste; os valores esperados vêm do openssl.
PEM = """-----BEGIN CERTIFICATE-----
MIIDCzCCAfOgAwIBAgIUfF04KppVRidG3oAGSfUYawDOYlMwDQYJKoZIhvcNAQEL
BQAwFTETMBEGA1UEAwwKbW9jay5sb2NhbDAeFw0yNjEyMDYwMTUyMjJaFw0yNjEy
MDgwMTUyMjJaMBUxEzARBgNVBAMMCm1vY2subG9jYWwwggEiMA0GCSqGSIb3DQEB
AQUAA4IBDwAwggEKAoIBAQCwChbEY9n5lRw/gOUVlebIckEAuO2ANoQZFKCKU+qR
MdoU76lLbN4qV30sgcXGK8RN+wUBDQcn7wcKycSbyWXkUxz9vN4W56m/f6qy4Xiw
yIobtdpvbjBF+6Ja4TL85mZywjskkCrSRlsykRTLnCqwz+pV1cFoUxZoIz3duSwu
GWZIFspM7sBEg69ugkseOrnUw2806l6RDe5RtuasbrITSWTWuISHWDyoh1pLgvrB
W05WcliYt50EvXSn20VhlYaAgJ1yX73MV6InZ6XgQ3HvUZDqo0Pkzy82EqnJAXSx
bgEVbBhebkLs3to3Vk0XZ+XnnFc+ktOIjn8OSFo7AdJ3AgMBAAGjUzBRMB0GA1Ud
DgQWBBRpo2tH/6DQPvPgsq/QlRqCveWT5DAfBgNVHSMEGDAWgBRpo2tH/6DQPvPg
sq/QlRqCveWT5DAPBgNVHRMBAf8EBTADAQH/MA0GCSqGSIb3DQEBCwUAA4IBAQAK
KdmHkS5+6XMluw9JAFRXlECMGiG4ZHXxFLASqDOaTVMrBmuzGv+03AbzxeH3k1VA
dwJEMjzxY7jtKXUN9NFSHLfM0hLTfpTBAUU6JytllRwhxo6qCVE+7hIQiS0H6cCk
oJ+f/57kA3OUCQh1M0aHrco4oJY1VORBUpnf3k81LamhwJ7xhgdZP2TTvaX1W8S8
wnWTA6cHpdC4joPbbaivXSaQWXYhvV/P34L7HR/5uTDz0g8w1JyJBZc/nhpGcD2U
In1fHSgHGZ614AVb0CQuhD41uWZ4XDobUJwbC69McJTKzECijH7DqQcSIOV85aQT
IC2AgCqNxFjMJbJ84fa5
-----END CERTIFICATE-----
"""
DER = ssl.PEM_cert_to_DER_cert(PEM)


def test_sha256_do_certificado_no_formato_trusted_cert():
    assert server_certificate.certificate_sha256(DER) == (
        "69b11a71fb7f7c4b3d4aa1787fbe1cc910c4ad2c25e0f59e4c3b5e6e93728740"
    )


def test_pin_da_chave_publica_igual_ao_do_openssl():
    assert server_certificate.public_key_pin(DER) == (
        "pin-sha256:tM77Je+3sM8+OA1dBgga3hCbfh37o+6bajP8Hkd+eWM="
    )


def test_normaliza_trusted_cert_com_dois_pontos_e_maiusculas():
    assert server_certificate.normalize_trusted_cert(" AB:CD:01 ") == "abcd01"


@pytest.mark.parametrize("data", [b"", b"\x30\x05\x01", b"lixo qualquer", DER[:100]])
def test_dados_invalidos_geram_value_error(data):
    with pytest.raises(ValueError):
        server_certificate.public_key_pin(data)
