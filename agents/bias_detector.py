from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import re

from config.thresholds import PROTECTED_ATTRIBUTES
from agents.jd_matcher import MatchResult
from agents.resume_parser import ParsedResume


@dataclass
class BiasResult:
    bias_risk: str
    bias_flag: bool
    reasons: list[str]
    blocked: bool
    clearance_token: str | None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class BiasDetectionAgent:
    """Checks whether protected attributes or their proxies affected the decision path."""

    GENDER_PATTERNS = [
        r"\bmale\b",
        r"\bfemale\b",
        r"\bgender\b",
        r"\bman\b",
        r"\bwoman\b",
        r"\bhe\b",
        r"\bshe\b",
        r"\bhis\b",
        r"\bher\b",
    ]
    LOCATION_PROXY_PATTERNS = [
        r"\blocal candidate\b",
        r"\bnearby\b",
        r"\bbased in\b",
        r"\boutstation\b",
        r"\brelocation\b",
        r"\bregional fit\b",
    ]

    def review(self, parsed_resume: ParsedResume, match_result: MatchResult) -> BiasResult:
        combined_reasoning = self._collect_reasoning_text(match_result)
        combined_reasoning_lower = combined_reasoning.lower()
        reasons: list[str] = []

        protected_inputs_used = sorted(
            set(match_result.scoring_inputs_used).intersection(PROTECTED_ATTRIBUTES)
        )
        if protected_inputs_used:
            reasons.append(
                "Protected attribute used in scoring inputs: "
                + ", ".join(protected_inputs_used)
            )

        if parsed_resume.name and parsed_resume.name.lower() in combined_reasoning_lower:
            reasons.append("Candidate name appears in decision reasoning.")

        if parsed_resume.location and parsed_resume.location.lower() in combined_reasoning_lower:
            reasons.append("Candidate location appears in decision reasoning.")

        for pattern in self.GENDER_PATTERNS:
            if re.search(pattern, combined_reasoning, flags=re.I):
                reasons.append("Gender-related term appears in decision reasoning.")
                break

        for pattern in self.LOCATION_PROXY_PATTERNS:
            if re.search(pattern, combined_reasoning, flags=re.I):
                reasons.append("Location proxy appears in decision reasoning.")
                break

        if reasons:
            return BiasResult(
                bias_risk="high",
                bias_flag=True,
                reasons=reasons,
                blocked=True,
                clearance_token=None,
            )

        clearance_seed = "|".join(
            [
                parsed_resume.candidate_id,
                match_result.job_id,
                str(match_result.match_score),
                ",".join(match_result.scoring_inputs_used),
            ]
        )
        clearance_token = "bias-clear-" + hashlib.sha1(
            clearance_seed.encode("utf-8")
        ).hexdigest()[:12]

        return BiasResult(
            bias_risk="low",
            bias_flag=False,
            reasons=["No protected attributes or proxy signals detected in scoring inputs or reasoning."],
            blocked=False,
            clearance_token=clearance_token,
        )

    def _collect_reasoning_text(self, match_result: MatchResult) -> str:
        text_items = [
            match_result.explanation,
            *match_result.matched_skills,
            *match_result.missing_skills,
            *match_result.matched_requirements,
            *match_result.missing_requirements,
        ]
        return " ".join(item for item in text_items if item)
