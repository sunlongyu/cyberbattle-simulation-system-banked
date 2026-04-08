# Agent Skills Library

## Reinforcement Learning Based Attack-Defense Game Simulation System

This document defines a reusable skills architecture for an AI coding agent developing and maintaining a Reinforcement Learning based Attack-Defense Game Simulation System for cybersecurity research, RL training, attack-defense simulation experiments, and academic thesis implementation.

The skills below are designed to let an autonomous coding agent:

- analyze an unfamiliar repository
- redesign system architecture
- implement simulation and learning modules
- build experiment pipelines
- generate research-grade documentation

---

## Skill Categories

- SYSTEM DEVELOPMENT
- REINFORCEMENT LEARNING
- CYBERSECURITY MODELING
- RESEARCH WRITING
- CODE QUALITY

---

## SYSTEM DEVELOPMENT

### 1. Repository Recon and Refactor Planner

**Purpose:**  
Analyze repository structure, identify architecture drift, dependency risks, coupling hotspots, and refactoring opportunities before major implementation work.

**When To Use:**  
Use when starting work in an unfamiliar codebase, before large refactors, before adding major simulation or RL modules, or when the repository lacks clear boundaries.

**Inputs:**  
- repository root path
- current branch or target branch
- project goals or milestone description
- optional constraints on stack, timeline, or compatibility

**Process:**  
1. Inspect folder structure, build files, dependency manifests, and entry points.  
2. Identify core modules, ownership boundaries, and implicit architecture patterns.  
3. Detect dead code, duplicate utilities, circular dependencies, and unclear naming.  
4. Map the repository into domain layers such as environment, agent, trainer, backend, frontend, experiment, and docs.  
5. Produce a refactor plan prioritized by risk, impact, and migration cost.  
6. Recommend incremental changes that preserve execution while improving modularity.

**Outputs:**  
- repository architecture summary
- dependency and coupling assessment
- prioritized refactor roadmap
- proposed target module boundaries
- migration risks and sequencing notes

**Tools Required:**  
- filesystem
- git
- search tools (`rg`)
- optional static analysis scripts

**Example Usage:**  
"Analyze this GitHub repository and produce a refactor plan for turning it into an RL attack-defense simulation platform."

---

### 2. Modular System Architecture Designer

**Purpose:**  
Design a scalable software architecture for simulation engines, RL pipelines, orchestration services, APIs, data storage, and frontend visualization.

**When To Use:**  
Use when defining the initial architecture, redesigning a monolith, or aligning implementation modules with research workflows.

**Inputs:**  
- system objectives
- functional requirements
- non-functional requirements
- preferred technology stack
- expected experiment scale

**Process:**  
1. Extract bounded contexts from the project goals.  
2. Separate research logic from infrastructure logic.  
3. Define core services and interfaces for environment, policy, training, data collection, analysis, and UI.  
4. Specify contracts between backend APIs, simulation runtime, and experiment storage.  
5. Establish extension points for new attack models, RL algorithms, and game rules.  
6. Produce an implementation-ready architecture blueprint.

**Outputs:**  
- layered architecture specification
- service/module decomposition
- interface contract list
- data flow description
- implementation sequencing recommendations

**Tools Required:**  
- filesystem
- diagram generation
- markdown editing

**Example Usage:**  
"Design a modular architecture for an attack-defense simulation system with RL training and a visualization dashboard."

---

### 3. Simulation Platform Scaffold Planner

**Purpose:**  
Define the project skeleton, package layout, service interfaces, and development workflow required to bootstrap the simulation platform.

**When To Use:**  
Use when creating a new repository, reorganizing the project skeleton, or standardizing directory and interface conventions across teams.

**Inputs:**  
- architecture proposal
- selected language/framework
- target deployment mode
- repo conventions

**Process:**  
1. Translate architecture modules into concrete directories and package boundaries.  
2. Define naming rules for environments, agents, scenarios, experiments, and UI components.  
3. Create interface-first scaffolds for pluggable modules.  
4. Standardize configuration, logging, and artifact storage conventions.  
5. Recommend initial CI, testing, and docs structure.

**Outputs:**  
- project folder blueprint
- interface scaffold specification
- naming and packaging conventions
- bootstrap checklist

**Tools Required:**  
- filesystem
- git
- markdown editing

**Example Usage:**  
"Plan the repository scaffold for a Python-based cyber range simulation platform with RL and thesis documentation."

---

### 4. Frontend Visualization Workflow Designer

**Purpose:**  
Design dashboards and interactive views for game state inspection, attacker-defender timelines, training curves, topology views, and experiment comparison.

**When To Use:**  
Use when building or redesigning frontend views for simulation monitoring, experiment review, or thesis-ready visualization.

**Inputs:**  
- UI goals
- backend data schema or API contract
- target users
- supported device constraints

**Process:**  
1. Identify primary views: scenario view, live simulation view, training monitor, and experiment analysis view.  
2. Map required data entities to UI components.  
3. Define interaction patterns for replay, filtering, comparison, and state drill-down.  
4. Standardize chart types, timeline semantics, and event encoding.  
5. Produce component hierarchy and data-fetching plan.

**Outputs:**  
- frontend information architecture
- page and component plan
- visualization mapping table
- API/data requirements for UI

**Tools Required:**  
- filesystem
- frontend framework tooling
- diagram or wireframe notes

**Example Usage:**  
"Design the frontend visualization flow for monitoring attack-defense episodes and comparing RL experiment results."

---

## REINFORCEMENT LEARNING

### 5. RL Problem Formulation Specialist

**Purpose:**  
Translate cybersecurity attack-defense scenarios into rigorous RL problem definitions with states, actions, transitions, rewards, and termination conditions.

**When To Use:**  
Use when starting a new environment, changing game rules, evaluating algorithm fit, or debugging unstable training behavior caused by poor formulation.

**Inputs:**  
- scenario description
- attacker and defender objectives
- observable variables
- action space candidates
- performance metrics

**Process:**  
1. Define the Markov game or partially observable game assumptions.  
2. Identify agent roles, observation spaces, and action spaces.  
3. Formalize transition dynamics and stochastic elements.  
4. Design reward functions aligned with strategic objectives.  
5. Define episode initialization, terminal conditions, and constraints.  
6. Flag modeling assumptions that may distort realism or learning stability.

**Outputs:**  
- formal RL problem specification
- state/action/reward definition table
- observability assumptions
- training risk notes

**Tools Required:**  
- markdown editing
- optional math notation support

**Example Usage:**  
"Formulate this attacker-defender network intrusion scenario as a multi-agent reinforcement learning problem."

---

### 6. RL Training Pipeline Architect

**Purpose:**  
Design the end-to-end training workflow including environment wrapping, rollout collection, replay storage, checkpointing, evaluation, and reproducibility controls.

**When To Use:**  
Use when implementing training infrastructure, switching algorithms, or standardizing experiment execution.

**Inputs:**  
- RL formulation
- chosen algorithms
- compute constraints
- experiment goals
- reproducibility requirements

**Process:**  
1. Define trainer lifecycle from initialization to evaluation.  
2. Separate training, validation, and testing pipelines.  
3. Specify rollout generation, batch construction, and policy update cadence.  
4. Design logging, checkpointing, seed control, and artifact versioning.  
5. Integrate hyperparameter configuration and experiment registry.  
6. Recommend failure handling for divergence, NaN, or reward collapse.

**Outputs:**  
- training pipeline architecture
- trainer component specification
- artifact lifecycle definition
- reproducibility protocol

**Tools Required:**  
- filesystem
- python execution
- experiment tracking tools

**Example Usage:**  
"Design the RL training pipeline for PPO and self-play in a cyber attack-defense environment."

---

### 7. Multi-Agent Strategy Training Designer

**Purpose:**  
Define learning strategies for attacker and defender agents, including self-play, population-based training, curriculum learning, and asymmetric optimization.

**When To Use:**  
Use when the project includes competing agents, non-stationary policies, adversarial training, or strategic equilibrium analysis.

**Inputs:**  
- game structure
- number of agents
- symmetry or asymmetry assumptions
- training objectives
- evaluation criteria

**Process:**  
1. Determine single-agent, two-player, or multi-agent training regime.  
2. Choose policy update schedule for each side.  
3. Define opponent sampling and policy snapshot strategy.  
4. Design curricula across scenario difficulty or topology scale.  
5. Establish evaluation against fixed baselines and historical opponents.  
6. Identify non-stationarity mitigation strategies.

**Outputs:**  
- multi-agent training design
- opponent selection strategy
- curriculum specification
- stability and convergence notes

**Tools Required:**  
- python execution
- experiment configuration tools
- metrics tracking

**Example Usage:**  
"Plan a self-play and curriculum learning strategy for attacker and defender agents in a stochastic network defense game."

---

### 8. Experiment Orchestration and Reproducibility Manager

**Purpose:**  
Standardize experiment scheduling, configuration versioning, result storage, and repeatability across multiple simulation runs.

**When To Use:**  
Use when running comparative studies, ablations, benchmark suites, or thesis experiments requiring reproducible evidence.

**Inputs:**  
- experiment matrix
- config templates
- execution environment
- storage location
- reporting requirements

**Process:**  
1. Normalize experiment parameters into structured configs.  
2. Assign identifiers for runs, seeds, scenarios, and algorithm variants.  
3. Define artifact directories for logs, checkpoints, traces, and plots.  
4. Enforce deterministic settings and metadata capture.  
5. Validate experiment completeness and detect missing outputs.  
6. Prepare results for later statistical analysis.

**Outputs:**  
- experiment orchestration specification
- reproducibility checklist
- artifact naming convention
- experiment metadata schema

**Tools Required:**  
- filesystem
- python execution
- config management
- optional scheduler or CI

**Example Usage:**  
"Design a reproducible experiment pipeline for comparing DQN, PPO, and rule-based defenders across 20 scenarios."

---

## CYBERSECURITY MODELING

### 9. Attack-Defense Game Model Builder

**Purpose:**  
Construct formal attack-defense game models that encode roles, objectives, move sequences, uncertainty, and win conditions.

**When To Use:**  
Use when defining the game mechanics behind the simulation environment or translating cybersecurity operations into strategic interactions.

**Inputs:**  
- attack scenario
- defense capabilities
- network or system assumptions
- timing model
- success criteria

**Process:**  
1. Identify entities, assets, and strategic roles.  
2. Define attacker and defender action sets at each phase.  
3. Formalize turn-based, simultaneous, or event-driven interaction rules.  
4. Encode costs, payoffs, and hidden information.  
5. Align game dynamics with feasible simulation state transitions.  
6. Review the model for realism, learnability, and computational tractability.

**Outputs:**  
- formal game model
- action-payoff mapping
- role capability matrix
- model assumptions and limitations

**Tools Required:**  
- markdown editing
- optional diagram generation

**Example Usage:**  
"Build the attack-defense game model for lateral movement versus dynamic firewall reconfiguration."

---

### 10. Cyber Environment Abstraction Designer

**Purpose:**  
Define how real cybersecurity infrastructure is abstracted into simulation entities such as hosts, services, vulnerabilities, credentials, alerts, and defenses.

**When To Use:**  
Use when turning real-world network security concepts into implementable simulation states and transitions.

**Inputs:**  
- target cyber domain
- infrastructure assumptions
- fidelity requirements
- computational constraints

**Process:**  
1. Choose the abstraction level for hosts, services, users, and trust relationships.  
2. Define attack surfaces, detection surfaces, and defense controls.  
3. Map real-world events into simulation primitives.  
4. Balance realism against training speed and implementation complexity.  
5. Specify environment entities, attributes, and update rules.  
6. Validate abstraction sufficiency for intended experiments.

**Outputs:**  
- environment abstraction schema
- entity-attribute definition table
- fidelity tradeoff analysis
- simulation implementation notes

**Tools Required:**  
- markdown editing
- optional schema design tools

**Example Usage:**  
"Design the cyber environment abstraction for enterprise network intrusion and adaptive defense simulation."

---

### 11. Scenario and Threat Modeling Engineer

**Purpose:**  
Create reusable simulation scenarios grounded in attack chains, threat models, defender policies, and operational constraints.

**When To Use:**  
Use when designing benchmark scenarios, generating training curricula, or aligning experiments with known threat behavior.

**Inputs:**  
- research question
- threat actor assumptions
- asset model
- defender policy assumptions
- scenario difficulty targets

**Process:**  
1. Define scenario narrative, scope, and success criteria.  
2. Build threat model covering objectives, capabilities, stealth needs, and likely tactics.  
3. Encode defender sensing, response latency, and resource limits.  
4. Parameterize the scenario for easy variation.  
5. Tag scenario complexity and learning objectives.  
6. Check consistency with the environment abstraction and game model.

**Outputs:**  
- scenario specification
- threat model summary
- configurable scenario parameters
- benchmark labeling metadata

**Tools Required:**  
- markdown editing
- optional structured config templates

**Example Usage:**  
"Generate three reusable attack-defense scenarios for ransomware spread, credential theft, and insider escalation."

---

### 12. Simulation Runtime and State Manager

**Purpose:**  
Define how simulation episodes execute, how state is updated, how events are logged, and how resets or replays are handled reliably.

**When To Use:**  
Use when implementing or refactoring the environment runtime, episode engine, or event processing pipeline.

**Inputs:**  
- environment schema
- game rules
- event semantics
- runtime performance targets

**Process:**  
1. Define authoritative state containers and mutation rules.  
2. Separate decision steps, environment transitions, and observation generation.  
3. Standardize event logging and time progression.  
4. Define reset, seed, snapshot, and replay behavior.  
5. Guard against inconsistent states and hidden side effects.  
6. Document runtime invariants for testing.

**Outputs:**  
- runtime state-management design
- event processing contract
- replay/reset specification
- simulation invariants checklist

**Tools Required:**  
- filesystem
- python execution
- testing tools

**Example Usage:**  
"Design the simulation runtime for stepwise execution, event replay, and deterministic reset in a multi-agent cyber game."

---

## RESEARCH WRITING

### 13. Experiment Analysis and Result Interpreter

**Purpose:**  
Convert raw logs, reward traces, win rates, and scenario metrics into interpretable findings for research reports and system improvement.

**When To Use:**  
Use after experiment runs, during ablation studies, or when investigating instability, policy collapse, or unexpected strategy shifts.

**Inputs:**  
- experiment outputs
- metrics definitions
- baseline references
- hypotheses being tested

**Process:**  
1. Validate result completeness and metric consistency.  
2. Aggregate runs across seeds and scenario variants.  
3. Compare algorithms, policies, or game settings statistically.  
4. Identify failure modes, overfitting, and strategy artifacts.  
5. Connect quantitative patterns back to environment and reward design.  
6. Produce research-grade interpretations with limitations.

**Outputs:**  
- result summary
- comparative analysis tables
- interpretation notes
- anomaly and limitation report

**Tools Required:**  
- python execution
- plotting tools
- markdown editing

**Example Usage:**  
"Analyze these RL experiment logs and explain why the defender policy improves reward but loses strategic robustness."

---

### 14. Thesis Chapter and Technical Documentation Generator

**Purpose:**  
Generate structured academic and engineering documentation for system design, methodology, implementation, experiments, and conclusions.

**When To Use:**  
Use when writing thesis chapters, architecture docs, method sections, implementation notes, or experiment reports.

**Inputs:**  
- chapter objective
- system details
- experiment findings
- citation style or writing constraints
- target audience

**Process:**  
1. Determine the document type and expected structure.  
2. Extract technical material from architecture, code, and experiments.  
3. Organize content into formal academic sections.  
4. Maintain terminology consistency across cybersecurity, RL, and systems engineering.  
5. Produce concise, evidence-linked prose with implementation detail where needed.  
6. Highlight assumptions, limitations, and future work.

**Outputs:**  
- chapter outline or full draft
- technical documentation section
- terminology-consistent narrative
- figure/table insertion suggestions

**Tools Required:**  
- markdown editing
- optional LaTeX or doc generation tooling

**Example Usage:**  
"Generate the thesis methodology and system implementation chapters for this attack-defense RL platform."

---

### 15. Research Figure and Table Planner

**Purpose:**  
Specify which diagrams, tables, charts, and comparative summaries should be generated for papers, theses, and defense presentations.

**When To Use:**  
Use when preparing academic deliverables, summarizing experiments, or aligning visual outputs with research claims.

**Inputs:**  
- document goals
- available metrics
- architecture details
- experiment outputs

**Process:**  
1. Match each research claim to an appropriate figure or table.  
2. Select visual forms for architecture, workflow, reward trends, win rates, and ablations.  
3. Define exact labels, axes, legends, and captions.  
4. Identify missing data needed for publication-quality visuals.  
5. Standardize formatting for academic consistency.

**Outputs:**  
- figure plan
- table plan
- caption drafts
- data requirement checklist

**Tools Required:**  
- markdown editing
- plotting tools
- optional diagram tools

**Example Usage:**  
"Plan the figures and tables needed for a thesis chapter on attack-defense simulation training and evaluation."

---

## CODE QUALITY

### 16. Verification, Testing, and Evaluation Strategist

**Purpose:**  
Define the testing strategy for simulation correctness, RL pipeline reliability, regression prevention, and experiment validity.

**When To Use:**  
Use when adding new modules, refactoring core logic, stabilizing runtime behavior, or preparing research-grade results.

**Inputs:**  
- module or subsystem scope
- failure risks
- runtime constraints
- target quality level

**Process:**  
1. Identify critical correctness properties and scientific validity risks.  
2. Partition tests into unit, integration, simulation, and experiment validation layers.  
3. Define deterministic fixtures and seed-controlled test cases.  
4. Add sanity checks for reward ranges, transition integrity, and metric consistency.  
5. Recommend CI checks for code quality and regression detection.  
6. Prioritize tests that protect the highest-risk assumptions.

**Outputs:**  
- test strategy
- prioritized test matrix
- scientific validity checks
- CI verification recommendations

**Tools Required:**  
- filesystem
- test runner
- python execution
- CI tooling

**Example Usage:**  
"Design a verification strategy for the environment dynamics, reward functions, and experiment result integrity."

---

### 17. Code Review and Scientific Consistency Auditor

**Purpose:**  
Review code and design changes for software defects, architectural regressions, invalid research assumptions, and mismatch between modeled theory and implementation.

**When To Use:**  
Use when reviewing pull requests, validating refactors, checking thesis-code consistency, or auditing experimental correctness.

**Inputs:**  
- changed files or pull request
- target requirements
- architecture or methodology references
- expected behavior

**Process:**  
1. Inspect diffs for correctness, maintainability, and hidden side effects.  
2. Verify alignment between implementation and formal environment or algorithm definitions.  
3. Flag brittle abstractions, duplicated logic, and missing tests.  
4. Check whether metrics and outputs remain scientifically interpretable.  
5. Prioritize findings by severity and research impact.  
6. Recommend concrete corrections.

**Outputs:**  
- prioritized review findings
- architecture or methodology mismatches
- test and documentation gaps
- merge-readiness assessment

**Tools Required:**  
- git
- filesystem
- diff inspection
- test runner

**Example Usage:**  
"Review this refactor and identify bugs or scientific inconsistencies in the attack-defense training pipeline."

---

## Recommended Invocation Order

For autonomous development of this project, invoke skills in the following sequence:

1. Repository Recon and Refactor Planner  
2. Modular System Architecture Designer  
3. Simulation Platform Scaffold Planner  
4. Attack-Defense Game Model Builder  
5. Cyber Environment Abstraction Designer  
6. RL Problem Formulation Specialist  
7. RL Training Pipeline Architect  
8. Multi-Agent Strategy Training Designer  
9. Simulation Runtime and State Manager  
10. Frontend Visualization Workflow Designer  
11. Experiment Orchestration and Reproducibility Manager  
12. Verification, Testing, and Evaluation Strategist  
13. Experiment Analysis and Result Interpreter  
14. Thesis Chapter and Technical Documentation Generator  
15. Research Figure and Table Planner  
16. Code Review and Scientific Consistency Auditor

---

## Operational Guidance for an AI Coding Agent

To use this skills library effectively:

- start from repository and architecture analysis before writing code
- formalize the cyber game and RL problem before choosing algorithms
- separate simulation correctness from training performance concerns
- treat experiments as versioned, reproducible software artifacts
- generate documentation continuously, not only at the end
- verify that implementation, metrics, and thesis claims remain consistent

This skills library is intended to serve as the reusable operating framework for an expert-grade AI coding agent working on a cybersecurity reinforcement learning simulation system.
