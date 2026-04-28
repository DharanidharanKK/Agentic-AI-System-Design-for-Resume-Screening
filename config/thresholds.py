from __future__ import annotations

APP_VERSION = "1.0.0"
MODEL_VERSION = "rule-based-local-v1"
AUDIT_LOG_RELATIVE_PATH = "logs/audit_log.jsonl"

SHORTLIST_SCORE_THRESHOLD = 75
HUMAN_REVIEW_SCORE_THRESHOLD = 65
MIN_PARSE_CONFIDENCE = 0.85

ACCEPTABLE_BIAS_RISKS = {"low"}
PROTECTED_ATTRIBUTES = ("name", "gender", "location")
CRITICAL_PARSE_FIELDS = ("skills", "experience")


def threshold_snapshot() -> dict[str, object]:
    return {
        "shortlist_score_threshold": SHORTLIST_SCORE_THRESHOLD,
        "human_review_score_threshold": HUMAN_REVIEW_SCORE_THRESHOLD,
        "minimum_parse_confidence": MIN_PARSE_CONFIDENCE,
        "acceptable_bias_risks": sorted(ACCEPTABLE_BIAS_RISKS),
    }
