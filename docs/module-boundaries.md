# Module Boundaries

## Purpose

Define what each major subsystem owns so frontend, backend, and writing threads stay aligned.

## Frontend Module Boundary

Owns:

- page layout and navigation
- local interaction state
- form editing and validation
- topology visualization
- chart rendering
- report view composition

Does not own:

- authoritative simulation transitions
- model training execution
- final experiment truth

## Backend Module Boundary

Owns:

- game state transition logic
- scenario loading and validation
- runtime control and event emission
- integration with training and inference services
- persistent experiment artifacts

Does not own:

- page presentation
- renderer-only interaction details

## RL / Experiment Module Boundary

Owns:

- training lifecycle
- algorithm configuration
- checkpoint management
- experiment scheduling
- evaluation and metric aggregation

Does not own:

- UI rendering
- generic frontend storage

## Writing Module Boundary

Owns:

- formal academic narrative
- chapter structure
- system design exposition
- testing and evaluation write-up

Does not own:

- invention of unsupported implementation details
- divergence from actual architecture or code

## Integration Thread Boundary

Owns:

- architecture decisions crossing subsystems
- API and schema arbitration
- milestone tracking
- consistency checks between code and documentation

## Known Boundary Risks

- frontend mock data may drift away from backend reality
- local-storage based frontend state may diverge from backend persistence model
- writing thread may overdescribe unimplemented capabilities if not tied to code
