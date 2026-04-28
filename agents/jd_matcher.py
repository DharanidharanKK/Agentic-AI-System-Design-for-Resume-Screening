from __future__ import annotations

from dataclasses import asdict, dataclass
import re

from agents.resume_parser import ParsedResume


@dataclass
class JobDescription:
    job_id: str
    role: str | None
    mandatory_skills: list[str]
    preferred_skills: list[str]
    minimum_experience_years: float
    education_requirement: str | None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass
class MatchResult:
    job_id: str
    match_score: int
    matched_skills: list[str]
    missing_skills: list[str]
    matched_requirements: list[str]
    missing_requirements: list[str]
    explanation: str
    score_breakdown: dict[str, float]
    mandatory_requirements_met: bool
    scoring_inputs_used: list[str]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class JDMatchingAgent:
    """Matches structured resumes against structured job descriptions."""

    def parse_job_description(self, jd_text: str) -> JobDescription:
        sections = {
            "mandatory_skills": [],
            "preferred_skills": [],
        }
        direct_fields: dict[str, str] = {}
        current_section: str | None = None

        section_names = {
            "mandatory skills": "mandatory_skills",
            "preferred skills": "preferred_skills",
        }

        field_names = {
            "job id": "job_id",
            "role": "role",
            "minimum experience years": "minimum_experience_years",
            "education requirement": "education_requirement",
        }

        for raw_line in jd_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            normalized_header = line.rstrip(":").strip().lower()

            if ":" in line:
                label, value = line.split(":", 1)
                normalized_label = label.strip().lower()
                if normalized_label in field_names:
                    direct_fields[field_names[normalized_label]] = value.strip()
                    current_section = None
                    continue

            if normalized_header in section_names:
                current_section = section_names[normalized_header]
                continue

            if current_section:
                sections[current_section].append(line.lstrip("-* ").strip())

        minimum_experience_years = 0.0
        if direct_fields.get("minimum_experience_years"):
            value = direct_fields["minimum_experience_years"]
            match = re.search(r"\d+(?:\.\d+)?", value)
            if match:
                minimum_experience_years = float(match.group(0))

        return JobDescription(
            job_id=direct_fields.get("job_id", "UNKNOWN-JOB"),
            role=direct_fields.get("role"),
            mandatory_skills=self._expand_items(sections["mandatory_skills"]),
            preferred_skills=self._expand_items(sections["preferred_skills"]),
            minimum_experience_years=minimum_experience_years,
            education_requirement=direct_fields.get("education_requirement"),
        )

    def extract_job_id(self, jd_text: str) -> str:
        job_description = self.parse_job_description(jd_text)
        return job_description.job_id

    def match(self, parsed_resume: ParsedResume, jd_text: str) -> MatchResult:
        job_description = self.parse_job_description(jd_text)

        resume_skills = parsed_resume.skills
        normalized_resume_skills = {self._normalize_term(skill): skill for skill in resume_skills}

        mandatory_matches, mandatory_missing = self._find_overlap(
            normalized_resume_skills, job_description.mandatory_skills
        )
        preferred_matches, preferred_missing = self._find_overlap(
            normalized_resume_skills, job_description.preferred_skills
        )

        mandatory_score = self._score_section(mandatory_matches, job_description.mandatory_skills, 50.0)
        preferred_score = self._score_section(preferred_matches, job_description.preferred_skills, 20.0)
        experience_score, experience_met = self._score_experience(
            parsed_resume.experience_years, job_description.minimum_experience_years
        )
        education_score, education_met = self._score_education(
            parsed_resume.education, job_description.education_requirement
        )

        match_score = int(round(mandatory_score + preferred_score + experience_score + education_score))

        matched_requirements: list[str] = []
        missing_requirements: list[str] = []

        for skill in mandatory_matches:
            matched_requirements.append(f"Mandatory skill matched: {skill}")
        for skill in mandatory_missing:
            missing_requirements.append(f"Mandatory skill missing: {skill}")

        if job_description.minimum_experience_years > 0:
            if experience_met:
                matched_requirements.append(
                    f"Experience requirement met: {parsed_resume.experience_years} years vs {job_description.minimum_experience_years} required"
                )
            else:
                missing_requirements.append(
                    f"Experience requirement not met: {parsed_resume.experience_years} years vs {job_description.minimum_experience_years} required"
                )

        if job_description.education_requirement:
            if education_met:
                matched_requirements.append("Education requirement met")
            else:
                missing_requirements.append(
                    f"Education requirement missing: {job_description.education_requirement}"
                )

        matched_skills = mandatory_matches + preferred_matches
        missing_skills = mandatory_missing + preferred_missing
        mandatory_requirements_met = not mandatory_missing and experience_met and education_met

        explanation = self._build_explanation(
            mandatory_matches=mandatory_matches,
            mandatory_missing=mandatory_missing,
            preferred_matches=preferred_matches,
            preferred_missing=preferred_missing,
            parsed_resume=parsed_resume,
            job_description=job_description,
            education_met=education_met,
            experience_met=experience_met,
        )

        return MatchResult(
            job_id=job_description.job_id,
            match_score=match_score,
            matched_skills=matched_skills,
            missing_skills=missing_skills,
            matched_requirements=matched_requirements,
            missing_requirements=missing_requirements,
            explanation=explanation,
            score_breakdown={
                "mandatory_skills": round(mandatory_score, 2),
                "preferred_skills": round(preferred_score, 2),
                "experience_alignment": round(experience_score, 2),
                "education_alignment": round(education_score, 2),
            },
            mandatory_requirements_met=mandatory_requirements_met,
            scoring_inputs_used=["skills", "experience", "education", "certifications"],
        )

    def _expand_items(self, lines: list[str]) -> list[str]:
        items: list[str] = []
        seen: set[str] = set()
        for line in lines:
            for part in re.split(r"[;,]", line):
                item = part.strip()
                if not item:
                    continue
                key = item.lower()
                if key not in seen:
                    seen.add(key)
                    items.append(item)
        return items

    def _normalize_term(self, term: str) -> str:
        normalized = term.lower().strip()
        normalized = normalized.replace("rest apis", "rest api")
        normalized = normalized.replace("restful api", "rest api")
        normalized = normalized.replace("nodejs", "node.js")
        normalized = normalized.replace("reactjs", "react")
        normalized = normalized.replace("postgresql", "postgres")
        normalized = re.sub(r"[^\w\s\+\#\.]", " ", normalized)
        normalized = re.sub(r"\s+", " ", normalized).strip()
        return normalized

    def _find_overlap(
        self, normalized_resume_skills: dict[str, str], jd_skills: list[str]
    ) -> tuple[list[str], list[str]]:
        matched: list[str] = []
        missing: list[str] = []
        for skill in jd_skills:
            normalized_skill = self._normalize_term(skill)
            if normalized_skill in normalized_resume_skills:
                matched.append(skill)
            else:
                missing.append(skill)
        return matched, missing

    def _score_section(
        self, matched_items: list[str], required_items: list[str], max_points: float
    ) -> float:
        if not required_items:
            return max_points
        return max_points * (len(matched_items) / len(required_items))

    def _score_experience(
        self, candidate_years: float, minimum_years: float
    ) -> tuple[float, bool]:
        if minimum_years <= 0:
            return 20.0, True
        if candidate_years <= 0:
            return 0.0, False
        ratio = min(candidate_years / minimum_years, 1.0)
        return 20.0 * ratio, candidate_years >= minimum_years

    def _score_education(
        self, education: list[str], requirement: str | None
    ) -> tuple[float, bool]:
        if not requirement:
            return 10.0, True
        normalized_requirement = self._normalize_term(requirement)
        normalized_education = " ".join(self._normalize_term(item) for item in education)

        keywords = []
        if "bachelor" in normalized_requirement or "b.tech" in normalized_requirement:
            keywords.extend(["bachelor", "b tech", "btech", "be ", "b.e", "engineering"])
        if "computer science" in normalized_requirement:
            keywords.extend(["computer science", "cse"])
        if "related" in normalized_requirement:
            keywords.extend(["information technology", "software", "engineering"])

        matched = any(keyword in normalized_education for keyword in keywords) or (
            normalized_requirement in normalized_education
        )
        return (10.0 if matched else 0.0), matched

    def _build_explanation(
        self,
        mandatory_matches: list[str],
        mandatory_missing: list[str],
        preferred_matches: list[str],
        preferred_missing: list[str],
        parsed_resume: ParsedResume,
        job_description: JobDescription,
        education_met: bool,
        experience_met: bool,
    ) -> str:
        explanation_parts = [
            f"Matched {len(mandatory_matches)}/{len(job_description.mandatory_skills)} mandatory skills",
            f"Matched {len(preferred_matches)}/{len(job_description.preferred_skills)} preferred skills",
        ]

        if mandatory_matches:
            explanation_parts.append(f"Mandatory strengths: {', '.join(mandatory_matches)}")
        if mandatory_missing:
            explanation_parts.append(f"Mandatory gaps: {', '.join(mandatory_missing)}")
        if preferred_missing:
            explanation_parts.append(f"Preferred gaps: {', '.join(preferred_missing)}")

        explanation_parts.append(
            f"Experience alignment: {parsed_resume.experience_years} years against {job_description.minimum_experience_years} required"
        )
        explanation_parts.append(
            "Education requirement met" if education_met else "Education requirement not met"
        )
        explanation_parts.append(
            "Mandatory requirements met" if experience_met and not mandatory_missing else "Mandatory requirements incomplete"
        )

        return ". ".join(explanation_parts) + "."
