#!/usr/bin/env python3
"""Deterministic gate: Matplotlib text overlap, canvas clipping, scatter axis-clipping,
and physical placed-size font floor probe.

Audit mode (`--script`) intercepts `Figure.savefig` & `PdfPages.savefig` without writing
figure files to disk by default (non-savefig file writes by untrusted scripts are not sandboxed).
"""
from __future__ import annotations

import argparse
import json
import runpy
import sys
from pathlib import Path
from typing import Any


def _intersection_area(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    return 0.0 if (x1 <= x0 or y1 <= y0) else (x1 - x0) * (y1 - y0)


def _is_effectively_visible(artist: Any, hidden_containers: set[int]) -> bool:
    if not artist.get_visible():
        return False
    if id(artist) in hidden_containers:
        return False
    ax = getattr(artist, "axes", None)
    if ax is not None and not ax.get_visible():
        return False
    return True


def _probe_scatter_clipping(fig: Any, eps_px: float = 0.5) -> list[dict[str, Any]]:
    import numpy as np
    from matplotlib.collections import PathCollection

    issues: list[dict[str, Any]] = []
    for ax_idx, ax in enumerate(fig.axes):
        if not ax.get_visible():
            continue
        ax_box = ax.bbox
        x0, y0, x1, y1 = float(ax_box.x0), float(ax_box.y0), float(ax_box.x1), float(ax_box.y1)
        for col in ax.collections:
            if not isinstance(col, PathCollection) or not col.get_visible():
                continue
            offsets = col.get_offsets()
            if offsets is None or len(offsets) == 0:
                continue
            arr = np.ma.asarray(offsets)
            if arr.ndim != 2 or arr.shape[1] < 2:
                continue
            mask = np.ma.getmaskarray(arr)
            row_masked = mask[:, 0] | mask[:, 1] if mask.ndim == 2 else np.zeros(len(arr), dtype=bool)
            raw = np.asarray(arr.data, dtype=float)
            finite = np.isfinite(raw[:, 0]) & np.isfinite(raw[:, 1]) & (~row_masked)
            valid_pts = raw[finite]
            outside = 0
            if len(valid_pts):
                disp = col.get_offset_transform().transform(valid_pts)
                in_box = (
                    (disp[:, 0] >= x0 - eps_px)
                    & (disp[:, 0] <= x1 + eps_px)
                    & (disp[:, 1] >= y0 - eps_px)
                    & (disp[:, 1] <= y1 + eps_px)
                )
                outside = int(np.sum(~in_box))
            if outside > 0:
                issues.append({
                    "axes_index": ax_idx, "label": str(col.get_label() or ""),
                    "outside_axes": outside, "total_valid": int(len(valid_pts)), "clip_on": bool(col.get_clip_on()),
                })
    return issues


def probe_figure_layout(
    fig: Any,
    min_overlap_ratio: float = 0.08,
    margin_px: float = 1.0,
    placed_width_mm: float | None = None,
    min_placed_font_pt: float = 7.0,
    bbox_inches: Any = None,
) -> dict[str, Any]:
    """Inspect rendered Matplotlib Text artists, scatter clipping, and effective placed font size."""
    from matplotlib.legend import Legend
    from matplotlib.text import Text

    if placed_width_mm is not None and placed_width_mm <= 0:
        raise ValueError("placed_width_mm must be positive")

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    fig_box = fig.get_window_extent(renderer)
    fx0, fy0, fx1, fy1 = float(fig_box.x0), float(fig_box.y0), float(fig_box.x1), float(fig_box.y1)

    hidden_text_ids: set[int] = set()
    for leg in fig.findobj(match=Legend):
        if not leg.get_visible():
            for t in leg.findobj(match=Text):
                hidden_text_ids.add(id(t))
    for ax in fig.axes:
        if not ax.get_visible():
            for t in ax.findobj(match=Text):
                hidden_text_ids.add(id(t))
            continue
        xlo, xhi = sorted(ax.get_xlim())
        ylo, yhi = sorted(ax.get_ylim())
        for tick in ax.xaxis.get_major_ticks() + ax.xaxis.get_minor_ticks():
            if tick.get_loc() < xlo - 1e-9 or tick.get_loc() > xhi + 1e-9:
                hidden_text_ids.update((id(tick.label1), id(tick.label2)))
        for tick in ax.yaxis.get_major_ticks() + ax.yaxis.get_minor_ticks():
            if tick.get_loc() < ylo - 1e-9 or tick.get_loc() > yhi + 1e-9:
                hidden_text_ids.update((id(tick.label1), id(tick.label2)))

    boxes: list[dict[str, Any]] = []
    min_src_pt: float | None = None
    for artist in fig.findobj(match=Text):
        if not _is_effectively_visible(artist, hidden_text_ids):
            continue
        label = artist.get_text().strip()
        if not label:
            continue
        bbox = artist.get_window_extent(renderer)
        if bbox.width <= 0.5 or bbox.height <= 0.5:
            continue
        pt = float(artist.get_fontsize())
        min_src_pt = pt if min_src_pt is None else min(min_src_pt, pt)
        coords = (float(bbox.x0), float(bbox.y0), float(bbox.x1), float(bbox.y1))
        boxes.append({"text": label[:40], "bbox": coords, "area": float(bbox.width * bbox.height)})

    tight_mode = bbox_inches == "tight"
    clipped = [] if tight_mode else [
        {"text": item["text"], "bbox": [round(v, 1) for v in item["bbox"]]}
        for item in boxes
        if item["bbox"][0] < fx0 - margin_px
        or item["bbox"][1] < fy0 - margin_px
        or item["bbox"][2] > fx1 + margin_px
        or item["bbox"][3] > fy1 + margin_px
    ]

    overlaps: list[dict[str, Any]] = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            inter = _intersection_area(boxes[i]["bbox"], boxes[j]["bbox"])
            if inter <= 0.0:
                continue
            denom = min(boxes[i]["area"], boxes[j]["area"])
            ratio = float(inter / denom) if denom > 0 else 0.0
            if ratio >= min_overlap_ratio:
                overlaps.append({"a": boxes[i]["text"], "b": boxes[j]["text"], "overlap_ratio": round(ratio, 3)})

    scatter_clipped = _probe_scatter_clipping(fig)

    fig_width_in = float(fig.get_figwidth())
    tight_expansion_clipped: list[dict[str, Any]] = []
    if tight_mode:
        tight_box = fig.get_tightbbox(renderer)
        if tight_box is not None and tight_box.width > 0:
            if float(tight_box.width) > fig_width_in * 1.35:
                tight_expansion_clipped.append({
                    "reason": "bbox_inches='tight' expanded width >1.35x nominal figure width (displaced artist)",
                    "nominal_in": round(fig_width_in, 2),
                    "tight_in": round(float(tight_box.width), 2),
                })
            fig_width_in = float(tight_box.width)
    fig_width_mm = fig_width_in * 25.4
    eff_min_pt: float | None = None
    font_too_small = False
    if min_src_pt is not None:
        scale = (placed_width_mm / fig_width_mm) if (placed_width_mm and fig_width_mm > 0) else 1.0
        eff_min_pt = round(min_src_pt * scale, 2)
        if eff_min_pt < min_placed_font_pt:
            font_too_small = True

    all_clipped = clipped + tight_expansion_clipped
    return {
        "ok": not all_clipped and not overlaps and not scatter_clipped and not font_too_small,
        "text_count": len(boxes),
        "fig_width_mm": round(fig_width_mm, 1),
        "effective_min_font_pt": eff_min_pt,
        "font_too_small": font_too_small,
        "clipped": all_clipped,
        "overlaps": overlaps,
        "scatter_clipped": scatter_clipped,
    }


def probe_script(
    script_path: Path,
    placed_width_mm: float | None,
    min_placed_font_pt: float,
    allow_write: bool = False,
) -> list[dict[str, Any]]:
    """Run a trusted Matplotlib producer script and probe every Figure passed to savefig()/PdfPages."""
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.figure import Figure

    reports: list[dict[str, Any]] = []
    orig_savefig = Figure.savefig
    orig_pdf_savefig = PdfPages.savefig

    def _wrapped_savefig(self: Any, fname: Any, *args: Any, **kwargs: Any) -> Any:
        rep = probe_figure_layout(
            self,
            placed_width_mm=placed_width_mm,
            min_placed_font_pt=min_placed_font_pt,
            bbox_inches=kwargs.get("bbox_inches"),
        )
        rep["target"] = str(fname)
        reports.append(rep)
        if allow_write:
            return orig_savefig(self, fname, *args, **kwargs)
        return None

    def _wrapped_pdf_savefig(self: Any, figure: Any = None, **kwargs: Any) -> Any:
        import matplotlib.pyplot as plt

        fig_obj = figure if isinstance(figure, Figure) else plt.gcf()
        rep = probe_figure_layout(
            fig_obj,
            placed_width_mm=placed_width_mm,
            min_placed_font_pt=min_placed_font_pt,
            bbox_inches=kwargs.get("bbox_inches"),
        )
        rep["target"] = f"PdfPages({getattr(self, '_file', 'pdf')})"
        reports.append(rep)
        if allow_write:
            return orig_pdf_savefig(self, figure=figure, **kwargs)
        return None

    Figure.savefig = _wrapped_savefig  # type: ignore[method-assign]
    PdfPages.savefig = _wrapped_pdf_savefig  # type: ignore[method-assign]
    script_dir = str(script_path.resolve().parent)
    added_sys_path = script_dir not in sys.path
    if added_sys_path:
        sys.path.insert(0, script_dir)
    try:
        runpy.run_path(str(script_path), run_name="__main__")
    finally:
        Figure.savefig = orig_savefig  # type: ignore[method-assign]
        PdfPages.savefig = orig_pdf_savefig  # type: ignore[method-assign]
        if added_sys_path and script_dir in sys.path:
            sys.path.remove(script_dir)
    return reports


def run_self_test() -> int:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # 1. Broken figure: text overlap + canvas clip + silent scatter drop + shrunken placed font
    fig_bad, ax_bad = plt.subplots(figsize=(7.2, 3.0), dpi=150)
    ax_bad.scatter([0.2, 0.5, 1.5], [0.3, 0.6, 0.8], label="DIC points")
    ax_bad.set_xlim(0.0, 1.0)
    ax_bad.set_ylim(0.0, 1.0)
    ax_bad.text(0.5, 0.5, "Peak Stress 412 MPa", fontsize=8)
    ax_bad.text(0.51, 0.5, "Overlap Label 412", fontsize=8)
    fig_bad.text(0.96, 0.5, "Clipped Outside Edge", fontsize=8)
    bad_res = probe_figure_layout(fig_bad, placed_width_mm=89.0, min_placed_font_pt=7.0)
    plt.close(fig_bad)
    assert not bad_res["ok"] and bad_res["overlaps"] and bad_res["clipped"]
    assert bad_res["scatter_clipped"] and bad_res["scatter_clipped"][0]["outside_axes"] == 1
    assert bad_res["font_too_small"]

    # 2. Clean 89 mm figure + hidden legend (must NOT false-positive) + bbox_inches='tight' outside legend
    fig_ok, ax_ok = plt.subplots(figsize=(3.5, 2.5), dpi=150, constrained_layout=True)
    ax_ok.scatter([0.2, 0.5, 0.8], [0.2, 0.6, 0.9], label="Hidden Legend Text")
    leg = ax_ok.legend(bbox_to_anchor=(1.35, 1.0))
    leg.set_visible(False)
    ax_ok.set_xlabel("Strain (%)", fontsize=9)
    ax_ok.set_ylabel("Stress (MPa)", fontsize=9)
    ok_res = probe_figure_layout(fig_ok, placed_width_mm=89.0, min_placed_font_pt=7.0)
    plt.close(fig_ok)
    assert ok_res["ok"], f"Hidden legend caused false positive: {ok_res}"

    fig_tight, ax_tight = plt.subplots(figsize=(3.5, 2.5), dpi=150)
    ax_tight.plot([0, 1], [0, 1], label="Exp")
    ax_tight.legend(bbox_to_anchor=(1.05, 1.0), loc="upper left", fontsize=9)
    tight_res = probe_figure_layout(fig_tight, bbox_inches="tight")
    plt.close(fig_tight)
    assert tight_res["ok"], f"bbox_inches='tight' caused false positive: {tight_res}"

    print("[PASS] check_figure_layout.py --self-test")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Matplotlib layout, scatter-clip & placed-font probe.")
    parser.add_argument("--script", type=Path, help="Plotting script to audit read-only via Figure.savefig hook")
    parser.add_argument("--allow-write", action="store_true", help="Allow producer script to write files on disk")
    parser.add_argument("--placed-width-mm", type=float, default=None, help="Target placed width in PDF/Word (mm)")
    parser.add_argument("--min-placed-font-pt", type=float, default=7.0, help="Minimum legible placed font size (pt)")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--self-test", action="store_true", help="Run deterministic self-test")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()
    if args.script:
        if not args.script.is_file():
            print(f"[ERROR] Script not found: {args.script}", file=sys.stderr)
            return 2
        reports = probe_script(args.script, args.placed_width_mm, args.min_placed_font_pt, allow_write=args.allow_write)
        all_ok = bool(reports) and all(r["ok"] for r in reports)
        if args.json:
            print(json.dumps({"ok": all_ok, "figures": reports}, ensure_ascii=False, indent=2))
        else:
            for r in reports:
                status = "PASS" if r["ok"] else "FAIL"
                print(f"[{status}] {r['target']} | eff_font={r['effective_min_font_pt']}pt | overlaps={len(r['overlaps'])} | clipped={len(r['clipped'])} | scatter_clipped={len(r['scatter_clipped'])}")
        return 0 if all_ok else 1

    print("Use `--script <plot.py>` or `--self-test`, or import `probe_figure_layout(fig)`.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
