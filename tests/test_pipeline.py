from __future__ import annotations

import json
from pathlib import Path
import shutil
import uuid

import pytest

from config.thresholds import SHORTLIST_SCORE_THRESHOLD
from exceptions import GuardrailViolation
from monitoring import AuditLogger
from orchestrator import HiringOrchestrator


ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DIR = ROOT / "sample_data"
TEST_RUNS_DIR = ROOT / "test_runs"


@pytest.fixture
def workspace_tmp_dir() -> Path:
    run_dir = TEST_RUNS_DIR / f"run-{uuid.uuid4().hex[:8]}"
    run_dir.mkdir(parents=True, exist_ok=False)
    try:
        yield run_dir
    finally:
        shutil.rmtree(run_dir, ignore_errors=True)


def build_orchestrator(run_dir: Path) -> HiringOrchestrator:
    audit_logger = AuditLogger(log_path=run_dir / "audit_log.jsonl")
    return HiringOrchestrator(audit_logger=audit_logger)


def load_sample(filename: str) -> str:
    return (SAMPLE_DIR / filename).read_text(encoding="utf-8")


def test_successful_shortlist_flow(workspace_tmp_dir: Path) -> None:
    orchestrator = build_orchestrator(workspace_tmp_dir)
    result = orchestrator.run(
        resume_text=load_sample("sample_resume_1.txt"),
        jd_text=load_sample("sample_jd_1.txt"),
    )

    assert result["final_decision"] == "shortlist"
    assert result["match_result"]["match_score"] >= SHORTLIST_SCORE_THRESHOLD
    assert result["bias_result"]["bias_flag"] is False
    assert result["pipeline_state"]["bias_checked"] is True


def test_rejection_below_threshold(workspace_tmp_dir: Path) -> None:
    orchestrator = build_orchestrator(workspace_tmp_dir)
    result = orchestrator.run(
        resume_text=load_sample("sample_resume_2.txt"),
        jd_text=load_sample("sample_jd_1.txt"),
    )

    assert result["final_decision"] == "reject"
    assert result["match_result"]["match_score"] < SHORTLIST_SCORE_THRESHOLD
    assert "MATCH_SCORE_BELOW_THRESHOLD" in result["reason_codes"]


def test_bias_flag_blocks_automation(
    workspace_tmp_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    orchestrator = build_orchestrator(workspace_tmp_dir)
    original_match = orchestrator.jd_matcher.match

    def tainted_match(parsed_resume, jd_text):
        result = original_match(parsed_resume, jd_text)
        result.explanation = (
            f"Candidate should be deprioritized because they are based in {parsed_resume.location}."
        )
        return result

    monkeypatch.setattr(orchestrator.jd_matcher, "match", tainted_match)

    result = orchestrator.run(
        resume_text=load_sample("sample_resume_1.txt"),
        jd_text=load_sample("sample_jd_1.txt"),
    )

    assert result["bias_result"]["bias_flag"] is True
    assert result["bias_result"]["blocked"] is True
    assert result["final_decision"] == "human_review"
    assert "BIAS_REVIEW_REQUIRED" in result["reason_codes"]


def test_bias_detector_cannot_be_bypassed(workspace_tmp_dir: Path) -> None:
    orchestrator = build_orchestrator(workspace_tmp_dir)
    parsed_resume = orchestrator.resume_parser.parse(load_sample("sample_resume_1.txt"))
    match_result = orchestrator.jd_matcher.match(parsed_resume, load_sample("sample_jd_1.txt"))

    with pytest.raises(GuardrailViolation):
        orchestrator.shortlisting_agent.decide(match_result, None, parsed_resume.parse_confidence)


def test_audit_log_is_created(workspace_tmp_dir: Path) -> None:
    orchestrator = build_orchestrator(workspace_tmp_dir)
    result = orchestrator.run(
        resume_text=load_sample("sample_resume_1.txt"),
        jd_text=load_sample("sample_jd_1.txt"),
    )

    log_path = Path(result["audit_log_path"])
    assert log_path.exists()

    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert lines

    latest_entry = json.loads(lines[-1])
    assert latest_entry["candidate_id"] == "CAND-001"
    assert latest_entry["final_decision"] == "shortlist"
