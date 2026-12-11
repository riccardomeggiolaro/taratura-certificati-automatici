"""Lettura righe da Excel/CSV come dizionari {intestazione: valore}."""
from __future__ import annotations

import csv
import io
from collections.abc import Iterator
from typing import Any


def read_csv(data: bytes, delimiter: str | None = None, encoding: str = "utf-8-sig") -> Iterator[dict[str, Any]]:
    text = data.decode(encoding, errors="replace")
    if delimiter is None:
        try:
            delimiter = csv.Sniffer().sniff(text[:4096], delimiters=";,\t|").delimiter
        except csv.Error:
            delimiter = ";"
    yield from csv.DictReader(io.StringIO(text), delimiter=delimiter)


def read_excel(data: bytes, sheet: str | None = None) -> Iterator[dict[str, Any]]:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    ws = wb[sheet] if sheet else wb.active
    rows = ws.iter_rows(values_only=True)
    header = [str(h).strip() if h is not None else f"col{i}" for i, h in enumerate(next(rows, []))]
    for row in rows:
        if row is None or all(v in (None, "") for v in row):
            continue
        yield dict(zip(header, row, strict=False))


def read_rows(data: bytes, filename: str, **opts: Any) -> Iterator[dict[str, Any]]:
    if filename.lower().endswith((".xlsx", ".xlsm")):
        return read_excel(data, opts.get("sheet"))
    return read_csv(data, opts.get("delimiter"), opts.get("encoding", "utf-8-sig"))


def read_workbook(data: bytes) -> dict[str, list[dict[str, Any]]]:
    """Tutti i fogli di un file Excel: {nome foglio: [righe come dizionari]}. Righe vuote escluse."""
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    out: dict[str, list[dict[str, Any]]] = {}
    for ws in wb.worksheets:
        rows = ws.iter_rows(values_only=True)
        header = [str(h).strip() if h is not None else f"col{i}" for i, h in enumerate(next(rows, []))]
        items: list[dict[str, Any]] = []
        for idx, row in enumerate(rows, start=2):
            if row is None or all(v in (None, "") for v in row):
                continue
            item = dict(zip(header, row, strict=False))
            item["__row__"] = idx
            items.append(item)
        out[ws.title.strip()] = items
    wb.close()
    return out
