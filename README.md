# Cyber Battle Simulation System

This repository contains the backend implementation for a cyber attack-defense
simulation and reinforcement learning research system.

## What It Includes

- FastAPI backend for scenario management, model training, simulation, results,
  and evaluation
- Real and mock CybORG runtime adapter
- MAPPO-based symmetric self-play training artifact pipeline
- Population snapshot evaluation matrix and evaluation run registry
- Experiment-facing result and report generation APIs

## Backend Scope

Current backend capabilities:

- scenario CRUD and seeded default scenarios
- MAPPO model import, training, activation, and artifact persistence
- CybORG-backed simulation start and step execution
- result aggregation and report generation
- population tournament evaluation and long-term snapshot ranking

## Main Backend Entry

Backend source code:

- `backend/`

Detailed backend documentation:

- `backend/README.md`

Backend runbook:

- `docs/backend-runbook.md`

## Key API Areas

- `/api/v1/scenarios`
- `/api/v1/models`
- `/api/v1/simulation`
- `/api/v1/results`
- `/api/v1/evaluations`

## Tech Stack

- FastAPI
- SQLAlchemy
- PostgreSQL / SQLite
- CybORG
- Reinforcement Learning experiment services

## Current Research-Oriented Features

- symmetric defender / attacker actor heads
- shared critic PPO-style training
- self-play snapshot pool
- population snapshots and evaluation matrix
- independent evaluation run registry

## Quick Start

```bash
cd backend
cp .env.example .env
/Users/sunlongyu/Documents/CyberbatteSystem/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

After startup, open:

- `GET /health`
- `GET /health/runtime`
- `GET /api/v1/system/status`

## Notes

- The repository root README is only a short project overview.
- Detailed backend setup, environment variables, and API notes are maintained in
  `backend/README.md`.
