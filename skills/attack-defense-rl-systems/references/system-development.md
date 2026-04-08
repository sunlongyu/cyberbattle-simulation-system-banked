# System Development

## Core Skills

### RepositoryStructureAnalysis

Purpose:
Analyze the structure of a GitHub repository and convert the observed layout into an engineering map of modules, dependencies, entry points, and refactor opportunities.

When To Use:
Use when onboarding to an unfamiliar repository, before refactoring, before splitting frontend and backend responsibilities, or when the project structure has grown organically and lacks clean boundaries.

Inputs:
- repository root or cloned project path
- branch or revision scope
- target product direction

Process:
1. Read top-level folders, manifests, scripts, and entry points.
2. Identify build, runtime, UI, service, data, and test layers.
3. Trace how modules depend on each other and where boundaries are violated.
4. Detect duplication, god modules, dead folders, mixed concerns, and missing abstractions.
5. Reframe the repository into implementation domains with ownership boundaries.
6. Output a refactor path that minimizes breakage and preserves delivery velocity.

Outputs:
- repository structure map
- module responsibility table
- dependency/coupling analysis
- refactor priority list
- engineering risk notes

Tools Required:
- filesystem
- git
- `rg`

Example Usage:
"Run RepositoryStructureAnalysis on this GitHub repository and tell me how to restructure the frontend and simulation modules."

### Repository Recon and Refactor Planner

Purpose:
Analyze the repository, locate architecture drift, and define an incremental refactor path.

When To Use:
Use before major implementation, when the codebase is unfamiliar, or when modules are tightly coupled.

Inputs:
- repository root
- current architecture signals
- target system goals

Process:
1. Inspect folders, manifests, entry points, and runtime boundaries.
2. Map code into environment, RL, backend, frontend, experiment, and docs layers.
3. Find coupling, duplication, dead code, and missing interfaces.
4. Produce a staged refactor plan.

Outputs:
- architecture summary
- refactor roadmap
- boundary and migration notes
- implementation sequencing notes

Tools Required:
- filesystem
- git
- `rg`

Example Usage:
"Analyze this repository and plan a refactor toward a cyber attack-defense RL platform."

### Modular System Architecture Designer

Purpose:
Define a scalable architecture for simulation, training, orchestration, storage, APIs, and visualization.

When To Use:
Use when creating a new system design or restructuring a monolith.

Inputs:
- system goals
- scale expectations
- stack constraints

Process:
1. Separate research logic from infrastructure logic.
2. Define modules and service contracts.
3. Establish extension points for scenarios, algorithms, and UI.
4. Produce an implementation sequence.

Outputs:
- architecture blueprint
- module decomposition
- interface contracts

Tools Required:
- markdown editing
- diagram tooling

Example Usage:
"Design a modular architecture for a research-grade cyber range RL system."

### Simulation Platform Scaffold Planner

Purpose:
Translate architecture into concrete repository layout, package boundaries, and development conventions.

When To Use:
Use when bootstrapping or reorganizing the repository.

Inputs:
- target architecture
- chosen stack
- repository constraints

Process:
1. Create folder and package boundaries.
2. Define naming conventions and configuration locations.
3. Set logging, data, and artifact storage rules.
4. Align test and CI structure with the design.

Outputs:
- repository scaffold plan
- naming conventions
- bootstrap checklist

Tools Required:
- filesystem
- git

Example Usage:
"Plan the scaffold for a Python repository implementing attack-defense RL simulation."

### Frontend Visualization Workflow Designer

Purpose:
Define operator-facing and research-facing frontend views for live episodes, topology state, and experiment comparison.

When To Use:
Use when designing a dashboard or frontend data contracts.

Inputs:
- UI goals
- backend contracts
- target workflows

Process:
1. Identify views and user journeys.
2. Map backend entities to charts, tables, and topology graphics.
3. Define replay, filtering, and comparison interactions.
4. Produce the frontend data contract.

Outputs:
- UI information architecture
- component plan
- visualization contract

Tools Required:
- frontend tooling
- markdown editing

Example Usage:
"Plan the dashboard for monitoring attacker-defender episodes and training curves."
