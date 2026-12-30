"""Universal Publishing (LaTeX-Word Sync, Citations, Figures), Headless CLI & Mutation Tests."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
GATES = ROOT / "scripts" / "paper_gates"


def _run_py(script: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(script), *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=30,
    )


# --- 1. Bundled Universal Publishing, Citation Shield & Figure Gates ---

@pytest.mark.parametrize(
    "script_name,flag",
    [
        ("cite_index_shield.py", "self-test"),
        ("check_manuscript_consistency.py", "--self-test"),
        ("check_figure_ref_setdiff.py", "--self-test"),
        ("check_figure_layout.py", "--self-test"),
        ("universal_figure_kit.py", "--self-test"),
    ],
)
def test_bundled_publishing_gates_self_tests(script_name: str, flag: str) -> None:
    res = _run_py(GATES / script_name, flag)
    assert res.returncode == 0, f"{script_name} {flag} failed:\n{res.stdout}\n{res.stderr}"


def test_latex_to_synced_docx_self_test() -> None:
    import shutil
    if importlib.util.find_spec("docx") is None or shutil.which("pandoc") is None:
        pytest.skip("Optional python-docx or pandoc not installed (see requirements-publishing.txt)")
    res = _run_py(GATES / "tex_to_synced_docx.py", "--self-test")
    assert res.returncode == 0, f"tex_to_synced_docx.py failed:\n{res.stdout}\n{res.stderr}"


# --- 2. Headless Ergonomics CLI (Deterministic, --dry-run, --json, Undo) ---

def test_lumen_cli_headless_ergonomics_dry_run_and_undo(tmp_path: Path) -> None:
    env = {**os.environ, "LUMEN_DATA_DIR": str(tmp_path)}
    cli = ROOT / "lumen_cli.py"

    st = _run_py(cli, "status", "--json", env=env)
    assert st.returncode == 0
    st_j = json.loads(st.stdout)
    assert st_j["ok"] is True and "universal_figure_kit.py" in st_j["bundled_publishing_tools"]

    # --dry-run MUST NOT write any row
    dr = _run_py(cli, "tasks", "add", "--title", "Ghost DryRun Task", "--dry-run", "--json", env=env)
    assert dr.returncode == 0 and json.loads(dr.stdout)["dry_run"] is True
    lst0 = json.loads(_run_py(cli, "tasks", "list", "--json", env=env).stdout)
    assert lst0["count"] == 0

    # Real create + export backup + mark done + instant undo via restore
    add = json.loads(_run_py(cli, "tasks", "add", "--title", "Write Methods Section", "--priority", "high", "--json", env=env).stdout)
    assert add["ok"] is True and add["id"] >= 1
    bk_file = tmp_path / "snap.json"
    assert _run_py(cli, "backup", "export", "--file", str(bk_file), "--json", env=env).returncode == 0
    assert _run_py(cli, "tasks", "done", "--id", str(add["id"]), "--json", env=env).returncode == 0
    lst_done = json.loads(_run_py(cli, "tasks", "list", "--json", env=env).stdout)
    assert lst_done["items"][0]["status"] == "done"

    # Instant undo back to todo via lossless restore
    rest = _run_py(cli, "backup", "restore", "--file", str(bk_file), "--json", env=env)
    assert rest.returncode == 0 and json.loads(rest.stdout)["ok"] is True
    lst_undo = json.loads(_run_py(cli, "tasks", "list", "--json", env=env).stdout)
    assert lst_undo["items"][0]["status"] == "todo"

    # Machine-readable error contract on invalid arguments
    bad = _run_py(cli, "tasks", "done", "--id", "99999", "--json", env=env)
    assert bad.returncode != 0
    bad_j = json.loads(bad.stdout)
    assert bad_j["ok"] is False and bad_j["code"] == "NOT_FOUND" and bad_j["fix_hint"]


def test_lumen_cli_paper_init_check_and_sync_end_to_end(tmp_path: Path) -> None:
    cli = ROOT / "lumen_cli.py"
    paper_dir = tmp_path / "demo_study"
    r_dr = _run_py(cli, "paper", "init", "--dir", str(paper_dir), "--track", "B_ML", "--title", "Benchmark Study", "--dry-run", "--json")
    assert r_dr.returncode == 0 and not paper_dir.exists()
    r_init = _run_py(cli, "paper", "init", "--dir", str(paper_dir), "--track", "B_ML", "--title", "Benchmark Study", "--json")
    assert r_init.returncode == 0 and (paper_dir / "workflow_state.json").is_file()

    # Real non-dry-run `paper check` (must invoke `check --stage`, never argparse error)
    r_chk = _run_py(cli, "paper", "check", "--dir", str(paper_dir), "--gate", "gate1", "--json")
    chk_j = json.loads(r_chk.stdout)
    assert "unrecognized arguments" not in (chk_j.get("stderr") or "").lower()
    assert chk_j["script"] == "universal_gate_check.py"

    # Real non-dry-run `paper sync-check` (must invoke `--manuscript`, passing on matching truth)
    ledger_p = tmp_path / "ledger.json"
    doc_p = tmp_path / "manuscript.md"
    ledger_p.write_text(json.dumps({"metrics": {"accuracy_pct": 94.5}}), encoding="utf-8")
    doc_p.write_text("Our model achieves 94.5% accuracy on the held-out benchmark.\n", encoding="utf-8")
    r_sync = _run_py(cli, "paper", "sync-check", "--ledger", str(ledger_p), "--doc", str(doc_p), "--json")
    assert r_sync.returncode == 0 and json.loads(r_sync.stdout)["ok"] is True


def test_lumen_cli_demo_seed_recurrence_error_contract_and_smoke(tmp_path: Path) -> None:
    env = {**os.environ, "LUMEN_DATA_DIR": str(tmp_path)}
    cli = ROOT / "lumen_cli.py"

    # Demo seed idempotency
    s1 = json.loads(_run_py(cli, "demo", "seed", "--lang", "en", "--json", env=env).stdout)
    assert s1["ok"] is True and s1["seeded"] is True and s1["created"]["plans"] >= 2
    s2 = json.loads(_run_py(cli, "demo", "seed", "--lang", "en", "--json", env=env).stdout)
    assert s2["ok"] is True and s2["seeded"] is False and s2["skipped_reason"] == "workspace_not_empty"

    # Recurring task done via CLI spawns next cycle through tasks_routes
    add_r = json.loads(_run_py(cli, "tasks", "add", "--title", "Weekly Sync", "--repeat", "weekly", "--due-at", "2026-12-30", "--json", env=env).stdout)
    assert add_r["ok"] is True
    done_r = json.loads(_run_py(cli, "tasks", "done", "--id", str(add_r["id"]), "--json", env=env).stdout)
    assert done_r["ok"] is True and done_r["spawned"] is not None
    assert done_r["spawned"]["due_at"] == "2027-01-06"

    # Invalid backup restore returns structured JSON error (no unhandled traceback)
    bad_bk = tmp_path / "bad_schema.json"
    bad_bk.write_text(json.dumps({"schema_version": 99, "data": {}}), encoding="utf-8")
    rr = _run_py(cli, "backup", "restore", "--file", str(bad_bk), "--json", env=env)
    assert rr.returncode != 0
    rr_j = json.loads(rr.stdout)
    assert rr_j["ok"] is False and rr_j["code"] == "BACKUP_RESTORE_FAILED"

    # Portable binary startup & asset smoke test
    sm = _run_py(ROOT / "run_hub.py", "--smoke-test")
    assert sm.returncode == 0 and "SMOKE_TEST_OK" in sm.stdout


# --- 3. Mutation Testing Probes (Prove Gates Kill Injected Faults) ---

def test_mutation_probes_kill_leaks_and_stale_standards() -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    import check as gate_mod
    # Mutant 1: external CDN URL must be killed
    assert gate_mod.CDN_RE.search("https://cdn.jsdelivr.net/npm/vue@3") is not None
    # Mutant 2: personal local path must be killed
    assert gate_mod.PERSONAL_PATH_RE.search(r"D:\Workspace\my_project") is not None
    assert gate_mod.PERSONAL_PATH_RE.search(r"C:\Users\Administrator\Desktop\Lumen.lnk") is not None
    # Mutant 3: private discipline term must be killed
    assert gate_mod.PRIVATE_TERMS_RE.search("legacy mechanics-studio-v4 ref") is not None
    # Mutant 4: outdated clinical reporting standard must be killed
    assert gate_mod.STALE_CONSORT_RE.search("Follow CONSORT 2010 checklist") is not None
