#!/usr/bin/env python3
"""Universal Publication Figure Kit & Audit (zero discipline coupling, colorblind-safe, 600 DPI)."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
from typing import Any

# Okabe-Ito universal colorblind-safe palette (Nature/Science/IEEE friendly)
PALETTE_OKABE_ITO = [
    "#0072B2",  # Blue
    "#D55E00",  # Vermilion
    "#009E73",  # Bluish green
    "#CC79A7",  # Reddish purple
    "#E69F00",  # Orange
    "#56B4E9",  # Sky blue
    "#333333",  # Charcoal
]

# Standard journal physical column widths in millimeters
JOURNAL_WIDTH_MM = {
    "single": 85.0,
    "1.5col": 120.0,
    "double": 175.0,
}

MIN_PUBLICATION_DPI = 300
TARGET_PUBLICATION_DPI = 600


def mm_to_inches(mm: float) -> float:
    return float(mm) / 25.4


def figure_figsize(column: str = "single", aspect_hw: float = 0.72) -> tuple[float, float]:
    """Return (width_in, height_in) strictly matching real journal print width."""
    w_mm = JOURNAL_WIDTH_MM.get(column, JOURNAL_WIDTH_MM["single"])
    w_in = mm_to_inches(w_mm)
    return (round(w_in, 4), round(w_in * float(aspect_hw), 4))


def read_png_metadata(png_path: Path) -> dict[str, Any]:
    """Pure-stdlib PNG header parser: extract width, height, and pHYs DPI without Pillow."""
    raw = png_path.read_bytes()
    if len(raw) < 33 or raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Not a valid PNG file")
    width, height = struct.unpack(">II", raw[16:24])
    dpi_x, dpi_y = None, None
    pos = 8
    while pos + 12 <= len(raw):
        length = struct.unpack(">I", raw[pos:pos + 4])[0]
        ctype = raw[pos + 4:pos + 8]
        data = raw[pos + 8:pos + 8 + length]
        if ctype == b"pHYs" and len(data) == 9:
            ppu_x, ppu_y, unit = struct.unpack(">IIB", data)
            if unit == 1:  # pixels per meter
                dpi_x = round(ppu_x * 0.0254, 1)
                dpi_y = round(ppu_y * 0.0254, 1)
            break
        if ctype == b"IEND":
            break
        pos += 12 + length
    return {
        "width_px": width,
        "height_px": height,
        "dpi_x": dpi_x,
        "dpi_y": dpi_y,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
    }


def audit_figure_png(
    png_path: Path,
    min_dpi: float = MIN_PUBLICATION_DPI,
    ledger_path: Path | None = None,
) -> dict[str, Any]:
    """Audit a PNG figure for physical publication readiness and write/check provenance metadata."""
    issues: list[str] = []
    if not png_path.is_file():
        return {"ok": False, "path": str(png_path), "issues": ["File not found"]}
    try:
        meta = read_png_metadata(png_path)
    except ValueError as exc:
        return {"ok": False, "path": str(png_path), "issues": [str(exc)]}

    if meta["width_px"] < 900 or meta["height_px"] < 400:
        issues.append(f"Low pixel resolution: {meta['width_px']}x{meta['height_px']} (<900x400)")
    if meta["dpi_x"] is not None and meta["dpi_x"] < min_dpi:
        issues.append(f"DPI too low: {meta['dpi_x']} < {min_dpi}")
    if meta["dpi_y"] is not None and meta["dpi_y"] < min_dpi:
        issues.append(f"Vertical DPI too low: {meta['dpi_y']} < {min_dpi}")

    ledger_sha = ""
    if ledger_path and ledger_path.is_file():
        ledger_sha = hashlib.sha256(ledger_path.read_bytes()).hexdigest()

    return {
        "ok": len(issues) == 0,
        "path": png_path.as_posix(),
        "meta": meta,
        "ledger_sha256": ledger_sha,
        "issues": issues,
    }


def write_figure_sidecar(
    png_path: Path,
    column: str = "single",
    ledger_path: Path | None = None,
    key_numbers: dict[str, Any] | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Produce a deterministic JSON provenance sidecar linking figure PNG hash to ledger hash."""
    report = audit_figure_png(png_path, ledger_path=ledger_path)
    sidecar = {
        "schema": "lumen_figure_sidecar.v1",
        "figure": png_path.name,
        "column": column,
        "width_mm": JOURNAL_WIDTH_MM.get(column, 85.0),
        "qa_ok": report["ok"],
        "issues": report["issues"],
        "png_sha256": report.get("meta", {}).get("sha256", ""),
        "ledger_sha256": report.get("ledger_sha256", ""),
        "key_numbers": key_numbers or {},
    }
    sidecar_path = png_path.with_suffix(".sidecar.json")
    if not dry_run:
        sidecar_path.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"ok": report["ok"], "sidecar_path": sidecar_path.as_posix(), "sidecar": sidecar, "dry_run": dry_run}


def _make_minimal_png(width: int, height: int, dpi: int) -> bytes:
    import zlib
    def chunk(ctype: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    ppm = int(round(dpi / 0.0254))
    phys = struct.pack(">IIB", ppm, ppm, 1)
    idat = zlib.compress(b"\x00" + b"\xff\xff\xff" * width)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"pHYs", phys) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def _self_test() -> int:
    assert len(PALETTE_OKABE_ITO) == 7
    assert figure_figsize("single", 0.75)[0] == round(85.0 / 25.4, 4)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ledger = root / "ledger.json"
        ledger.write_text('{"metrics":{"accuracy":0.95}}', encoding="utf-8")
        good_png = root / "fig_good.png"
        good_png.write_bytes(_make_minimal_png(1800, 1200, 600))
        res_ok = write_figure_sidecar(good_png, column="single", ledger_path=ledger, dry_run=False)
        assert res_ok["ok"] is True
        assert (root / "fig_good.sidecar.json").is_file()
        assert len(res_ok["sidecar"]["ledger_sha256"]) == 64

        bad_png = root / "fig_lowdpi.png"
        bad_png.write_bytes(_make_minimal_png(600, 300, 72))
        res_bad = audit_figure_png(bad_png)
        assert res_bad["ok"] is False and len(res_bad["issues"]) >= 2
    print("[PASS] universal_figure_kit.py self-test (palette + 600 DPI sidecar + low-DPI fail-closed)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Universal colorblind-safe publication figure kit & auditor.")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--audit", type=Path, help="Audit a PNG figure for print resolution & DPI.")
    parser.add_argument("--ledger", type=Path, help="Optional ledger.json for SHA-256 provenance binding.")
    parser.add_argument("--write-sidecar", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return _self_test()
    if not args.audit:
        parser.print_help()
        return 2
    res = (
        write_figure_sidecar(args.audit, ledger_path=args.ledger, dry_run=args.dry_run)
        if args.write_sidecar
        else audit_figure_png(args.audit, ledger_path=args.ledger)
    )
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"[{'PASS' if res['ok'] else 'FAIL'}] {args.audit.name}: issues={res.get('issues') or res.get('sidecar', {}).get('issues', [])}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
