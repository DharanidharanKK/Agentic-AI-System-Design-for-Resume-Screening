from __future__ import annotations

from dataclasses import asdict, dataclass

from config.thresholds import (
    ACCEPTABLE_BIAS_RISKS,
    HUMAN_REVIEW_SCORE_THRESHOLD,
    MIN_PARSE_CONFIDENCE,
    SHORTLIST_SCORE_THRESHOLD,
    threshold_snapshot,
)
from exceptions import GuardrailViolation
from agents.bias_detector import BiasResult
from agents.jd_matcher import MatchResult


@dataclass
class ShortlistingDecision:
    decision: str
    reason_codes: list[str]
    explanation: str
    threshold_used: dict[str, object]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class CandidateShortlistingAgent:
    """Produces the final shortlist, reject, or human review recommendation."""

    def decide(
        self,
        match_result: MatchResult,
        bias_result: BiasResult | None,
        parse_confidence: float,
    ) -> ShortlistingDecision:
        if bias_result is None:
            raise GuardrailViolation("Bias Detection Agent result is required before shortlisting.")

        if bias_result.blocked or bias_result.bias_flag:
            return ShortlistingDecision(
                decision="human_review",
                reason_codes=["BIAS_REVIEW_REQUIRED"],
                explanation="Automated decision blocked because the bias detector flagged protected-attribute risk.",
                threshold_used=threshold_snapshot(),
            )

        if bias_result.bias_risk not in ACCEPTABLE_BIAS_RISKS:
            return ShortlistingDecision(
                decision="human_review",
                reason_codes=["BIAS_RISK_NOT_ACCEPTABLE"],
                explanation="Automated shortlisting stopped because the bias risk level is outside the accepted policy range.",
                threshold_used=threshold_snapshot(),
            )

        if parse_confidence < MIN_PARSE_CONFIDENCE:
            return ShortlistingDecision(
                decision="human_review",
                reason_codes=["PARSE_CONFIDENCE_LOW"],
                explanation="Automated decision deferred because resume parsing confidence is below the safe threshold.",
                threshold_used=threshold_snapshot(),
            )

        if match_result.match_score >= SHORTLIST_SCORE_THRESHOLD and match_result.mandatory_requirements_met:
            return ShortlistingDecision(
                decision="shortlist",
                reason_codes=["MATCH_THRESHOLD_MET", "MANDATORY_REQUIREMENTS_MET"],
                explanation=(
                    f"Candidate cleared the fairness gate and scored {match_result.match_score}, "
                    "which is above the shortlist threshold with all mandatory requirements met."
                ),
                threshold_used=threshold_snapshot(),
            )

        if match_result.match_score >= HUMAN_REVIEW_SCORE_THRESHOLD:
            reason_codes = ["BORDERLINE_SCORE"]
            explanation = (
                f"Candidate scored {match_result.match_score}, which falls into the manual review band."
            )
            if not match_result.mandatory_requirements_met:
                reason_codes.append("MANDATORY_REQUIREMENTS_MISSING")
                explanation += " Mandatory requirements are incomplete, so recruiter review is required."
            return ShortlistingDecision(
                decision="human_review",
                reason_codes=reason_codes,
                explanation=explanation,
                threshold_used=threshold_snapshot(),
            )

        return ShortlistingDecision(
            decision="reject",
            reason_codes=["MATCH_SCORE_BELOW_THRESHOLD"],
            explanation=(
                f"Candidate scored {match_result.match_score}, which is below the minimum score required "
                "for shortlist or manual review."
            ),
            threshold_used=threshold_snapshot(),
        )
