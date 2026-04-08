# System Architecture Baseline

## Scope

This repository is the coordination workspace for a Reinforcement Learning based Attack-Defense Game Simulation System.

Current known codebase:

- Frontend desktop application: [cybergamingsimulator-electron](/Users/sunlongyu/Documents/CyberbatteSystem/cybergamingsimulator-electron)
- Backend project: pending import into a separate working thread

## System Goal

Build an integrated system for:

- cybersecurity attack-defense simulation
- reinforcement learning training and evaluation
- experiment orchestration and result analysis
- academic thesis implementation and documentation

## High-Level Architecture

### 1. Frontend Layer

Responsibilities:

- scenario configuration
- strategy model management
- real-time simulation playback
- multidimensional analysis and report export

Current implementation status:

- Electron + Vue 3 desktop frontend exists
- main pages already exist for environment setup, strategy integration, simulation, and analysis
- first-round engineering cleanup has started

### 2. Backend Simulation Layer

Responsibilities:

- attack-defense game state management
- environment stepping and reset
- scenario loading
- simulation event stream generation
- model inference and training integration

Current status:

- backend project not yet integrated into this coordination repository

### 3. RL / Experiment Layer

Responsibilities:

- environment wrapping
- policy training
- self-play or multi-agent scheduling
- checkpointing
- experiment execution
- metric collection and reproducibility

Current status:

- conceptually defined in skills and docs
- concrete backend alignment pending

### 4. Documentation / Research Layer

Responsibilities:

- requirements analysis
- system architecture description
- module design description
- testing and validation write-up
- thesis chapter drafting

Current status:

- writing workflow planned
- source material and draft alignment pending

## Current Frontend Architecture Snapshot

Observed renderer domains:

- `components/attack_defense`
- `components/network_components`
- `components/report_components`
- `core/configStore.js`
- `core/mockData.js`

Observed engineering characteristics:

- UI flow is already coherent
- state persistence is still local-storage centric
- simulation and analysis pages still rely on mock data
- topology rendering uses `vis-network`
- frontend module boundaries need continued tightening

## Target Integration Architecture

### Data Flow

1. User configures scenario in frontend.
2. Frontend persists or submits scenario configuration.
3. Backend loads scenario into simulation runtime.
4. RL module or strategy service provides policy/model decisions.
5. Backend emits episode state, events, rewards, and metrics.
6. Frontend renders topology, runtime status, and experiment outputs.
7. Writing thread converts architecture and experiment artifacts into thesis documentation.

### Integration Principle

- frontend does not own simulation truth
- backend owns authoritative state transitions
- RL layer owns model lifecycle and experiment execution
- docs layer must describe the implemented system, not an imagined one

## Open Architecture Decisions

- backend service form: local process, embedded service, or remote API
- episode communication protocol between frontend and backend
- experiment artifact storage layout
- scenario schema versioning
- model registry structure
- report generation ownership: frontend or backend

## Change Control

When any thread makes a structural decision, update this file first if the decision affects:

- module boundaries
- cross-layer interfaces
- data ownership
- runtime workflow
