# Workflow

## Task Routing

Use this decision path to choose the right capability quickly.

1. If the request is "understand the repo", "review the codebase", or "plan a refactor", start with `system-development.md`.
2. If the request is "define the environment", "design rewards", "choose RL algorithms", or "build training loops", read `reinforcement-learning.md`.
3. If the request is "model attacker and defender behavior", "define cyber states", or "build scenarios", read `cybersecurity-modeling.md`.
4. If the request is "analyze results", "write thesis sections", or "prepare figures and tables", read `research-writing.md`.
5. If the request is "review", "test", "validate", or "check scientific consistency", read `code-quality.md`.

## Request Handling Discipline

Apply these rules before designing or coding:

1. Start from the user's raw request, not from an assumed finished specification.
2. If ambiguity is non-critical, choose the most defensible interpretation and state it as an assumption.
3. If ambiguity changes architecture, experiment semantics, interfaces, or business outcomes, stop and ask for clarification.
4. Keep the solution inside the user's explicit target. Do not add adjacent business goals or alternate product paths.
5. Prefer the smallest complete and structurally correct solution. Reject patch stacks that preserve wrong architecture.
6. Add only necessary guards: input validation, state checks, invariant protection, and boundary handling.
7. Before presenting the solution, inspect the full chain: inputs, processing, state transitions, outputs, upstream dependencies, downstream consumers.
8. Mark every unverified dependency or assumption. Do not upgrade guesswork into fact.
9. After coding, test and review the implementation. If blocked, report the exact verification gap.

## End-to-End Sequence

For a new project or major redesign, work in this order:

1. Repository analysis
2. Modular architecture design
3. Attack-defense game modeling
4. Cyber environment abstraction
5. RL problem formulation
6. Training pipeline design
7. Experiment orchestration
8. Runtime and frontend contract design
9. Testing and verification
10. Experiment analysis and documentation

## Output Discipline

Prefer outputs that can be acted on immediately:

- a refactor plan with module boundaries
- a formal state/action/reward table
- a scenario schema
- an experiment matrix
- a testing checklist
- a chapter outline or thesis-ready draft
