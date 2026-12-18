# Loadpath

An independent engineering agent harness for Physical-Engineering’s Last Exam (PLE).
It connects a sponsored model to the evaluator's task container, inspects project
evidence, produces requested files and requests a fresh review before finishing.

![Architecture](figures/architecture.svg)

## Components

- `serve.py` starts the WebSocket service.
- `transport.py` implements PLE protocol requests, cancellation and task-local MCP discovery.
- `model.py` calls an OpenAI-compatible gateway with bounded retry and timeout handling.
- `harness.py` runs the worker, independent review and one repair pass. It supports
  shell-based computation, file operations, MCP search/calls and PDF/image previews.
- `engineering.py`, `quantities.py` and `output_audit.py` provide task-local
  inspection, dimensional arithmetic and changed-output checks.
- `figures/` contains the cover, architecture diagram and scripts for plotting real results.
- `docs/` contains the draft writeup and submission checklist.

The agent uses tools available in the task container. PDF previews require
`pdftoppm` and image previews require Pillow. If unavailable, the agent can
inspect extracted text or use task-local applications. Geometry and spreadsheet
libraries depend on the task environment. Review is model-based and cannot
guarantee engineering correctness. Outputs require professional review before use.

## Local tests

Python 3.12 is used for evaluation.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

Tests use a simulated model and evaluator. They do not measure PLE accuracy.

## Official evaluation

1. Clone https://github.com/google-research/ple separately. Install Docker,
   [uv](https://docs.astral.sh/uv/) and Harbor as described in its README.
2. Accept the gated Hugging Face dataset terms and configure a read token.
3. Configure a model gateway and judge according to the official PLE docs.
   Google Cloud proxy usage can incur charges. Keep all keys outside this repository.
4. From the official PLE checkout, with `ENTRY` set to this repository's absolute path, run

```bash
uv tool install harbor==0.20.0 --with websockets
uv run python -m kit validate "$ENTRY"
uv run python -m kit check "$ENTRY" --env-file /path/to/local.env
uv run python eval/run.py "$ENTRY" --env-file /path/to/local.env
uv run python -m kit artifacts "$ENTRY"
```

Use the exact environment-file option placement documented by the installed
PLE Kit. The local environment file can contain `HF_TOKEN`, `MODEL_PROXY_URL`,
`MODEL_PROXY_KEY`, and optionally `JUDGE_BASE_URL`, `JUDGE_API_KEY`,
`JUDGE_MODEL`. Never commit credentials. For a personal or local model, use
the official kit's local model configuration and record the actual judge.
The default submission model is `google-cloud/gemini-3.8-flash`.

After a successful run, commit the kit-generated unpacked `artifacts/` with
the harness. Re-run `kit artifacts` and `kit check` on the final clean commit.
The repository currently has no official dev artifacts or measured PLE scores.

## Experiments

`LOADPATH_TURNS` (default 90) caps worker model turns. `LOADPATH_REVIEW=0`
disables review for an ablation. Set these as strings in the `env` mapping
of separate local copies of `submission.yaml`, and record each configuration.
Use the same 29 tasks, judge, model, and dataset revision for budget comparisons.
Change the local model configuration for the second family, and retain each
`results.json` and run log. Run multiple budgets with review fixed, and an
additional review-off run to isolate the review effect. Restore the sponsored
model and full configuration before producing the final submission artifacts.

`figures/plot_results.py` accepts completed official results and evidence-based
failure labels. Example invocation

```bash
python figures/plot_results.py --run 30=/path/run30/results.json \
  --run 90=/path/run90/results.json --labels failures.json --out figures/generated
```

The default cost axis is mean input plus output tokens per task. For dollar
estimates, pass `--prices prices.json` with the actual per-million-token rates
for each model. The JSON maps model names to `input`, `output` and optional
`cached` rates. Labels map each below-threshold task ID to
`{"category": "...", "evidence": "..." }`. The default threshold is 0.8.
Review trajectories and deliverables before assigning categories. The script
requires all 29 measured tasks per run. No example scores are included.

## License

Apache-2.0. PLE is a benchmark by Han et al. (2026), https://arxiv.org/abs/2610.30537.
