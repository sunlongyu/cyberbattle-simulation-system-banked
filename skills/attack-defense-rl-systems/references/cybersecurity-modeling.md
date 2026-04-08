# Cybersecurity Modeling

## Core Skills

### Attack-Defense Game Model Builder

Purpose:
Model attacker and defender interactions as a formal strategic game suitable for simulation and learning.

When To Use:
Use when defining game rules, role capabilities, and payoffs.

Inputs:
- scenario goals
- available attack and defense actions
- timing assumptions

Process:
1. Define roles, assets, and objectives.
2. Formalize action sets and move order.
3. Encode uncertainty, costs, and payoffs.
4. Validate tractability and realism.

Outputs:
- game model
- payoff structure
- capability matrix

Tools Required:
- markdown editing

Example Usage:
"Build the attack-defense game for lateral movement versus adaptive segmentation."

### Cyber Environment Abstraction Designer

Purpose:
Map real cyber infrastructure into implementable simulation entities and transition rules.

When To Use:
Use when deciding how much fidelity the environment should capture.

Inputs:
- target domain
- realism goals
- runtime constraints

Process:
1. Select the abstraction level for hosts, services, users, alerts, and controls.
2. Map real events into simulation primitives.
3. Balance fidelity against speed and complexity.
4. Define entity schemas and update rules.

Outputs:
- abstraction schema
- entity table
- fidelity tradeoff notes

Tools Required:
- markdown editing

Example Usage:
"Design the environment abstraction for enterprise intrusion and adaptive defense."

### Scenario and Threat Modeling Engineer

Purpose:
Create reusable benchmark scenarios tied to attacker capability, defender posture, and difficulty level.

When To Use:
Use when building curricula or research scenarios.

Inputs:
- research question
- threat assumptions
- desired complexity

Process:
1. Define scenario narrative and scope.
2. Model threat actor objectives and constraints.
3. Encode defender sensing and response.
4. Parameterize the scenario for controlled variation.

Outputs:
- scenario specification
- threat model
- parameter set

Tools Required:
- markdown editing
- config templates

Example Usage:
"Generate a ransomware spread scenario with configurable defender response latency."

### Simulation Runtime and State Manager

Purpose:
Define authoritative state mutation, event progression, reset logic, and replay semantics.

When To Use:
Use when implementing environment runtime or refactoring episode control.

Inputs:
- environment schema
- game rules
- runtime requirements

Process:
1. Define state containers and invariants.
2. Separate actions, transitions, and observations.
3. Standardize event logs and time progression.
4. Specify deterministic reset and replay behavior.

Outputs:
- runtime design
- event contract
- invariant checklist

Tools Required:
- filesystem
- python execution

Example Usage:
"Design deterministic state transitions and replay support for this cyber simulation."
