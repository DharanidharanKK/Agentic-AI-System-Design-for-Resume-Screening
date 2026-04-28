from __future__ import annotations

import json
from pathlib import Path

from orchestrator import HiringOrchestrator


def load_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> None:
    root = Path(__file__).resolve().parent
    sample_dir = root / "sample_data"
    jd_text = load_text(sample_dir / "sample_jd_1.txt")

    orchestrator = HiringOrchestrator()

    for resume_path in sorted(sample_dir.glob("sample_resume_*.txt")):
        print("=" * 100)
        print(f"Running pipeline for: {resume_path.name}")
        result = orchestrator.run(load_text(resume_path), jd_text)
        print(json.dumps(result, indent=2, ensure_ascii=True))
        print(f"Audit log written to: {result['audit_log_path']}")


if __name__ == "__main__":
    main()
