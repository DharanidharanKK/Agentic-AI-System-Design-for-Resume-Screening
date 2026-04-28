# Design Thinking Approach

This document explains the design thinking behind the implemented repository. It mirrors the assessment structure and connects each design step directly to the working agentic architecture in code.

## Step 1: Understand the Problem

The starting point was to treat resume screening as a human and business problem, not just a text-processing problem.

### Candidate reality

Candidates are affected when the first stage of hiring is slow, inconsistent, or biased. In high-volume recruiting, a strong candidate can be missed simply because a screener is overloaded or because the resume format is easier or harder to scan manually.

### HR reality

HR screeners are responsible for high-volume screening under tight delivery pressure. Their challenge is not only workload. It is the need to make consistent decisions across many roles while preserving fairness. That makes manual review both slow and difficult to audit.

### Business reality

The business risk is direct: delayed hiring, lost candidates, weaker placement outcomes, and increased compliance exposure if the organization cannot explain why a candidate was rejected or shortlisted.

### Design conclusion

This understanding led to a dual design objective:

- improve screening efficiency
- protect fairness and auditability

That is why the system was designed as a controlled agent pipeline rather than a single scoring script.

## Step 2: Define the Problem Statement

The problem statement had to be narrow enough to drive architecture decisions:

**"How Might We fairly and quickly screen high-volume IT resumes for HR screeners and candidates so that qualified applicants are shortlisted with consistent, explainable, and auditable decisions?"**

This statement shaped the build in three important ways:

- it focuses on screening, not fully autonomous hiring
- it includes both recruiter efficiency and candidate fairness
- it makes explainability and auditability part of the expected outcome

That framing is why the repository includes structured logging, explicit thresholds, and a mandatory bias gate rather than only a matching function.

## Step 3: Design the Agent Pipeline

The assessment explicitly asks for an orchestrator and specialized agents. That was also the right system design choice because the workflow naturally breaks into different decision responsibilities.

### Why an Orchestrator Agent was necessary

The Orchestrator Agent exists because control matters as much as scoring. It ensures the process always follows the same path:

`Resume -> Parsing -> JD Matching -> Bias Detection -> Shortlisting -> Audit Log / HR Review`

The orchestrator is not only a router. It is the governance layer. It checks pipeline state, blocks unsafe outcomes, and guarantees that the Bias Detection Agent cannot be skipped.

### Why the specialized agents were separated

Each agent solves a different part of the problem:

- **Resume Parsing Agent:** turns unstructured resume text into a structured candidate profile.
- **Job Description Matching Agent:** produces an explainable, deterministic match score.
- **Bias Detection Agent:** inspects scoring inputs and reasoning for protected-attribute influence.
- **Candidate Shortlisting Agent:** applies threshold policy to return shortlist, reject, or human_review.

Separating these responsibilities makes the system easier to reason about, test, and audit. It also reflects how real production systems are safer when policy checks are not merged into one opaque model.

### Why the implementation is rule-based

The prototype uses rule-based logic and lightweight text parsing instead of external models or paid APIs. This decision was intentional:

- the assessment requires a clear demonstration of thinking
- rule-based scoring is easy to inspect
- local execution makes the project reproducible
- deterministic output is better for explaining fairness controls

### Design conclusion

Step 3 resulted in a real agentic architecture, not a conceptual diagram. The repository code makes the orchestrator, the four specialized agents, and their handoffs explicit.

## Step 4: Define the Guardrails

This step focused on what the system must never be allowed to do.

### Why protected-attribute guardrails were made strict

The assessment clearly requires that the system must not reject based on name, gender, or location. That means fairness cannot be handled through a general guideline alone. It must be enforced in code.

That is why the implementation includes:

- a mandatory Bias Detection Agent
- a final guardrail check in the orchestrator
- blocking logic if protected language appears in reasoning

### Why threshold guardrails matter

Without hard thresholds, the system could become inconsistent or overconfident. The prototype therefore uses explicit thresholds for shortlist, manual review, and parse confidence. These thresholds are stored centrally in `config/thresholds.py` so the policy is visible and editable.

### Why bias-detector bypass prevention matters

In real workflows, the greatest risk is not only incorrect logic. It is operational shortcutting under pressure. That is why the shortlisting agent refuses to run without a bias result and the orchestrator treats missing bias output as a hard stop.

### Design conclusion

The guardrails define the character of the system:

- fair by design
- conservative when uncertain
- explicit about policy
- impossible to shortcut silently

## Step 5: Monitoring, Bias Drift & Explainability

The last design step was to make the system reviewable over time, not only runnable once.

### Why audit logging was required

The assessment requires that every shortlist and rejection be auditable for HR review. That requirement directly shaped the implementation of the JSONL audit logger, which records:

- parsed field summary
- match score
- bias result
- final decision
- reason codes
- explanation
- version metadata

This ensures that every decision can be reconstructed after the fact.

### Why explainability drove the architecture

Explainability is easier when each agent returns a structured output. That is why the project avoids opaque scoring and instead records:

- what the parser extracted
- what the matcher considered a strength or gap
- what the bias detector checked
- why the shortlisting agent chose its final outcome

The architecture itself supports explainability because each decision stage is separated and visible.

### Why bias drift was considered even in a local prototype

Although this repository is a local prototype, the design still accounts for production concerns such as bias drift. Over time, unfair patterns can emerge not only from explicit protected fields but also from proxy signals or shifting recruiter behavior. By logging structured decisions consistently, the system creates the evidence base needed for later fairness monitoring.

### Design conclusion

Step 5 turns the pipeline from a coding exercise into a responsible hiring system design. Monitoring, explainability, and auditability are built in from the beginning rather than added afterward.

## Final Design Rationale

The final repository reflects one central design principle:

**Automate repetitive screening work, but never automate away fairness, transparency, or HR accountability.**

That principle explains the full implementation:

- the Orchestrator Agent controls the workflow
- specialized agents keep responsibilities clear
- guardrails prevent unsafe automation
- audit logging preserves every decision for HR review

This is why the finished repository works as a credible final-round submission: it is not only structured well on paper, but also implemented as a runnable local prototype that demonstrates the intended agentic system clearly.
