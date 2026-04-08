# Reinforcement Learning

## Core Skills

### RL Problem Formulation Specialist

Purpose:
Translate a cybersecurity scenario into a precise RL or Markov game formulation.

When To Use:
Use before algorithm selection or environment implementation.

Inputs:
- scenario narrative
- attacker and defender goals
- observability assumptions

Process:
1. Define agent roles and information visibility.
2. Formalize states, observations, and actions.
3. Specify transitions, rewards, and terminal conditions.
4. Identify realism and stability risks.

Outputs:
- RL formulation
- state/action/reward table
- assumption notes

Tools Required:
- markdown editing

Example Usage:
"Formulate this intrusion-defense scenario as a multi-agent RL environment."

### RL Training Pipeline Architect

Purpose:
Design reproducible training flows, rollout collection, checkpointing, evaluation, and artifact management.

When To Use:
Use when implementing trainers or comparing algorithms.

Inputs:
- RL formulation
- algorithm set
- compute constraints

Process:
1. Define training, evaluation, and test stages.
2. Specify rollout, batching, and update cadence.
3. Standardize logs, checkpoints, and metadata.
4. Plan divergence handling and recovery.

Outputs:
- training pipeline design
- trainer lifecycle
- artifact protocol

Tools Required:
- python execution
- experiment tracking

Example Usage:
"Design the PPO training pipeline for this cyber game environment."

### Multi-Agent Strategy Training Designer

Purpose:
Plan self-play, population methods, curricula, and opponent sampling for attacker-defender learning.

When To Use:
Use for adversarial or multi-agent training regimes.

Inputs:
- game structure
- number of agents
- evaluation goals

Process:
1. Choose the training regime.
2. Define opponent pools and snapshot rules.
3. Design curricula across difficulty or scale.
4. Mitigate non-stationarity.

Outputs:
- multi-agent training strategy
- curriculum plan
- stability notes

Tools Required:
- python execution
- metrics tracking

Example Usage:
"Plan self-play for attacker and defender agents with progressive scenario complexity."

### Experiment Orchestration and Reproducibility Manager

Purpose:
Standardize run configs, seeds, metadata capture, artifact naming, and comparative experiment execution.

When To Use:
Use when running ablations, benchmarks, or thesis experiments.

Inputs:
- experiment matrix
- config templates
- runtime environment

Process:
1. Normalize experiment configs.
2. Assign run identifiers and seed policies.
3. Define output directories and validation checks.
4. Prepare outputs for later statistical analysis.

Outputs:
- experiment protocol
- artifact schema
- reproducibility checklist

Tools Required:
- python execution
- filesystem

Example Usage:
"Set up a reproducible benchmark comparing PPO, DQN, and rule-based baselines."
