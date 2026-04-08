# Backend Architecture Draft

## Decision

- environment kernel: CybORG
- backend service: FastAPI
- persistence: PostgreSQL
- frontend contract owner: Electron frontend in
  `/Users/sunlongyu/Documents/CyberbatteSystem/cybergamingsimulator-electron`

## Layering

### API Layer

Owns:

- `/api/v1/scenarios`
- `/api/v1/models`
- `/api/v1/simulation`
- `/api/v1/results`

### Application Services

Owns:

- scenario CRUD orchestration
- model registry and activation workflow
- simulation session lifecycle
- result generation stubs

### Environment Adapter Layer

Owns:

- mapping scenario config to CybORG runtime inputs
- resetting and stepping the attack-defense environment
- extracting round/event/payoff data for the frontend

Current implementation:

- `MockCyborgAdapter`
- adapter factory with `mock` / `auto` / `cyborg` modes
- process-local runtime registry for non-serializable simulator objects
- official CybORG constructor path support via `scenario_generator + environment + agents`

Planned implementation:

- verify `RealCyborgAdapter` against an installed local `CybORG` build
- finalize scenario-to-environment factory config

### Persistence Layer

Tables:

- `scenarios`
- `strategy_models`
- `simulation_sessions`
- `simulation_events`
- `analysis_results`

## Integration Notes

- frontend scenario state can migrate from local storage to `/api/v1/scenarios`
- frontend model state can migrate from local storage to `/api/v1/models`
- realtime simulation page can switch from mock rounds to `/api/v1/simulation/start`
  plus `/step` and `/events`
- multidimensional analysis page can use `/api/v1/results`

## Short-Term Build Strategy

1. stabilize API and database schema
2. replace local mock frontend state with backend-backed requests
3. install and validate real CybORG in the backend Python environment
4. integrate real CybORG reset/step flow behind the adapter seam
5. add training job execution and checkpoint metadata
