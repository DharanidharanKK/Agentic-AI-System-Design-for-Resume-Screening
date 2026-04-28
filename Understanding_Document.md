# Agentic AI System Design for Resume Screening

This submission presents a working local prototype of a fair, auditable, agentic AI screening system for a high-volume IT recruitment firm. The system is designed for the assessment scenario in which HR teams manually review 3,000+ resumes every month across 50+ open roles, leading to delayed hiring, inconsistent screening, and the risk of missing strong candidates.

The proposed solution is a practical multi-agent pipeline with:

- one Orchestrator Agent
- one Resume Parsing Agent
- one Job Description Matching Agent
- one Bias Detection Agent
- one Candidate Shortlisting Agent
- a local audit logging layer for HR review

The implementation is intentionally transparent and reproducible. It uses rule-based logic, local files, and deterministic thresholds so every decision can be explained and reviewed.

## 1. Understand the Problem

### Who is affected

The problem affects three main groups:

- **Candidates**, whose opportunities depend on fast and fair resume review.
- **HR screeners**, who must process very large volumes of resumes without losing consistency.
- **The business**, which depends on fast, accurate shortlisting to reduce time-to-hire and improve placement quality.

### Candidate pain

- Qualified candidates may be overlooked because manual screening becomes inconsistent under high volume.
- Resume formatting, writing style, or reviewer fatigue can influence outcomes more than actual job fit.
- Delayed review increases the chance that good candidates accept another offer first.
- A rejection with no explanation reduces trust in the hiring process.
- Candidates from non-traditional backgrounds may be missed if screeners rely too heavily on familiar employers, locations, or resume patterns.

### HR pain

- Reviewing 3,000+ resumes across 50+ roles creates decision fatigue and slows response times.
- Recruiters spend too much time on repetitive filtering instead of judgment-heavy work such as final screening, candidate engagement, and coordination with hiring managers.
- Different recruiters may interpret the same job requirements differently, which leads to inconsistent screening quality.
- Manual decisions are hard to audit later because evidence and reasoning are often not captured in a structured format.
- HR teams face compliance and reputation risk if unconscious bias affects decisions.

### Business pain

- A 45-day time-to-hire is too slow for competitive IT hiring.
- Delayed screening increases candidate drop-off and reduces fill rate.
- Missing qualified candidates lowers placement quality and damages client trust.
- Manual screening does not scale efficiently as hiring demand grows.
- Poor auditability creates legal, governance, and reputational risk.

### Human cost

- Strong candidates lose real career opportunities because of process inefficiency rather than lack of skill.
- Recruiters face burnout and reduced confidence in their decisions.
- Hiring managers wait longer for qualified talent, which slows delivery and increases pressure on existing teams.

### Business risk

- Time-to-hire remains high and candidate conversion worsens.
- False rejections increase because overloaded screeners miss relevant qualifications.
- Revenue is lost when good candidates are not surfaced in time.
- Fairness issues become harder to detect or defend if decisions are not logged clearly.

## 2. Define the Problem Statement

**"How Might We fairly and quickly screen high-volume IT resumes for HR screeners and candidates so that qualified applicants are shortlisted with consistent, explainable, and auditable decisions?"**

This statement is focused on the first-stage resume screening problem, not end-to-end autonomous hiring. It explicitly balances efficiency and fairness while making auditability a required outcome rather than a secondary feature.

## 3. Design the Agent Pipeline

The system is designed as a true agentic pipeline. Each specialized agent performs one bounded responsibility, and the Orchestrator Agent manages flow, state, guardrails, and logging. This design is more reliable and auditable than a single model that parses, scores, and decides in one step.

## Agentic AI Model Architecture

The working implementation uses the following sequence:

`Resume -> Parsing -> JD Matching -> Bias Detection -> Shortlisting -> Audit Log / HR Review`

Every application is processed as a case with a candidate ID and job ID. The orchestrator collects outputs from each agent and builds a final decision object that includes all intermediate steps.

### 3.1 Orchestrator Agent

**Role**

The Orchestrator Agent is the control layer of the system. It is the only component allowed to call the other agents in sequence.

**Input**

- raw resume text
- job description text

**Output**

- final pipeline result containing every agent output
- final decision: shortlist, reject, or human_review
- audit-ready decision object

**Responsibility**

- enforce the exact pipeline order
- validate that each agent returns structured output
- prevent bias detector bypass
- enforce threshold and safety guardrails
- stop safely if any step fails
- create the final decision record for HR review

**Tools/models used**

- Python workflow logic
- structured state tracking
- guardrail checks
- local JSON audit logger

**What happens if it fails**

If the orchestrator detects a malformed pipeline state, missing bias result, or guardrail violation, it stops the automated flow safely and routes the case to `human_review`.

**How it communicates to the next agent**

The orchestrator passes structured Python objects between agents. Agents do not call each other directly.

### 3.2 Resume Parsing Agent

**Role**

The Resume Parsing Agent converts plain-text resumes into a structured candidate profile.

**Input**

- plain-text resume

**Output**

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
- experience years
- parse confidence

**Responsibility**

- extract key candidate fields
- normalize list-style sections such as skills and certifications
- handle missing fields safely
- compute parsing confidence for downstream guardrails

**Tools/models used**

- regular expressions
- section parsing logic
- deterministic field extraction

**What happens if it fails**

If critical parse data is missing or parsing confidence falls below the safe threshold, the orchestrator blocks automation and routes the case to `human_review`.

**How it communicates to the next agent**

It returns a structured `ParsedResume` object to the orchestrator, which then passes that object to the Job Description Matching Agent.

### 3.3 Job Description Matching Agent

**Role**

The Job Description Matching Agent measures candidate-job fit using transparent, rule-based scoring.

**Input**

- structured parsed resume
- job description text

**Output**

- `match_score` from 0 to 100
- matched skills
- missing skills
- matched requirements
- missing requirements
- explanation
- score breakdown

**Responsibility**

- parse mandatory and preferred job requirements
- compare those requirements against the candidate profile
- score skill overlap
- score experience alignment
- score education alignment
- produce an explanation that HR can inspect

**Tools/models used**

- deterministic text parsing
- rules-based scoring
- skill normalization

**What happens if it fails**

If the match result is malformed or produces an invalid score, the orchestrator stops the pipeline safely.

**How it communicates to the next agent**

It returns a structured `MatchResult` object to the orchestrator, which passes that result to the Bias Detection Agent.

### 3.4 Bias Detection Agent

**Role**

The Bias Detection Agent is the fairness gate of the system. It must always run before shortlisting.

**Input**

- parsed resume
- match result and explanation

**Output**

- `bias_risk`
- `bias_flag`
- `reasons`
- `blocked`
- `clearance_token`

**Responsibility**

- inspect scoring inputs and reasoning fields
- detect whether protected attributes or proxy signals appear in the decision path
- block decisions if name, gender, or location influence the reasoning
- provide a clearance token for safe downstream automation

**Tools/models used**

- protected-attribute pattern checks
- reasoning inspection
- deterministic proxy detection rules

**What happens if it fails**

If the bias detector fails, returns no result, or flags a protected-attribute issue, the orchestrator does not allow an automated shortlist or rejection to proceed.

**How it communicates to the next agent**

It returns a `BiasResult` object to the orchestrator. Only bias-cleared cases may be passed to the Candidate Shortlisting Agent.

### 3.5 Candidate Shortlisting Agent

**Role**

The Candidate Shortlisting Agent produces the final automated recommendation.

**Input**

- match result
- bias result
- parse confidence

**Output**

- `decision`
- `reason_codes`
- `explanation`
- `threshold_used`

**Responsibility**

- shortlist only when the score is above threshold and bias is clear
- reject only when the score is below threshold and no fairness issue blocks automation
- route uncertain or blocked cases to `human_review`

**Tools/models used**

- threshold policy rules
- deterministic decision logic

**What happens if it fails**

If no bias result is provided, the agent raises a guardrail error and the pipeline stops safely. This prevents bias-check bypass.

**How it communicates to the next agent**

It returns a structured decision to the orchestrator, which writes the final outcome to the audit log and exposes it for HR review.

### 3.6 End-to-End Agent Flow

1. The Orchestrator Agent receives a resume and a job description.
2. The Resume Parsing Agent extracts structured candidate information.
3. The Orchestrator Agent validates parsing confidence and critical fields.
4. The Job Description Matching Agent calculates a transparent match score.
5. The Bias Detection Agent reviews the decision path for protected-attribute risk.
6. The Candidate Shortlisting Agent returns `shortlist`, `reject`, or `human_review`.
7. The Orchestrator Agent enforces final guardrails and logs the result for HR review.

This makes the system explicitly agentic: each agent has a specialized task, while the orchestrator manages state, sequencing, and governance.

## 4. Define the Guardrails

The system implements non-negotiable guardrails directly in code.

### Must never do statements

- The system must never reject a candidate because of name, gender, or location.
- The system must never use protected attributes in scoring logic.
- The system must never shortlist below the minimum match threshold.
- The system must never bypass the Bias Detection Agent.
- The system must never allow an automated rejection when parsing confidence is too low.
- The system must never produce an unlogged shortlist or rejection.

### Hard stops

- stop if bias detection does not run
- stop if bias detector returns no result
- stop if parsing confidence is below the safe threshold
- stop if skills or experience are missing from the parsed resume
- stop if a shortlist is attempted below the minimum score
- stop if protected-attribute language appears in automated reasoning
- stop if pipeline state is malformed

### Thresholds

The prototype uses simple, editable thresholds stored in `config/thresholds.py`:

- shortlist threshold: `75`
- manual review threshold: `65`
- minimum parse confidence: `0.85`
- acceptable bias risk: `low`

### Human review triggers

- low parse confidence
- missing critical parse data
- bias detector block
- bias detector failure
- borderline score in the review range
- malformed or incomplete pipeline result

### Immutable rules

- bias detection must happen before shortlisting
- protected attributes must not appear in scoring inputs or explanations
- the orchestrator is the only component allowed to sequence the agents
- every pipeline run must be logged
- every final decision must include reason codes and explanation

### Why these guardrails are non-negotiable

Resume screening is a fairness-sensitive decision point. If the system can reject using protected attributes, shortlist weak candidates below threshold, or skip bias detection to move faster, then automation increases risk instead of reducing it. These guardrails ensure that the local prototype demonstrates both fairness and operational discipline.

## 5. Monitoring, Bias Drift & Explainability

The monitoring layer is implemented as a local JSONL audit log designed for HR inspection.

### What is logged

Every run stores:

- timestamp
- candidate ID
- job ID
- pipeline status
- parsed fields summary
- match score
- bias result
- final decision
- reason codes
- explanation
- guardrails triggered
- version metadata

This makes every shortlist, rejection, or human-review case traceable.

### What alerts trigger

In a production version, the following should trigger alerts:

- bias detector not executed
- bias detector returns blocked
- repeated parse-confidence failures
- shortlisting attempts below threshold
- unusual spikes in rejection rate
- repeated human-review routing for a single role type

Even in this local prototype, these same conditions are represented as structured audit outcomes.

### How bias drift is detected

For a production deployment, bias drift should be monitored over time by checking whether rejection or shortlisting decisions begin to correlate with protected attributes in a secure compliance environment. This can include:

- comparing selection rates across monitored groups
- tracking false rejection patterns
- reviewing whether reasoning starts to reference proxy signals such as location-based language
- auditing whether recruiter overrides are concentrated around specific candidate groups

The local prototype demonstrates the core control point by explicitly blocking protected-attribute language in the decision path.

### How fairness is monitored over time

The implemented architecture supports fairness monitoring because:

- reasoning is structured and inspectable
- scoring inputs are explicit
- bias detection is mandatory
- all outcomes are logged consistently

This creates the data needed for later fairness dashboards and drift analysis.

### How decisions remain explainable and auditable

The system remains explainable because:

- the parser returns explicit extracted fields
- the matcher returns a deterministic score breakdown
- the bias detector states why a case was blocked or cleared
- the shortlisting agent returns reason codes and thresholds used
- the orchestrator preserves all intermediate outputs in the final decision object

This makes the result auditable for HR review, not just technically reproducible.

### Success metrics

- **Time-to-shortlist:** in a scaled deployment, first screening recommendation under 24 hours.
- **Fairness parity:** no decision correlation with protected attributes in monitored audits.
- **Human override rate:** low after calibration, with overrides reviewed for fairness or scoring issues.
- **Audit completeness:** 100 percent of pipeline runs logged with structured fields.
- **False rejection rate:** monitored through manual QA sampling and recruiter review.

This design solves the assessment problem with a practical local prototype. It uses an orchestrator and specialized agents to improve speed and consistency while enforcing fairness guardrails and preserving full auditability for HR review.
