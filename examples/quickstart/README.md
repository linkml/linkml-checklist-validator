# Quickstart example

The five-minute example from the top-level README.

| File | What it is |
|---|---|
| `summary.yaml` | The artifact: a short literature summary (its DOIs are placeholders) |
| `rubric.yaml` | The rubric schema: a coverage check over references, one check per claim |
| `filled.yaml` | The rubric filled in for `summary.yaml`; it passes `lcv check` |

```bash
lcv skeleton rubric.yaml summary.yaml -o checklist.yaml   # the stub an agent fills in
lcv check rubric.yaml checklist.yaml summary.yaml         # fails: nothing filled yet
lcv check rubric.yaml filled.yaml summary.yaml            # OK
```
