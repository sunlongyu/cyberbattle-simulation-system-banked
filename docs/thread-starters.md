# Thread Starters

## Important Note

This file contains ready-to-use prompts for new Codex threads. Start a new thread manually in the app, then paste the matching prompt.

## 1. Frontend Thread

Use this prompt:

```text
Use $attack-defense-rl-systems.

Workspace:
/Users/sunlongyu/Documents/CyberbatteSystem

Primary codebase:
/Users/sunlongyu/Documents/CyberbatteSystem/cybergamingsimulator-electron

First read:
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/architecture.md
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/api-contract.md
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/module-boundaries.md
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/progress.md

Task:
Perform RepositoryStructureAnalysis on the frontend project, continue engineering-oriented frontend optimization, remove fragile state/data flow, and verify the changes where possible.

Output requirements:
- findings and priorities
- code changes directly in the repo
- update docs/progress.md if architecture or contract assumptions change
```

## 2. Backend Thread

Use this prompt after you provide the backend repository or path:

```text
Use $attack-defense-rl-systems.

Workspace:
/Users/sunlongyu/Documents/CyberbatteSystem

Backend project:
[replace with your backend repository path or cloned folder]

First read:
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/architecture.md
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/api-contract.md
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/module-boundaries.md
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/progress.md

Task:
Perform RepositoryStructureAnalysis on the backend project, identify how it should be adapted into the attack-defense simulation system, redesign backend module boundaries and APIs as needed, then implement the first safe refactor steps.

Constraints:
- keep frontend-backend contract aligned with docs/api-contract.md
- update shared docs when changing interfaces or ownership
```

## 3. Writing Thread

Use this prompt after you provide your draft and references:

```text
Use $attack-defense-rl-systems.

Workspace:
/Users/sunlongyu/Documents/CyberbatteSystem

First read:
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/architecture.md
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/module-boundaries.md
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/progress.md
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/thesis-outline.md

Inputs I will provide next:
- my thesis draft
- strong reference writing samples
- school formatting or chapter requirements

Task:
Generate ThesisSystemDocumentation and thesis-ready academic writing for requirement analysis, system architecture, functional modules, and system testing. The writing must stay consistent with the implemented or clearly documented system.
```

## 4. Integration Thread

Use this prompt whenever cross-cutting decisions appear:

```text
Use $attack-defense-rl-systems.

Workspace:
/Users/sunlongyu/Documents/CyberbatteSystem

First read:
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/architecture.md
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/api-contract.md
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/module-boundaries.md
- /Users/sunlongyu/Documents/CyberbatteSystem/docs/progress.md

Task:
Review the current frontend, backend, and writing outputs, reconcile architecture and API inconsistencies, update the shared docs, and produce the next integration decisions.
```
