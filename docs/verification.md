# Verification design

The reference starter notebook highlights hard constraints, dimensional errors,
stale inputs and premature completion. Its illustrative target-score calculations
are not measurements of Loadpath. No task-specific answers or grader internals
are included here.

## Task lifecycle

1. Copy standard-library helpers into the task's temporary directory.
2. Snapshot file sizes and modification times in the working directory and
   /filesystem, where present. The scan is bounded to 10,000 files.
3. Run the worker with a time reserve for review. By default the reserve is
   10% of the task limit, bounded to 60–1,800 seconds.
4. Inspect changed files for format problems. The audit checks Python syntax,
   JSON, CSV row widths, archive/XML integrity, spreadsheet errors and missing
   cached formula values, and IFC envelope markers.
5. Give a fresh review conversation the task, worker summary and audit findings.
   A non-PASS review triggers one repair pass and a final format audit.

The scan can miss files outside the roots or beyond the cap. Modification
metadata is not a content hash. Format warnings require interpretation.
The review uses the same model and can repeat its errors.

## Arithmetic checks

The optional `/tmp/loadpath_quantities.py` reads a JSON array of claims.
A claim supplies named inputs, units, an arithmetic expression, an expected
value and a source reference. For example, a synthetic pressure calculation

```json
[{
  "id": "pressure",
  "source": "example load schedule, row 2",
  "inputs": {
    "load": {"value": 120, "unit": "kN"},
    "area": {"value": 2, "unit": "m**2"}
  },
  "expression": "load / area",
  "value": 60,
  "unit": "kPa"
}]
```

Run `python3 /tmp/loadpath_quantities.py claims.json`. Expressions permit
arithmetic and small integer powers, with dimensions tracked across five SI
base dimensions. A source reference is required but its factual accuracy must
be checked against the project documents. This helper does not establish
compliance with any particular engineering code.

## Experiments

Set `LOADPATH_REVIEW=0` or `LOADPATH_AUDIT=0` in a local submission copy to
isolate each mechanism. Compare with the default on the same tasks and judge.
Record the model, task revision, token use and actual outcomes. Synthetic
unit tests establish helper behavior only.
