# API example

This directory contains a Python client and sample payloads for the FastAPI interface:

- `api-example.py` creates and runs a scenario, updates mission-planning state, submits a damage report, and downloads results.
- `athens.quakeml` is the example earthquake input.
- `damage_report.json` is an example field damage report.
- `API Example.ipynb` presents the workflow as a notebook.

Start the API from the repository root with:

```bash
uvicorn losscalculator.api:app
```

The server requires the environment and data configuration described in the [API reference](../../manual.md#api). Review `base_url` and scenario settings in the client before running it; the example performs HTTP writes against the configured server.
