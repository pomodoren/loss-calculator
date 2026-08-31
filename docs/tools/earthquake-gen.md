# Earthquake Gen

Earthquake Gen is the repository's hazard-generation component under `earthquake-gen/`. It
creates OpenQuake scenario inputs, runs OpenQuake in an isolated environment, and converts selected
exports into Loss Calculator ground-motion CSVs with metadata sidecars.

## Main operations

```bash
make earthquake-prepare
make openquake-check
make earthquake-generate
make earthquake-validate-plots
```

Scenario definitions live under `earthquake-gen/scenarios/<city>/`; reviewed outputs contain a
`ground_motion_<event>.csv` and neighbouring `.metadata.json`.

The workshop currently publishes Andorra, Tokyo, Hiroshima and Istanbul hazard examples. Their
ruptures and model choices are illustrative until reviewed for local scientific use.

See [hazard configuration](../workshop/hazard/configuration.md),
[generation](../workshop/hazard/workflow.md), and
[validation](../workshop/hazard/validation.md).

