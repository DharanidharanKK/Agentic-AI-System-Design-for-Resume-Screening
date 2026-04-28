from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any

from config.thresholds import APP_VERSION, AUDIT_LOG_RELATIVE_PATH, MODEL_VERSION


class AuditLogger:
    """Writes clean JSONL audit records for HR review."""

    def __init__(self, log_path: str | Path | None = None) -> None:
        configured_path = log_path or os.getenv("AUDIT_LOG_PATH") or AUDIT_LOG_RELATIVE_PATH
        self.log_path = Path(configured_path)
        if not self.log_path.is_absolute():
            self.log_path = Path.cwd() / self.log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log_run(self, pipeline_result: dict[str, Any]) -> dict[str, Any]:
        entry = {
            "timestamp": pipeline_result["timestamp"],
            "candidate_id": pipeline_result["candidate_id"],
            "job_id": pipeline_result["job_id"],
            "pipeline_status": pipeline_result["pipeline_status"],
            "parsed_fields_summary": pipeline_result["parsed_fields_summary"],
            "match_score": (
                pipeline_result["match_result"]["match_score"]
                if pipeline_result["match_result"]
                else None
            ),
            "bias_result": pipeline_result["bias_result"],
            "final_decision": pipeline_result["final_decision"],
            "reason_codes": pipeline_result["reason_codes"],
            "explanation": pipeline_result["explanation"],
            "guardrails_triggered": pipeline_result["guardrails_triggered"],
            "version": {
                "app_version": APP_VERSION,
                "model_version": MODEL_VERSION,
            },
        }

        with self.log_path.open("a", encoding="utf-8") as audit_file:
            audit_file.write(json.dumps(entry, ensure_ascii=True) + "\n")

        return entry

    def read_all(self) -> list[dict[str, Any]]:
        if not self.log_path.exists():
            return []
        entries: list[dict[str, Any]] = []
        with self.log_path.open("r", encoding="utf-8") as audit_file:
            for line in audit_file:
                line = line.strip()
                if line:
                    entries.append(json.loads(line))
        return entries
