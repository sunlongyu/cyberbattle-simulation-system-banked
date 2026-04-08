# Chapter 5 Reference Material

Use this reference only for thesis-writing tasks such as system design, system implementation, functional design, interface description, testing, or chapter drafting.

## Primary Source

Before drafting, consult the original material when available:

- `/Users/sunlongyu/sly/graduate/graduation/毕业论文/初稿/第五章_系统参考.docx`

Preferred extraction command:

```sh
textutil -convert txt -stdout '/Users/sunlongyu/sly/graduate/graduation/毕业论文/初稿/第五章_系统参考.docx'
```

## What The Material Contains

The document is a mixed reference set of multiple "Chapter 5" system-writing samples rather than a single coherent project. It includes at least these patterns:

1. A game-theoretic network port scanning and anti-scanning desktop system.
2. A ReDoS threat-intelligence sharing prototype system.
3. A vehicular-network anomaly traffic detection system.

Do not merge their factual content into the user's project. Use them only as structural and stylistic benchmarks.

## Reusable Writing Patterns

Extract these reusable patterns from the source material:

1. Typical chapter sequence:
   - chapter introduction
   - requirements analysis
   - overall architecture / system architecture
   - functional design
   - business or runtime process design
   - system implementation / interface display
   - system testing
   - chapter summary
2. Section writing rhythm:
   - start with chapter purpose and relation to prior chapters
   - explain architecture before interfaces
   - explain functions before screenshots
   - explain process logic before implementation details
   - close with what the chapter proves for the full thesis
3. Description granularity:
   - describe module responsibilities explicitly
   - name inputs, outputs, and key parameters
   - explain what the frontend shows and what the backend computes
   - tie visualized metrics to system state or decision logic
4. Figure usage:
   - architecture diagram
   - module or function diagram
   - process flow diagram
   - interface screenshots
   - test result tables

## Mandatory Usage Rules

When this skill is used for writing:

1. Read this file first.
2. If the task needs chapter-level drafting, reload the original `.docx` before drafting when the environment allows it.
3. Borrow only:
   - chapter organization
   - paragraph transition logic
   - section granularity
   - figure/table planning style
4. Do not borrow:
   - domain facts
   - architecture claims
   - performance metrics
   - technology stack choices
   - security mechanisms
5. All technical statements in the final draft must come from:
   - the current repository
   - verified project materials from the user
   - explicitly labeled assumptions

## Writing Checklist

Before drafting, verify:

- what chapter scope the user wants
- which implemented modules actually exist
- what diagrams, screenshots, logs, or metrics are available
- whether the current project needs "requirements -> design -> implementation -> test" or a narrower subset
- which statements are verified facts versus inferred glue text

Before delivering, verify:

- the chapter structure matches the current project instead of the reference sample
- section names are consistent with the thesis context
- every claim can be mapped to code, system behavior, experiment output, or a labeled assumption
- screenshots, tables, and figures have a clear role instead of filler
