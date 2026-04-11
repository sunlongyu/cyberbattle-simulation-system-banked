# Backend Scaffold

This backend provides the first service skeleton for the Electron frontend in
`/Users/sunlongyu/Documents/CyberbatteSystem/cybergamingsimulator-electron`.

## Stack

- FastAPI
- PostgreSQL
- SQLAlchemy
- CybORG adapter seam

## Current Scope

- scenario CRUD
- strategy model registry stubs
- simulation session lifecycle
- analysis result listing stubs
- in-memory simulation runtime with mock/real CybORG adapter selection

The runtime adapter is intentionally abstracted. The current implementation uses
`MockCyborgAdapter` by default when `CybORG` is not installed, while
`RealCyborgAdapter` can be enabled once the package and scenario factory are
available.

## Environment

Set `DATABASE_URL` before running. For local development, SQLite is supported:

```bash
cp .env.example .env
```

Default development value:

```bash
DATABASE_URL='sqlite:///./dev.db'
```

For Neon, replace it with the pooled or direct connection string from the Neon console:

```bash
DATABASE_URL='postgresql+psycopg://<user>:<password>@<host>/<database>?sslmode=require'
```

The backend also accepts a raw Neon-style `postgresql://...` URL and normalizes
it to the installed `psycopg` driver automatically.

Optional:

```bash
export APP_HOST='127.0.0.1'
export APP_PORT='8000'
export APP_CORS_ORIGINS='http://localhost:8080,http://localhost:3000'
export SIMULATION_BACKEND='auto'
export REPORTS_DIR='reports'
```

`SIMULATION_BACKEND` modes:

- `auto`: use real `CybORG` when importable, otherwise fall back to mock
- `mock`: always use the mock adapter
- `cyborg`: require real `CybORG` and return HTTP 503 if unavailable

`AUTO_SEED_SCENARIOS=true` enables startup import of built-in scenario templates.
`REPORTS_DIR` controls where generated markdown reports are written.
`MODEL_ARTIFACTS_DIR` controls where trained MAPPO artifact files are written.

Database health endpoint:

- `GET /health/db`
- `GET /health/runtime`

Demo/bootstrap endpoints:

- `GET /api/v1/system/status`
- `POST /api/v1/system/bootstrap`
- `POST /api/v1/system/demo-run`

`/api/v1/system/demo-run` is the shortest end-to-end backend path for a demo:
it selects a scenario/model, runs simulation steps, and can generate a result report in one call.

Current backend execution scope:

- real supported model: `MAPPO策略模型`
- frontend placeholder only: `DQN-Defense`, `PPO-Defense`, `A2C-Defense`
- default seeded scenario name: `默认内网/工控网络攻防场景`
- current training artifact: `mappo_symmetric_shared_critic_actor_critic`
- current policy version: `v8-mappo-symmetric-selfplay`

Operational guide:

- `/Users/sunlongyu/Documents/cyberbattle/docs/backend-runbook.md`

Demo helper script:

- `/Users/sunlongyu/Documents/cyberbattle/backend/scripts/demo_flow.py`

Model helper endpoint:

- `GET /api/v1/models/active`
- `GET /api/v1/models/overview`

Simulation helper endpoints:

- `GET /api/v1/simulation`
- `GET /api/v1/simulation/overview`

Result helper endpoint:

- `GET /api/v1/results/overview`

Evaluation helper endpoints:

- `GET /api/v1/evaluations`
- `GET /api/v1/evaluations/overview`
- `GET /api/v1/evaluations/{runId}`
- `POST /api/v1/evaluations/models/{modelId}/population-tournament`

## Real CybORG Scenario Config

When `SIMULATION_BACKEND=cyborg` or `auto` with `CybORG` installed, each
scenario must provide `parameters.cyborg` so the backend can construct the live
environment runtime.

Example:

```json
{
  "parameters": {
    "cyborg": {
      "scenario_generator": {
        "path": "CybORG.Simulator.Scenarios:DroneSwarmScenarioGenerator",
        "kwargs": {}
      },
      "environment": "sim",
      "seed": 7,
      "controlled_agent": "Blue",
      "attacker_agent": "Red",
      "defender_agent": "Blue",
      "agents": {
        "Red": {
          "path": "CybORG.Agents:DroneRedAgent",
          "instantiate": false
        }
      },
      "phases": ["recon", "exploit", "impact", "recovery"]
    }
  }
}
```

Supported object spec forms:

- string import path: `"package.module:Callable"`
- object spec with `path`
- object spec with `module` + `class`

For real CybORG, the backend now directly supports the official constructor
shape `CybORG(scenario_generator, environment='sim', agents=...)`. The
recommended path is:

- define `scenario_generator`
- optionally define built-in autonomous `agents` such as `Red`
- let the backend control one external agent via `controlled_agent` (default
  `Blue`)

The current adapter intentionally keeps the environment object in a process-local
runtime registry instead of persisting it in the database. After a backend
restart, existing CybORG sessions must be started again.

A ready-to-import scenario template is available at
`backend/app/seed_data/cyborg_drone_swarm_scenario.json`.

Scenario template endpoints:

- `GET /api/v1/scenarios/templates`
- `POST /api/v1/scenarios/templates/cyborg_drone_swarm_scenario/import`

Report endpoints:

- `POST /api/v1/results/{simulationId}/report`
- `GET /api/v1/results/{resultId}/report-content`
- `POST /api/v1/results/{resultId}/regenerate`

Validated locally on March 13, 2026:

- `CybORG` installed into the backend Python 3.11 environment
- `DroneSwarmScenarioGenerator` can be created and stepped
- `RealCyborgAdapter` can complete a `reset -> step` smoke path
- pytest smoke tests pass from `backend/tests/test_cyborg_adapter.py`
- simulation reports now aggregate runtime belief/reward/action histories into result metrics
- generated report markdown files can be read back through the API
- Neon cloud database connectivity has been validated with the installed `psycopg` driver
- simulations can automatically pick the active/preferred model for a scenario when `modelId` is omitted
- MAPPO training writes a real backend artifact file under `MODEL_ARTIFACTS_DIR`

## MAPPO Self-Play Artifact

The current backend no longer stores only a single latest actor snapshot. A
trained MAPPO artifact now includes:

- `rolloutSummary.checkpoint`
  - shared-critic checkpoint
  - `actorHeads.defender`
  - `actorHeads.attacker`
- `rolloutSummary.trainingTrace`
  - PPO trace per episode
  - defender / attacker policy loss
  - replay buffer size
  - snapshot source used in self-play sampling
- `rolloutSummary.selfPlay`
  - `snapshotInterval`
  - `opponentPoolSize`
  - `trajectoryBufferSize`
  - `populationSnapshots`
  - `evaluationMatrix`

`populationSnapshots` is the exported self-play population summary. It contains
the retained snapshot ids and their episode-level statistics.

`evaluationMatrix` is the pairwise offline evaluation grid built after training.
Each cell represents one defender snapshot vs one attacker snapshot with:

- `averageDefenderReward`
- `averageAttackerReward`
- `defenseSuccessRate`
- `attackSuccessRate`
- `averageCriticValue`

This gives the backend a persistent experiment-facing artifact for later
frontend visualization and thesis experiment analysis, instead of keeping
self-play state only in-memory during a single training run.

## Evaluation Run Registry

The backend now supports an independent evaluation registry on top of the
training artifact.

`POST /api/v1/evaluations/models/{modelId}/population-tournament` will:

- read the model artifact
- extract `populationSnapshots`
- build a tournament schedule
- compute run-level snapshot rankings
- aggregate historical snapshot rankings from prior evaluation runs
- persist the run into `evaluation_runs`

The persisted evaluation payload contains:

- `schedule`
- `rankings`
- `historicalRankings`
- `evaluationMatrix`

This makes experiment outputs queryable even after later retraining, rather
than forcing downstream consumers to reopen raw model artifact files.

## Current Training Regime

The current MAPPO implementation is:

- symmetric defender / attacker actor heads
- shared centralized critic
- PPO-style clipped objective
- GAE advantage
- snapshot-pool opponent sampling
- replay-window trajectory reuse
- post-training population evaluation matrix

This is still an engineering-first research backend rather than a fully scaled
distributed experiment platform, but the artifact now already records the main
self-play outputs needed for inspection and later evaluation.

## Run

```bash
/Users/sunlongyu/Documents/CyberbatteSystem/.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Next Steps

1. persist one or more concrete CybORG-backed scenarios in the backend data layer
2. expose scenario templates or seed data for the frontend
3. add Alembic migrations
4. wire the Electron frontend to the new `/api/v1/*` routes
