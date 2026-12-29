# Engineering Handoff

An engineering agent for [Physical-Engineering’s Last Exam](https://www.kaggle.com/competitions/physical-engineerings-last-exam). It reasons through a single model endpoint and uses the evaluator's WebSocket tools to work inside the supplied task container.

## What happens at handoff

The default mode, `guarded`, lets the model draft an answer with shell, text-file and, when available, project MCP tools. The controller infers explicit delivery paths from the brief and records the initial contents of any existing files. It inspects the deliverables again before accepting the response. A missing file, unchanged starter, invalid archive, broken format or similar observed packaging problem can trigger a bounded correction. A project application's document name alone does not establish a shell path.

`inspection.py` uses Python's standard library inside the task container. It checks regular files, Office package contents, archive integrity within limits, JSON structure, Python syntax and PDF or IFC boundary markers where applicable. It never executes a submitted generator or unpacks an archive. File checks cannot certify engineering calculations, geometry, safety or the score. For an unknown output path or an unavailable inspection tool the controller records the limitation and avoids speculative rewrites.

Three optional comparison modes share the solver and endpoint. `plain` ends on the first complete textual response. `files` asks for an explicit handoff list. `review` adds an independent assertion command and a fresh review context for technical briefs. A successful assertion means the command exited cleanly, printed a result and left the checked files unchanged. The command may still embody a mistaken assumption.

## Entry points

- `submission.yaml` defines the build and selects Gemma 4 26B A4B.
- `serve.py` starts one solver per evaluator session. Model settings and credentials are injected by the evaluator.
- `harness.py` manages tool use, deadlines and the optional review cycle.
- `client.py` handles bounded retries and forwards model-specific tool fields.
- `handoff.py` and `inspection.py` implement independent file handling and check receipts.
- `taskbridge.py` is the unmodified upstream transport credited in [NOTICE](NOTICE).

## Reproduction

Use the [official competition kit](https://github.com/google-research/ple) on Linux with Docker. Install its evaluation prerequisites and obtain access to the [development set](https://huggingface.co/datasets/google/physical-engineerings-last-exam) separately. Read the [model setup instructions](https://github.com/google-research/ple/blob/main/docs/models.md) before starting. Keep credentials in a protected environment file outside this repository.

From the competition kit checkout, point `ENTRY` at this repository, `ENV_FILE` at the private settings file, and `OUT` at a new run folder outside this repository. Set `TASKS` to a comma-separated list of public development task identifiers.

```sh
uv run python -m kit validate "$ENTRY"
uv run python -m kit check "$ENTRY" --env-file "$ENV_FILE"
uv run python eval/run.py "$ENTRY" --tasks "$TASKS" --trials 1 --env-file "$ENV_FILE" --out "$OUT"
uv run python -m kit artifacts "$ENTRY" --json
```

By default the evaluator retrieves the latest development set. For an offline evaluation, provide its documented `--tasks-dir` option and verify the release manifest separately. The competition selects the serving infrastructure for the final evaluation. Numerical precision, sampling, timing and judge choice can change development scores.

## Limits

The controller limits each answer to 8,192 output tokens. It compresses older messages at 100,000 characters. The file inspector catches delivery errors such as an unchanged template. A structurally valid file may still contain the wrong engineering calculation. The optional review path can also replace a correct answer with a worse one. Preserve the original run and evaluate each policy separately.
