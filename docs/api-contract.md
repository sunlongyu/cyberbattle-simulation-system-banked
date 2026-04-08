# API Contract Baseline

## Purpose

Track the evolving contract between frontend, backend, simulation runtime, and experiment services.

## Contract Status

- Frontend implementation exists
- Backend contract not finalized
- This file is the single source of truth for cross-thread interface alignment

## Core Domain Objects

### ScenarioConfig

Minimum fields:

- `id`
- `name`
- `description`
- `parameters`
- `topology`
- `attackerConfig`
- `defenseAssets`
- `updatedAt`

### Topology

Minimum fields:

- `nodes[]`
- `links[]`

Node candidate fields:

- `id`
- `label`
- `type`
- `zone`
- `shape`
- `image`

Link candidate fields:

- `id`
- `from`
- `to`
- `type`

### StrategyModel

Minimum fields:

- `id`
- `name`
- `version`
- `status`
- `scenarioId`
- `artifactPath`
- `metrics`
- `lastTrainedAt`

Current backend execution rule:

- only `MAPPO策略模型` is implemented as a real backend training/execution path
- other model names may exist as placeholders but are not trainable/executable on the backend

### SimulationRound

Minimum fields:

- `round`
- `phase`
- `scenarioName`
- `modelName`
- `attackerAction`
- `defenderAction`
- `attackerBelief`
- `signal`
- `payoff`
- `events[]`

### AnalysisResult

Minimum fields:

- `resultId`
- `scenarioId`
- `scenarioName`
- `modelId`
- `modelName`
- `beliefCurve`
- `cumulativeRewards`
- `strategyDistribution`
- `attackSuccessRate`
- `completedAt`

## Required Backend Endpoints

Current backend prefix: `/api/v1`

### Scenario

- `GET /api/v1/scenarios`
- `GET /api/v1/scenarios/templates`
- `POST /api/v1/scenarios/templates/:templateId/import`
- `GET /api/v1/scenarios/:id`
- `POST /api/v1/scenarios`
- `PUT /api/v1/scenarios/:id`
- `DELETE /api/v1/scenarios/:id`

### System

- `GET /api/v1/system/status`
- `POST /api/v1/system/bootstrap`
- `POST /api/v1/system/demo-run`

### Model

- `GET /api/v1/models`
- `GET /api/v1/models/active`
- `GET /api/v1/models/overview`
- `POST /api/v1/models/import`
- `POST /api/v1/models/:id/train`
- `POST /api/v1/models/:id/activate`

### Simulation

- `GET /api/v1/simulation`
- `GET /api/v1/simulation/overview`
- `POST /api/v1/simulation/start`
- `POST /api/v1/simulation/:id/step`
- `POST /api/v1/simulation/:id/pause`
- `POST /api/v1/simulation/:id/reset`
- `GET /api/v1/simulation/:id/state`
- `GET /api/v1/simulation/:id/events`

### Analysis

- `GET /api/v1/results`
- `GET /api/v1/results/overview`
- `GET /api/v1/results/:id`
- `POST /api/v1/results/:simulationId/report`
- `GET /api/v1/results/:id/report-content`
- `POST /api/v1/results/:id/regenerate`

## Contract Rules

- Do not change field names in one thread without updating this file.
- Prefer additive schema evolution.
- Version any breaking changes.
- Record authoritative ownership for each object.

## Backend Decisions

- transport choice: HTTP JSON
- runtime trust model: local trusted desktop app, no auth in scaffold
- streaming model: polling first, WebSocket later
- error model: FastAPI standard `{"detail": "..."}`
- request/response payload details: implemented in `/Users/sunlongyu/Documents/CyberbatteSystem/backend/app/schemas`
