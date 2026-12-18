# Loadpath: Evidence and Verification for Engineering Agents

**Commit SHA:** Insert the final 40-character SHA in the Kaggle editor.

## Headline

Loadpath connects a model to project files and task-local tools, then asks a
fresh reviewer to inspect the produced deliverables. The implementation and
protocol tests are available. The PLE dev-set experiment has not yet been run,
so its accuracy, cost and failure distribution remain unmeasured.

## Architecture

The worker reads the task and project files, runs calculations in the task
container and writes the requested outputs. A separate conversation reviews
those outputs against the task. If it finds gaps, the worker gets one repair
pass. The transport supports task-local application tools through MCP.
The architecture figure shows the boundaries between the evaluator, task
container and model gateway.

![Architecture](../figures/architecture.svg)

## Engineering reasoning

A drawing can contain a dimension in one sheet and a governing note in another.
A useful agent must retain the source, units and revision alongside a value.
Loadpath prompts the worker to reconcile these inputs and to recompute key
checks. The reviewer is given the original task and worker summary and can
inspect actual files through the task tools. A bounded format audit checks
changed files, while an optional arithmetic helper re-derives claims with units.

**Complete after evaluation:** Add one real dev task, its source evidence,
the worker's trajectory, the reviewer findings, and a comparison with a
licensed engineer's checking workflow. Identify the result and any shortcuts.

## Failure analysis

**Complete after evaluation:** Describe observed failures with task IDs and
specific evidence from outputs or trajectories. Compare the full harness
against the review-off ablation. Include a failed idea only if it was tested.

![Failure breakdown](../figures/generated/failure-breakdown.svg)

## Cross-model generalization

**Complete after evaluation:** Insert the measured comparison table for at
least two models, including model IDs, judge, score and token usage. Describe
which improvements repeat across models and which do not.

## Efficiency and scaling

**Complete after evaluation:** Insert the score-versus-cost plot from at
least two budgets. State the cost unit, measured coverage, and whether a
plateau is supported. Estimate headroom only from the observed results.

![Score versus cost](../figures/generated/score-cost.svg)

## Limitations

Review shares the worker's model family and may repeat errors. The harness
relies on available task-container tools for parsing and computation. Local
protocol tests use a stub model and cannot establish benchmark performance.

## Reference

Han et al. (2026), Physical-Engineering's Last Exam,
https://arxiv.org/abs/2610.30537.
