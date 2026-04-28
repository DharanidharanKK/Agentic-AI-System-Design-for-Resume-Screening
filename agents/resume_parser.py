from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import re


SECTION_NAMES = {
    "education": "education",
    "skills": "skills",
    "experience": "experience",
    "projects": "projects",
    "certifications": "certifications",
}

DIRECT_FIELD_NAMES = {
    "candidate id": "candidate_id",
    "name": "name",
    "email": "email",
    "phone": "phone",
    "location": "location",
}


@dataclass
class ParsedResume:
    candidate_id: str
    name: str | None
    email: str | None
    phone: str | None
    education: list[str]
    skills: list[str]
    experience: list[str]
    projects: list[str]
    certifications: list[str]
    location: str | None
    experience_years: float
    parse_confidence: float
    missing_fields: list[str]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def summary(self) -> dict[str, object]:
        return {
            "candidate_id": self.candidate_id,
            "has_name": bool(self.name),
            "has_email": bool(self.email),
            "has_phone": bool(self.phone),
            "education_count": len(self.education),
            "skills_count": len(self.skills),
            "experience_entries": len(self.experience),
            "projects_count": len(self.projects),
            "certifications_count": len(self.certifications),
            "has_location": bool(self.location),
            "experience_years": self.experience_years,
            "parse_confidence": self.parse_confidence,
            "missing_fields": self.missing_fields,
        }


class ResumeParsingAgent:
    """Parses plain-text resumes into a structured profile."""

    def parse(self, resume_text: str) -> ParsedResume:
        direct_fields, sections = self._collect_fields_and_sections(resume_text)

        email = direct_fields.get("email") or self._extract_email(resume_text)
        phone = direct_fields.get("phone") or self._extract_phone(resume_text)

        education = self._clean_lines(sections["education"])
        skills = self._parse_skill_lines(sections["skills"])
        experience = self._clean_lines(sections["experience"])
        projects = self._clean_lines(sections["projects"])
        certifications = self._clean_lines(sections["certifications"])

        explicit_candidate_id = direct_fields.get("candidate_id")
        candidate_id = explicit_candidate_id or self._generate_candidate_id(
            direct_fields.get("name"), email, resume_text
        )

        missing_fields = self._detect_missing_fields(
            explicit_candidate_id,
            direct_fields.get("name"),
            email,
            phone,
            education,
            skills,
            experience,
            projects,
            certifications,
            direct_fields.get("location"),
        )
        parse_confidence = self._calculate_parse_confidence(missing_fields)
        experience_years = self._extract_experience_years(experience, resume_text)

        return ParsedResume(
            candidate_id=candidate_id,
            name=direct_fields.get("name"),
            email=email,
            phone=phone,
            education=education,
            skills=skills,
            experience=experience,
            projects=projects,
            certifications=certifications,
            location=direct_fields.get("location"),
            experience_years=experience_years,
            parse_confidence=parse_confidence,
            missing_fields=missing_fields,
        )

    def _collect_fields_and_sections(
        self, resume_text: str
    ) -> tuple[dict[str, str], dict[str, list[str]]]:
        direct_fields: dict[str, str] = {}
        sections = {name: [] for name in SECTION_NAMES.values()}
        current_section: str | None = None

        for raw_line in resume_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            normalized_header = line.rstrip(":").strip().lower()

            if ":" in line:
                label, value = line.split(":", 1)
                normalized_label = label.strip().lower()
                if normalized_label in DIRECT_FIELD_NAMES:
                    direct_fields[DIRECT_FIELD_NAMES[normalized_label]] = value.strip()
                    current_section = None
                    continue

            if normalized_header in SECTION_NAMES:
                current_section = SECTION_NAMES[normalized_header]
                continue

            if current_section:
                sections[current_section].append(line)

        return direct_fields, sections

    def _clean_lines(self, lines: list[str]) -> list[str]:
        cleaned: list[str] = []
        for line in lines:
            text = line.lstrip("-* ").strip()
            if text:
                cleaned.append(text)
        return cleaned

    def _parse_skill_lines(self, lines: list[str]) -> list[str]:
        skills: list[str] = []
        seen: set[str] = set()
        for line in self._clean_lines(lines):
            for item in re.split(r"[;,]", line):
                skill = item.strip()
                if not skill:
                    continue
                key = skill.lower()
                if key not in seen:
                    seen.add(key)
                    skills.append(skill)
        return skills

    def _extract_email(self, text: str) -> str | None:
        match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", text)
        return match.group(0) if match else None

    def _extract_phone(self, text: str) -> str | None:
        match = re.search(r"(\+?\d[\d\s-]{7,}\d)", text)
        return match.group(1).strip() if match else None

    def _generate_candidate_id(
        self, name: str | None, email: str | None, resume_text: str
    ) -> str:
        seed = email or name or resume_text[:100]
        digest = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:8].upper()
        return f"CAND-GEN-{digest}"

    def _detect_missing_fields(
        self,
        explicit_candidate_id: str | None,
        name: str | None,
        email: str | None,
        phone: str | None,
        education: list[str],
        skills: list[str],
        experience: list[str],
        projects: list[str],
        certifications: list[str],
        location: str | None,
    ) -> list[str]:
        field_map = {
            "candidate_id": explicit_candidate_id,
            "name": name,
            "email": email,
            "phone": phone,
            "education": education,
            "skills": skills,
            "experience": experience,
            "projects": projects,
            "certifications": certifications,
            "location": location,
        }
        missing: list[str] = []
        for key, value in field_map.items():
            if value is None:
                missing.append(key)
            elif isinstance(value, list) and not value:
                missing.append(key)
            elif isinstance(value, str) and not value.strip():
                missing.append(key)
        return missing

    def _calculate_parse_confidence(self, missing_fields: list[str]) -> float:
        total_fields = 10
        present_fields = total_fields - len(missing_fields)
        return round(present_fields / total_fields, 2)

    def _extract_experience_years(
        self, experience_lines: list[str], resume_text: str
    ) -> float:
        source_text = "\n".join(experience_lines) or resume_text
        matches = re.findall(r"(\d+(?:\.\d+)?)\+?\s+years?", source_text, flags=re.I)
        if not matches:
            return 0.0
        return round(max(float(value) for value in matches), 1)
