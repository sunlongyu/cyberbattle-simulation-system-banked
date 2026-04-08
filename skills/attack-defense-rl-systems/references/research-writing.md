# Research Writing

## Core Skills

### ThesisSystemDocumentation

Purpose:
Generate academic system documentation grounded in the implemented repository, covering architecture, module responsibilities, data flow, experiment workflow, and engineering decisions for thesis delivery.

When To Use:
Use when writing thesis chapters for system design, implementation, experiment platform construction, frontend/backend architecture, or when converting engineering artifacts into academic prose.

Inputs:
- repository structure or code excerpts
- architecture decisions
- implementation details
- experiment workflow
- chapter target
- reference chapter material when available

Process:
0. If the task is a thesis system-design / implementation / chapter-writing task, first consult [chapter5-reference-material.md](./chapter5-reference-material.md). When needed, read the original source file at `/Users/sunlongyu/sly/graduate/graduation/毕业论文/初稿/第五章_系统参考.docx` before drafting.
1. Extract concrete facts from code, folder structure, APIs, state models, and experiment pipelines.
2. Use the reference material to align section cadence, chapter granularity, figure/table placement logic, and the style of system-description transitions. Do not copy domain facts from unrelated systems.
3. Organize them into academic sections such as requirements, architecture, module design, implementation, and evaluation support.
4. Rewrite engineering details into formal thesis language without losing technical precision.
5. Link each design claim to an implemented module or workflow.
6. Highlight limitations, extensibility points, and future work from an engineering perspective.

Hard Constraints:
- Treat the reference document as a writing pattern source, not as a fact source for the current project unless the fact is independently verified in the repository or user-provided materials.
- When the current project differs from the reference cases, preserve only the chapter organization and descriptive density; rewrite all technical content from the actual codebase and verified materials.
- If the original `.docx` cannot be read in the current environment, state that the reference could not be reloaded and proceed only with verified local evidence.

Outputs:
- thesis chapter outline
- system documentation draft
- module-level academic description
- figure/table recommendations

Tools Required:
- markdown editing
- optional LaTeX tooling

Example Usage:
"Generate ThesisSystemDocumentation for the implemented frontend architecture and experiment management modules."

### Experiment Analysis and Result Interpreter

Purpose:
Turn raw experiment outputs into defensible research findings and engineering decisions.

When To Use:
Use after training runs, ablations, or failure investigations.

Inputs:
- logs and metrics
- baseline references
- tested hypotheses

Process:
1. Validate output completeness.
2. Aggregate metrics across seeds and scenarios.
3. Compare methods and identify anomalies.
4. Interpret findings against modeling assumptions.

Outputs:
- analysis memo
- comparison tables
- limitations report
- engineering interpretation notes

Tools Required:
- python execution
- plotting tools

Example Usage:
"Analyze why the defender reward improved while robustness decreased."

### Thesis Chapter and Technical Documentation Generator

Purpose:
Produce thesis-ready chapters and engineering documentation aligned with the implemented system.

When To Use:
Use when writing system design, methodology, implementation, or experiment sections.

Inputs:
- target chapter
- project facts
- experiment results

Process:
1. Determine document structure and audience.
2. For thesis-writing tasks, review [chapter5-reference-material.md](./chapter5-reference-material.md) and, when needed, the original `/Users/sunlongyu/sly/graduate/graduation/毕业论文/初稿/第五章_系统参考.docx` to anchor section structure and descriptive rhythm.
3. Extract facts from architecture, repository structure, frontend/backend modules, and implementation.
4. Draft academically structured prose.
5. Keep terminology and claims consistent with code and metrics.

Outputs:
- chapter outline
- draft prose
- technical documentation sections

Tools Required:
- markdown editing
- optional LaTeX tooling

Example Usage:
"Draft the methodology and system implementation chapters for this project."

### Research Figure and Table Planner

Purpose:
Plan which diagrams, charts, and summary tables are needed for papers and theses.

When To Use:
Use when preparing academic outputs or aligning evidence to claims.

Inputs:
- document goals
- available data
- architecture details

Process:
1. Map claims to visuals.
2. Define chart types, labels, and captions.
3. Identify missing data and formatting requirements.

Outputs:
- figure plan
- table plan
- caption drafts

Tools Required:
- plotting tools
- diagram tools

Example Usage:
"Plan the figures for the chapter evaluating attacker-defender learning."
