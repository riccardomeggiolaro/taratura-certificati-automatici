"""Firma digitale PAdES (PDF Advanced Electronic Signature) con certificato PKCS#12."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Protocol

from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
from pyhanko.sign import fields, signers


class PdfSigner(Protocol):
    def sign(self, pdf: bytes, *, reason: str, location: str, signer_name: str) -> bytes: ...


class Pkcs12PadesSigner:
    """Firma PAdES-B-B. Per PAdES-B-T/LTA configurare una TSA (``timestamper``) — vedi docs/08."""

    def __init__(self, p12_path: Path, password: str | None, timestamp_url: str | None = None) -> None:
        self._signer = signers.SimpleSigner.load_pkcs12(
            pfx_file=str(p12_path), passphrase=password.encode() if password else None
        )
        if self._signer is None:
            raise ValueError(f"Impossibile caricare il certificato di firma {p12_path}")
        self._timestamper = None
        if timestamp_url:
            from pyhanko.sign.timestamps import HTTPTimeStamper

            self._timestamper = HTTPTimeStamper(timestamp_url)

    def sign(self, pdf: bytes, *, reason: str, location: str, signer_name: str) -> bytes:
        writer = IncrementalPdfFileWriter(BytesIO(pdf))
        meta = signers.PdfSignatureMetadata(
            field_name="FirmaLaboratorio",
            reason=reason,
            location=location,
            name=signer_name,
            subfilter=fields.SigSeedSubFilter.PADES,
            md_algorithm="sha256",
        )
        out = signers.sign_pdf(writer, meta, signer=self._signer, timestamper=self._timestamper)
        return out.getvalue()
