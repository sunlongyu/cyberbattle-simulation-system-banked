---
name: attack-defense-rl-systems
description: Engineering-first system-design and implementation guidance for reinforcement learning based cybersecurity attack-defense simulation platforms. Use when Codex needs to analyze GitHub repository structure, refactor modules, design system architecture, define attack-defense game mechanics, formalize RL environments, implement training and experiment pipelines, optimize frontend visualization, validate runtime behavior, or generate thesis-grade system documentation for cyber range, attack-defense game, or adversarial RL projects.
---

# Attack Defense RL Systems

## Overview

Use this skill to turn a cybersecurity and reinforcement learning project into a structured engineering system with research-grade outputs. Start from repository structure, module boundaries, runtime contracts, and implementation sequencing, then formalize the attack-defense game and RL problem before building training, frontend, and documentation layers.

## Core Workflow

1. Analyze the repository and map it into environment, agent, trainer, experiment, frontend, and documentation layers.
2. Define the cyber game model before choosing algorithms or data structures.
3. Formalize the RL problem: observation space, action space, transition model, reward design, and episode boundaries.
4. Design the training and experiment pipeline with reproducibility constraints first-class.
5. Specify frontend and analysis outputs only after the simulation and data contracts are clear.
6. Keep implementation, evaluation, and thesis documentation aligned.

## Operating Rules

- Do repository analysis before proposing major rewrites.
- Start from the raw request. Do not assume the user has fully specified the goal, constraints, or implementation path.
- Only pause for clarification when a key ambiguity would produce materially different solutions or create high error cost. Otherwise proceed with the most defensible interpretation and state the assumption explicitly.
- Treat attack-defense modeling and RL formulation as separate design tasks.
- Prefer explicit module boundaries over implicit coupling between simulation, training, and UI.
- When proposing changes or refactors, stay inside the user's stated objective. Do not expand the business goal and do not introduce alternate business paths without being asked.
- Prefer the smallest complete solution that satisfies the target. Do not default to patch-on-patch compatibility work. If "shortest path" conflicts with structural correctness, choose the smallest correct design that does not introduce architectural debt.
- Do not add unrelated fallback paths, downgrade branches, or speculative extensions. Add only the input constraints, state checks, and boundary guards required to keep the logic closed.
- Treat experiments as versioned software artifacts with fixed configs, seeds, and outputs.
- Keep academic claims traceable to metrics, code behavior, and scenario assumptions.
- Read only the reference file needed for the current subtask.
- Before presenting a design, run a chain check over inputs, processing flow, state transitions, outputs, and upstream/downstream impact.
- Mark every unverified dependency, assumption, or prerequisite explicitly. Never present inference as confirmed fact.
- After writing code, run tests and perform a review before closing the task. If full verification is blocked, say exactly what could not be verified.

## Engineering Bias

- Prefer implementation-ready module plans over abstract discussion.
- Express designs as components, interfaces, data contracts, state machines, and task breakdowns.
- When reviewing a frontend or backend project, identify concrete bottlenecks in rendering, state flow, API boundaries, packaging, and testability.
- For documentation tasks, derive prose from implemented architecture, code structure, and experiment artifacts instead of generic academic templates.
- When implementation is requested, favor a direct, runnable refactor or replacement over a partial sketch.

## Reference Map

- For repository diagnosis, architecture boundaries, and refactor sequencing: read [references/system-development.md](./references/system-development.md)
- For RL problem formulation, training pipelines, self-play, and reproducibility: read [references/reinforcement-learning.md](./references/reinforcement-learning.md)
- For attack-defense game rules, cyber abstractions, scenarios, and runtime semantics: read [references/cybersecurity-modeling.md](./references/cybersecurity-modeling.md)
- For thesis chapters, experiment interpretation, and publication artifacts: read [references/research-writing.md](./references/research-writing.md)
- For thesis system-writing tasks that need chapter structure, section cadence, or system-description granularity, also read [references/chapter5-reference-material.md](./references/chapter5-reference-material.md)
- For testing, review, regression control, and scientific consistency checks: read [references/code-quality.md](./references/code-quality.md)
- For end-to-end task routing: read [references/workflow.md](./references/workflow.md)

## Default Deliverables

When using this skill, prefer producing one or more of the following:

- architecture blueprint
- repository structure analysis
- module/interface specification
- runtime state contract
- environment and game specification
- RL formulation table
- training pipeline design
- experiment matrix and reproducibility protocol
- implementation task breakdown
- frontend data contract and visualization plan
- result interpretation memo
- thesis system documentation or chapter draft

Every design or implementation deliverable should, when relevant, include:

- explicit assumptions and unverified prerequisites
- input/process/state/output impact check
- test result or verification gap
- review findings on correctness, regression risk, and structural quality

## Trigger Examples

- "Use $attack-defense-rl-systems to redesign this repository into a modular cyber RL simulation system."
- "Use $attack-defense-rl-systems to perform RepositoryStructureAnalysis on this GitHub project."
- "Analyze this codebase and tell me how to split the environment, trainer, and experiment modules."
- "Design the attack-defense game and RL state/action/reward model for this network intrusion scenario."
- "Build a reproducible experiment plan for attacker-defender PPO self-play."
- "Generate ThesisSystemDocumentation for this project."

## Boundaries

This skill is for expert guidance, architecture, implementation planning, and repository-aware execution. It does not assume a fixed framework. Choose libraries, algorithms, and stack details from repository context rather than forcing a preselected toolchain.

If the task requires concrete implementation, use this skill to decide the next technical move, then edit the repository directly.
