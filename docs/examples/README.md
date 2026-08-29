# Examples

Runnable exposure, hazard, vulnerability, damage, and loss examples for `loss-calculator`,
kept in the documentation tree with their data.

- `countries/andorra/` — the synthetic Andorra structural-loss scenario and its run registry.
- `example_tile/`, `example_preprocessor/`, `api-use/` — the compact baseline and API examples.

Synthetic scenarios are labelled as illustrative; third-party datasets carry a neighbouring
`SOURCE.md` with provenance and licence information.

From the repository root:

```bash
make run                 # tile damage example
make run-andorra-risk     # Andorra scenario, end to end -> dist/andorra-scenario.zip
make scenario-registry    # rebuild the registry + release zip from what is on disk
```

The source Andorra exposure database and the per-entity output CSVs stay git-ignored and can be
regenerated.
