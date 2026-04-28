# Agentic AI System Design for Resume Screening

## Project Overview

This repository is a working local prototype for the final-round assessment at Novintix, **Agentic AI System Design | Candidate Assessment**. It implements a fair, auditable, multi-agent hiring workflow for a high-volume IT recruitment scenario where 3,000+ resumes arrive every month across 50+ open roles.

The prototype is intentionally local-first:

- no paid APIs
- no internet dependency
- no secret keys
- Windows-friendly Python project
- deterministic rule-based logic for transparency

The goal is to demonstrate an end-to-end agentic pipeline that is runnable, explainable, and aligned to the assessment guardrails.

## Problem Statement

**How Might We fairly and quickly screen high-volume IT resumes for HR screeners and candidates so that qualified applicants are shortlisted with consistent, explainable, and auditable decisions?**

This project solves the screening bottleneck without turning hiring into a black box. It improves consistency and speed while protecting fairness and HR accountability.

## Repository Structure

```text
project-root/
|-- agents/
|   |-- __init__.py
|   |-- resume_parser.py
|   |-- jd_matcher.py
|   |-- bias_detector.py
|   `-- shortlisting_agent.py
|-- orchestrator/
|   |-- __init__.py
|   `-- orchestrator.py
|-- monitoring/
|   |-- __init__.py
|   `-- audit_logger.py
|-- config/
|   |-- __init__.py
|   `-- thresholds.py
|-- sample_data/
|   |-- sample_resume_1.txt
|   |-- sample_resume_2.txt
|   `-- sample_jd_1.txt
|-- tests/
|   `-- test_pipeline.py
|-- main.py
|-- requirements.txt
|-- .env.example
|-- .gitignore
|-- README.md
|-- Understanding_Document.md
`-- Design_Thinking_Approach.md
```

## Agentic Architecture

The project implements a real agentic pipeline with one orchestrator and four specialized agents.

```text
Resume -> Parsing -> JD Matching -> Bias Detection -> Shortlisting -> Audit Log / HR Review
```

### Orchestrator Agent

The orchestrator is the only component allowed to call agents in sequence. It:

- creates and tracks pipeline state
- enforces the exact agent order
- validates outputs from each step
- blocks malformed or unsafe decisions
- prevents bias detector bypass
- logs every final decision for HR review

### Resume Parsing Agent

The parser reads plain-text resumes and extracts:

- candidate ID
- name
- email
- phone
- education
- skills
- experience
- projects
- certifications
- location

It also computes parse confidence and handles missing fields safely.

### Job Description Matching Agent

The matcher compares the parsed resume with the job description using transparent rule-based scoring:

- mandatory skill overlap
- preferred skill overlap
- experience alignment
- education alignment

It returns:

- `match_score`
- `matched_skills`
- `missing_skills`
- `matched_requirements`
- `missing_requirements`
- `explanation`

### Bias Detection Agent

The bias detector is mandatory and always runs before shortlisting. It inspects scoring inputs and reasoning text to ensure that protected attributes or their proxies are not influencing the decision path.

Protected attributes guarded:

- name
- gender
- location

It returns:

- `bias_risk`
- `bias_flag`
- `reasons`
- `blocked`
- `clearance_token`

### Candidate Shortlisting Agent

The shortlisting agent converts the score and bias outcome into one of three outcomes:

- `shortlist`
- `reject`
- `human_review`

It only shortlists when:

- the bias detector has cleared the case
- the bias risk is acceptable
- parse confidence is safe
- the match score meets threshold
- mandatory requirements are met

## Agent Responsibilities

| Agent | Input | Output | Primary responsibility |
| --- | --- | --- | --- |
| Resume Parsing Agent | raw resume text | structured resume profile | Extract job-relevant candidate data safely |
| JD Matching Agent | parsed resume + JD text | scorecard and explanation | Measure candidate-job fit deterministically |
| Bias Detection Agent | parsed resume + match result | fairness risk assessment | Block protected-attribute leakage and proxy bias |
| Candidate Shortlisting Agent | match result + bias result | shortlist/reject/human review | Apply thresholds and final recommendation policy |
| Orchestrator Agent | all step outputs | final pipeline result | Control sequence, guardrails, and audit trail |

## Guardrails

The implementation enforces the assessment guardrails directly in code.

### Hard rules

- The system never rejects a candidate because of name, gender, or location.
- The system never shortlists below the minimum match score.
- The system never allows shortlisting without a completed bias check.
- The system never allows the bias detector to be bypassed.
- The system stops safely if parsing confidence is too low or critical parse data is missing.
- The system logs every shortlist, rejection, and human-review decision.

### Thresholds

Defined in [config/thresholds.py](./config/thresholds.py):

- shortlist threshold: `75`
- manual review threshold: `65`
- minimum parse confidence: `0.85`
- acceptable bias risk: `low`

## Monitoring

Every pipeline run is logged to local JSONL via the audit logger.

The log entry includes:

- timestamp
- candidate ID
- job ID
- parsed fields summary
- match score
- bias result
- final decision
- reason codes
- explanation
- version metadata

Logs are stored in `logs/audit_log.jsonl` by default and are structured for HR inspection.

## Explainability

This prototype is intentionally explainable:

- scoring is deterministic and rule-based
- each agent returns structured output
- the matcher explains strengths and gaps
- the bias detector explains why it blocked or cleared a case
- the shortlisting agent records reason codes and thresholds used
- the final result contains outputs from every agent

## How to Run Locally

### 1. Create a virtual environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
pip install -r requirements.txt
```

### 3. Run the demo pipeline

```powershell
python main.py
```

The demo runs both sample resumes against the sample job description and prints the full structured decision for each candidate.

### 4. Run the test suite

```powershell
python -m pytest
```

## Sample Output

Example structure returned by the orchestrator:

```json
{
  "candidate_id": "CAND-001",
  "job_id": "JOB-BE-001",
  "final_decision": "shortlist",
  "reason_codes": [
    "MATCH_THRESHOLD_MET",
    "MANDATORY_REQUIREMENTS_MET"
  ],
  "match_result": {
    "match_score": 100
  },
  "bias_result": {
    "bias_flag": false,
    "bias_risk": "low",
    "blocked": false
  }
}
```

## Success Metrics

The design is aligned to production-style evaluation metrics:

- **Time-to-shortlist:** target under 24 hours in a real deployment
- **Fairness parity:** no adverse selection correlation with protected attributes
- **Human override rate:** low and explainable after tuning
- **Audit completeness:** 100 percent of decisions logged
- **False rejection rate:** monitored through QA review and bias drift checks

## Documentation

- [Understanding_Document.md](./Understanding_Document.md): full submission narrative aligned to the assessment steps
- [Design_Thinking_Approach.md](./Design_Thinking_Approach.md): design-thinking rationale behind the implemented architecture

## Final Takeaway

This repository is a credible local prototype of an agentic hiring system, not just a concept note. It shows the full orchestrated flow, enforces fairness guardrails, prevents bias-check bypass, logs every decision, and remains simple enough to run and inspect locally in VS Code on Windows.
