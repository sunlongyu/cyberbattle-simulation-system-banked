# Backend Runbook

This runbook captures the shortest reliable path for starting the backend,
validating dependencies, connecting to the cloud database, and executing a full
demo flow.

## 1. Environment

Backend working directory:

- `/Users/sunlongyu/Documents/cyberbattle/backend`

Python environment used during development:

- `/Users/sunlongyu/Documents/CyberbatteSystem/.venv/bin/python`

## 2. Required Configuration

Minimum environment variables:

```bash
export DATABASE_URL='postgresql://<user>:<password>@<host>/<database>?sslmode=require&channel_binding=require'
export APP_HOST='127.0.0.1'
export APP_PORT='8000'
export SIMULATION_BACKEND='auto'
export AUTO_SEED_SCENARIOS='true'
export REPORTS_DIR='/tmp/cyberbattle-reports'
export MODEL_ARTIFACTS_DIR='/tmp/cyberbattle-models'
```

Notes:

- A raw Neon `postgresql://...` URL is accepted and normalized to the installed
  `psycopg` driver automatically.
- `REPORTS_DIR` should point to a writable path on the machine where the backend
  is running.

## 3. Start Backend

```bash
cd /Users/sunlongyu/Documents/cyberbattle/backend
DATABASE_URL='postgresql://<user>:<password>@<host>/<database>?sslmode=require&channel_binding=require' \
REPORTS_DIR='/tmp/cyberbattle-reports' \
MODEL_ARTIFACTS_DIR='/tmp/cyberbattle-models' \
/Users/sunlongyu/Documents/CyberbatteSystem/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## 4. Basic Health Checks

Backend alive:

```bash
curl http://127.0.0.1:8000/health
```

Database connectivity:

```bash
curl http://127.0.0.1:8000/health/db
```

Runtime summary:

```bash
curl http://127.0.0.1:8000/health/runtime
```

Expected outcomes:

- `/health` returns `{"status":"ok"}`
- `/health/db` returns `status=ok`
- `/health/runtime` shows `simulationBackend`, database status, and `cyborg.available=true`

## 5. Demo-Oriented API Checks

System readiness:

```bash
curl http://127.0.0.1:8000/api/v1/system/status
```

Ensure built-in scenarios exist:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/system/bootstrap
```

Scenario/model/simulation overviews:

```bash
curl http://127.0.0.1:8000/api/v1/models/overview
curl http://127.0.0.1:8000/api/v1/simulation/overview
curl http://127.0.0.1:8000/api/v1/results/overview
```

## 6. One-Call Demo Flow

Use the workflow endpoint directly:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/system/demo-run \
  -H 'Content-Type: application/json' \
  -d '{"steps": 2, "generateReport": true}'
```

This endpoint:

- chooses a scenario
- chooses the preferred/active MAPPO model if available
- starts a simulation
- steps the environment
- generates a report

## 7. Scripted Demo Flow

You can also use the helper script:

```bash
cd /Users/sunlongyu/Documents/cyberbattle
PYTHONPATH=backend /Users/sunlongyu/Documents/CyberbatteSystem/.venv/bin/python backend/scripts/demo_flow.py --steps 2
```

Optional output file:

```bash
PYTHONPATH=backend /Users/sunlongyu/Documents/CyberbatteSystem/.venv/bin/python backend/scripts/demo_flow.py \
  --steps 2 \
  --output /tmp/cyberbattle-demo-output.json
```

## 8. Troubleshooting

### Database driver mismatch

Symptom:

- SQLAlchemy tries to import `psycopg2`

Resolution:

- use the current backend code that normalizes `postgresql://` to
  `postgresql+psycopg://`

### Database DNS / network issue

Symptom:

- `/health/db` returns host resolution or connection errors

Resolution:

- verify the database host
- verify local network access
- verify Neon project is reachable from the current machine

### CybORG unavailable

Symptom:

- `/health/runtime` shows `cyborg.available=false`

Resolution:

- install `CybORG` into the Python 3.11 environment used by the backend

### Report file missing

Symptom:

- `/api/v1/results/{id}/report-content` returns 404

Resolution:

- call `POST /api/v1/results/{id}/regenerate`
- verify `REPORTS_DIR` is writable
