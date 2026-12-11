"""ClearTube's root CA, name-constrained to YouTube domains.

The proxy needs a CA that devices trust so it can rewrite YouTube responses.
A plain mitmproxy CA could sign certificates for any site. This one carries
a critical NameConstraints extension, so even if its key leaked it could only
vouch for the YouTube domains in rules.INTERCEPT_DOMAINS.
"""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from .rules import INTERCEPT_DOMAINS

# mitmproxy loads its CA (key + cert) from this file in its confdir.
MITM_CA = "mitmproxy-ca.pem"
CA_PEM = "cleartube-ca.pem"   # cert only, for devices to install
CA_DER = "cleartube-ca.crt"   # same cert, DER — what iOS/Android/Windows prefer


def ensure_ca(confdir: Path) -> Path:
    """Create the CA in confdir if it doesn't exist. Returns the cert (PEM) path."""
    confdir.mkdir(parents=True, exist_ok=True)
    if (confdir / MITM_CA).exists() and (confdir / CA_PEM).exists():
        return confdir / CA_PEM

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "ClearTube YouTube Filter"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ClearTube (local)"),
    ])
    now = dt.datetime.now(dt.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(days=1))
        .not_valid_after(now + dt.timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=False, content_commitment=False, key_encipherment=False,
                data_encipherment=False, key_agreement=False, key_cert_sign=True,
                crl_sign=True, encipher_only=False, decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.NameConstraints(
                permitted_subtrees=[x509.DNSName(d) for d in INTERCEPT_DOMAINS],
                excluded_subtrees=None,
            ),
            critical=True,
        )
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .sign(key, hashes.SHA256())
    )

    key_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    )
    cert_pem = cert.public_bytes(serialization.Encoding.PEM)

    _write_private(confdir / MITM_CA, key_pem + cert_pem)
    (confdir / CA_PEM).write_bytes(cert_pem)
    (confdir / CA_DER).write_bytes(cert.public_bytes(serialization.Encoding.DER))
    return confdir / CA_PEM


def _write_private(path: Path, data: bytes):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)


def fingerprint(confdir: Path) -> str:
    cert = x509.load_pem_x509_certificate((confdir / CA_PEM).read_bytes())
    return cert.fingerprint(hashes.SHA1()).hex().upper()
