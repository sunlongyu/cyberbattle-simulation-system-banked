# Code Quality

## Core Skills

### Verification, Testing, and Evaluation Strategist

Purpose:
Define tests that protect environment correctness, training reliability, and experiment validity.

When To Use:
Use when adding modules, refactoring core logic, or preparing research-grade outputs.

Inputs:
- subsystem scope
- known risks
- quality targets

Process:
1. Identify correctness and validity risks.
2. Partition tests into unit, integration, runtime, and experiment checks.
3. Add deterministic fixtures and seed control.
4. Define CI gates for regression prevention.

Outputs:
- testing strategy
- test matrix
- CI recommendations

Tools Required:
- test runner
- python execution

Example Usage:
"Design a test plan for reward logic, transition integrity, and experiment reproducibility."

### Code Review and Scientific Consistency Auditor

Purpose:
Review changes for software bugs, architectural regressions, and mismatch between theory, metrics, and implementation.

When To Use:
Use on pull requests, large refactors, or before reporting results externally.

Inputs:
- changed files
- expected behavior
- architecture or methodology references

Process:
1. Inspect diffs for correctness and side effects.
2. Verify alignment with game model and RL formulation.
3. Flag missing tests, brittle abstractions, and misleading metrics.
4. Prioritize findings by severity and research impact.

Outputs:
- prioritized review findings
- test gaps
- consistency issues

Tools Required:
- git
- diff inspection
- test runner

Example Usage:
"Review this training pipeline refactor for bugs and scientific consistency problems."
