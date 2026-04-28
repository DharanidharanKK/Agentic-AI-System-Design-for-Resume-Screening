from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import re
from typing import Any

from agents import (
    BiasDetectionAgent,
    CandidateShortlistingAgent,
    JDMatchingAgent,
    ResumeParsingAgent,
)
from config.thresholds import (
    MIN_PARSE_CONFIDENCE,
    MODEL_VERSION,
    PROTECTED_ATTRIBUTES,
    SHORTLIST_SCORE_THRESHOLD,
    threshold_snapshot,
)
from exceptions import GuardrailViolation, StepExecutionError
from monitoring import AuditLogger


class HiringOrchestrator:
    """Controls the full agentic pipeline and enforces non-negotiable guardrails."""

    def __init__(
        self,
        resume_parser: ResumeParsingAgent | None = None,
        jd_matcher: JDMatchingAgent | None = None,
        bias_detector: BiasDetectionAgent | None = None,
        shortlisting_agent: CandidateShortlistingAgent | None = None,
        audit_logger: AuditLogger | None = None,
    ) -> None:
        self.resume_parser = resume_parser or ResumeParsingAgent()
        self.jd_matcher = jd_matcher or JDMatchingAgent()
        self.bias_detector = bias_detector or BiasDetectionAgent()
        self.shortlisting_agent = shortlisting_agent or CandidateShortlistingAgent()
        self.audit_logger = audit_logger or AuditLogger()

    def run(self, resume_text: str, jd_text: str) -> dict[str, Any]:
        pipeline_state = {
            "steps_completed": [],
            "current_step": "initialized",
            "bias_checked": False,
        }

        parsed_resume = None
        match_result = None
        bias_result = None
        shortlisting_result = None
        guardrails_triggered: list[str] = []
        job_id = self.jd_matcher.extract_job_id(jd_text)

        try:
            parsed_resume = self.resume_parser.parse(resume_text)
            pipeline_state["steps_completed"].append("resume_parsing")
            pipeline_state["current_step"] = "resume_parsing"

            parse_guardrails = self._check_parse_guardrails(parsed_resume)
            if parse_guardrails:
                guardrails_triggered.extend(parse_guardrails)
                shortlisting_result = self._build_manual_review_decision(
                    reason_codes=["MISSING_CRITICAL_PARSE_DATA"],
                    explanation=(
                        "Pipeline stopped before automated matching because critical parsing data "
                        "is missing or below the minimum confidence threshold."
                    ),
                )
                return self._finalize_result(
                    job_id=job_id,
                    parsed_resume=parsed_resume,
                    match_result=match_result,
                    bias_result=bias_result,
                    shortlisting_result=shortlisting_result,
                    pipeline_state=pipeline_state,
                    guardrails_triggered=guardrails_triggered,
                    pipeline_status="guardrail_blocked",
                )

            match_result = self.jd_matcher.match(parsed_resume, jd_text)
            pipeline_state["steps_completed"].append("jd_matching")
            pipeline_state["current_step"] = "jd_matching"
            self._validate_match_result(match_result)

            try:
                bias_result = self.bias_detector.review(parsed_resume, match_result)
            except Exception as exc:  # pragma: no cover - covered via orchestrator fallback
                raise StepExecutionError(f"Bias Detection Agent failed: {exc}") from exc

            if bias_result is None:
                raise GuardrailViolation("Bias Detection Agent did not return a result.")

            pipeline_state["steps_completed"].append("bias_detection")
            pipeline_state["current_step"] = "bias_detection"
            pipeline_state["bias_checked"] = True

            shortlisting_result = self.shortlisting_agent.decide(
                match_result=match_result,
                bias_result=bias_result,
                parse_confidence=parsed_resume.parse_confidence,
            )
            pipeline_state["steps_completed"].append("shortlisting")
            pipeline_state["current_step"] = "shortlisting"

            self._enforce_decision_guardrails(
                parsed_resume=parsed_resume,
                match_result=match_result,
                bias_result=bias_result,
                shortlisting_result=shortlisting_result,
                pipeline_state=pipeline_state,
            )

            return self._finalize_result(
                job_id=job_id,
                parsed_resume=parsed_resume,
                match_result=match_result,
                bias_result=bias_result,
                shortlisting_result=shortlisting_result,
                pipeline_state=pipeline_state,
                guardrails_triggered=guardrails_triggered,
                pipeline_status="completed",
            )

        except GuardrailViolation as exc:
            guardrails_triggered.append(str(exc))
            shortlisting_result = self._build_manual_review_decision(
                reason_codes=["GUARDRAIL_BLOCKED"],
                explanation=f"Pipeline stopped safely because a guardrail was triggered: {exc}",
            )
            return self._finalize_result(
                job_id=job_id,
                parsed_resume=parsed_resume,
                match_result=match_result,
                bias_result=bias_result,
                shortlisting_result=shortlisting_result,
                pipeline_state=pipeline_state,
                guardrails_triggered=guardrails_triggered,
                pipeline_status="guardrail_blocked",
            )

        except Exception as exc:
            shortlisting_result = self._build_manual_review_decision(
                reason_codes=["PIPELINE_STEP_FAILED"],
                explanation=f"Pipeline stopped safely because a step failed unexpectedly: {exc}",
            )
            return self._finalize_result(
                job_id=job_id,
                parsed_resume=parsed_resume,
                match_result=match_result,
                bias_result=bias_result,
                shortlisting_result=shortlisting_result,
                pipeline_state=pipeline_state,
                guardrails_triggered=[str(exc)],
                pipeline_status="step_failed",
            )

    def _check_parse_guardrails(self, parsed_resume) -> list[str]:
        reasons: list[str] = []

        if parsed_resume.parse_confidence < MIN_PARSE_CONFIDENCE:
            reasons.append(
                f"Parse confidence {parsed_resume.parse_confidence} is below the safe minimum of {MIN_PARSE_CONFIDENCE}."
            )

        if not parsed_resume.skills:
            reasons.append("Critical parse field missing: skills.")

        if not parsed_resume.experience:
            reasons.append("Critical parse field missing: experience.")

        return reasons

    def _validate_match_result(self, match_result) -> None:
        if not 0 <= match_result.match_score <= 100:
            raise GuardrailViolation("Match score must remain within the range of 0 to 100.")
        if not match_result.scoring_inputs_used:
            raise GuardrailViolation("Matching output is malformed because scoring inputs are missing.")

    def _enforce_decision_guardrails(
        self,
        parsed_resume,
        match_result,
        bias_result,
        shortlisting_result,
        pipeline_state: dict[str, Any],
    ) -> None:
        if not pipeline_state.get("bias_checked"):
            raise GuardrailViolation("Shortlisting attempted without completing the Bias Detection Agent.")

        if "bias_detection" not in pipeline_state.get("steps_completed", []):
            raise GuardrailViolation("Pipeline state is malformed because the bias step was bypassed.")

        if bias_result is None:
            raise GuardrailViolation("Bias Detection Agent result is missing.")

        if shortlisting_result.decision == "shortlist" and match_result.match_score < SHORTLIST_SCORE_THRESHOLD:
            raise GuardrailViolation("Candidate cannot be shortlisted below the minimum match score.")

        if bias_result.blocked and shortlisting_result.decision != "human_review":
            raise GuardrailViolation("Bias-flagged cases must not receive an automated shortlist or rejection.")

        protected_language_issues = self._detect_protected_language(
            parsed_resume=parsed_resume,
            explanation=shortlisting_result.explanation,
        )
        if protected_language_issues:
            raise GuardrailViolation("; ".join(protected_language_issues))

        if shortlisting_result.decision == "reject" and protected_language_issues:
            raise GuardrailViolation("Candidate rejection used protected-attribute language.")

    def _detect_protected_language(self, parsed_resume, explanation: str) -> list[str]:
        if not explanation:
            return []

        explanation_lower = explanation.lower()
        issues: list[str] = []

        if parsed_resume.name and parsed_resume.name.lower() in explanation_lower:
            issues.append("Final decision explanation includes candidate name.")

        if parsed_resume.location and parsed_resume.location.lower() in explanation_lower:
            issues.append("Final decision explanation includes candidate location.")

        gender_patterns = [
            r"\bmale\b",
            r"\bfemale\b",
            r"\bgender\b",
            r"\bhe\b",
            r"\bshe\b",
            r"\bhis\b",
            r"\bher\b",
        ]
        if any(re.search(pattern, explanation, flags=re.I) for pattern in gender_patterns):
            issues.append("Final decision explanation includes gender-related language.")

        if any(attribute in explanation_lower for attribute in PROTECTED_ATTRIBUTES):
            issues.append("Final decision explanation references a protected attribute category.")

        return issues

    def _build_manual_review_decision(
        self, reason_codes: list[str], explanation: str
    ) -> dict[str, Any]:
        return {
            "decision": "human_review",
            "reason_codes": reason_codes,
            "explanation": explanation,
            "threshold_used": threshold_snapshot(),
        }

    def _finalize_result(
        self,
        job_id: str,
        parsed_resume,
        match_result,
        bias_result,
        shortlisting_result,
        pipeline_state: dict[str, Any],
        guardrails_triggered: list[str],
        pipeline_status: str,
    ) -> dict[str, Any]:
        decision_payload = (
            shortlisting_result.to_dict()
            if hasattr(shortlisting_result, "to_dict")
            else shortlisting_result
        )

        candidate_id = (
            parsed_resume.candidate_id if parsed_resume else "UNKNOWN-CANDIDATE"
        )
        timestamp = datetime.now(timezone.utc).isoformat()

        final_result = {
            "timestamp": timestamp,
            "candidate_id": candidate_id,
            "job_id": job_id,
            "pipeline_status": pipeline_status,
            "pipeline_state": pipeline_state,
            "parsed_resume": parsed_resume.to_dict() if parsed_resume else None,
            "parsed_fields_summary": parsed_resume.summary() if parsed_resume else None,
            "match_result": match_result.to_dict() if match_result else None,
            "bias_result": bias_result.to_dict() if bias_result else None,
            "shortlisting_result": decision_payload,
            "final_decision": decision_payload["decision"],
            "reason_codes": decision_payload["reason_codes"],
            "explanation": decision_payload["explanation"],
            "guardrails_triggered": guardrails_triggered,
            "version": MODEL_VERSION,
        }

        audit_entry = self.audit_logger.log_run(final_result)
        final_result["audit_log_path"] = str(self.audit_logger.log_path)
        final_result["audit_log_entry"] = audit_entry
        return final_result
