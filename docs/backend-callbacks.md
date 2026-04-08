# Backend Callback List

Track deferred backend issues that should be revisited after the current delivery slice.

## Open Items

### CybORG / Gym Warning Debt

- `CybORG` currently depends on `gym==0.23.1`.
- Running real CybORG paths emits repeated deprecation warnings under current NumPy/Gym combinations.
- Callback:
  evaluate whether the project should pin a narrower NumPy version, suppress known warnings in tests, or migrate through an upstream-compatible wrapper strategy.

### Runtime Persistence Across Restart

- Real CybORG runtime objects are kept in a process-local registry.
- After backend restart, existing real sessions cannot resume and must be restarted.
- Callback:
  decide whether to keep this as an accepted constraint for desktop mode or add snapshot/replay support.

### Frontend Integration Gap

- Backend has verified HTTP integration tests for real CybORG template startup and step.
- Electron frontend is not yet wired to use the seeded real scenario and result metrics.
- Callback:
  connect frontend scenario selection and realtime simulation polling to backend-generated CybORG sessions.

### Result Semantics Validation

- Metrics will be computed from backend runtime history, but success criteria remain heuristic.
- Callback:
  validate belief, reward, success-rate, and action distribution semantics against expected CybORG research workflows.

### Cloud Database Deployment Validation

- Local SQLite and backend integration tests are passing.
- Neon connectivity has been validated from this backend runtime after normalizing `postgresql://` to `postgresql+psycopg://`.
- Callback:
  verify pooled/direct connection choice, startup schema creation against the target cloud environment, and report file path behavior in deployment.
