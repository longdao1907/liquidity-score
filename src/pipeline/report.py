from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Optional

from src.config import get_repo_root, load_config, resolve_path
from src.report.generate_report import generate_report
from src.utils import ensure_dir, setup_logging, sha256_file, utc_now_iso, write_json

logger = logging.getLogger(__name__)


def run(config_path: Optional[str] = None) -> None:
    cfg = load_config(config_path)
    root = get_repo_root()
    outputs_dir = resolve_path(root, cfg["paths"]["outputs_dir"])
    logs_dir = resolve_path(root, cfg["paths"]["logs_dir"])

    ensure_dir(outputs_dir)
    setup_logging(logs_dir / "report.log")

    report_path = generate_report(config_path)

    score_path = outputs_dir / "score" / "liquidity_score_daily.parquet"
    dq_path = outputs_dir / "dq" / "dq_summary.json"
    inputs = {"score": str(score_path), "score_sha256": None, "dq": str(dq_path), "dq_sha256": None}
    if score_path.exists():
        inputs["score_sha256"] = sha256_file(score_path)
    if dq_path.exists():
        inputs["dq_sha256"] = sha256_file(dq_path)

    manifest = {
        "run_at": utc_now_iso(),
        "inputs": inputs,
        "output": {"report": str(report_path)},
    }
    write_json(outputs_dir / "manifests" / "report_manifest.json", manifest)

    logger.info("Report complete")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate report.")
    parser.add_argument("--config", dest="config", default=None)
    args = parser.parse_args()
    run(args.config)


if __name__ == "__main__":
    main()
