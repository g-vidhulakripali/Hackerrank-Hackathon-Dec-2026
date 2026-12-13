"""Stage and zip code/ into code.zip at the repository root, following SUBMISSION.md.

Keeps: agent, evaluator, tools, prompts (in code), config templates, requirements, README, stored
model responses (code/llm_cache, needed to reproduce output.csv offline), the scored run's traces,
and both evaluation reports. Drops: caches, virtual environments, secrets, other runs' traces,
scratch CSVs/logs, and any nested archive.

Usage: .venv/Scripts/python code/package_submission.py --trace-dir code/traces/<scored_run_id>
"""
from __future__ import annotations

import argparse
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / "code"
STAGE = ROOT / "submission-stage"
SKIP_DIRS = {"__pycache__", ".venv", "node_modules", ".pytest_cache", "llm_usage"}
SKIP_SUFFIX = {".zip", ".pyc", ".log"}
SKIP_NAMES = {".env"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trace-dir", type=Path, required=True)
    args = ap.parse_args()
    scored = args.trace_dir.resolve()
    for name in ("evaluation.md", "usage_report.md"):
        if not (CODE / "evaluation" / name).stat().st_size:
            raise SystemExit(f"code/evaluation/{name} is empty: run the evaluator and usage report first")

    if STAGE.exists():
        shutil.rmtree(STAGE)
    STAGE.mkdir()
    for path in sorted(CODE.rglob("*")):
        rel = path.relative_to(CODE)
        if path.is_dir() or set(rel.parts) & SKIP_DIRS or path.suffix in SKIP_SUFFIX or path.name in SKIP_NAMES:
            continue
        if rel.parts[0] == "traces" and (CODE / "traces" / rel.parts[1]).resolve() != scored:
            continue
        if path.suffix == ".csv" and len(rel.parts) == 1:  # scratch runs in code/; keep code/demo inputs/outputs
            continue
        dest = STAGE / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)

    out = ROOT / "code.zip"
    if out.exists():
        out.replace(ROOT / "code.previous.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(STAGE.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(STAGE).as_posix())
    with zipfile.ZipFile(out) as zf:
        names = zf.namelist()
        bad = zf.testzip()
    must = ["README.md", "main.py", "requirements.txt", "evaluation/evaluation.md", "evaluation/usage_report.md"]
    missing = [m for m in must if m not in names]
    print(f"code.zip: {len(names)} files, integrity {'ok' if bad is None else 'BAD: ' + bad}, missing {missing or 'none'}")
    if any(n.endswith(".env") for n in names):
        raise SystemExit("refusing: an .env file was staged")


if __name__ == "__main__":
    main()
