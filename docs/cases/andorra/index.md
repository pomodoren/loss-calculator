# Andorra example

Andorra is the complete reference workflow. It connects a building-level SQLite exposure model,
the GEM country vulnerability model, three OpenQuake scenario fields, and structural-loss results.

Follow the stages in order:

1. **Exposure** — inspect the archived entities, asset allocations, values and night population.
2. **Vulnerability** — inspect the NRML curves and exposure-to-function mapping.
3. **Hazard** — compare the Mw 6, 7 and 8 ground-motion fields.
4. **Risk** — see the exact calculator commands and inspect their outputs.

The [full scenario description](../../andorra/index.md) records assumptions and reference values.
The [reproduction guide](../../andorra/reproduction.md) rebuilds the complete processing chain.

