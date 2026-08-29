# Loss Calculator

Loss Calculator estimates earthquake damage, structural loss, and fatalities for a scenario. It combines four ingredients: an **exposure** model of the assets at risk, a **hazard** field describing shaking, **fragility or vulnerability** functions describing how assets respond, and a calculation that turns those inputs into **risk** results.

The command-line interface supports three assessments:

- `damage` calculates the probabilities or expected counts of structural damage states.
- `buildingloss` calculates structural monetary loss.
- `humanloss` calculates fatalities using nighttime occupancy.

[Get started](getting-started.md){ .md-button }

## Documentation map

- [Getting started](getting-started.md) covers installation, input validation, and a complete example run.
- [Theory](theory/index.md) explains exposure, vulnerability, hazard, and risk in the context of this software.
- `docs/examples/` contains runnable workflows and their input data.
- [Reference manual](manual.md) documents detailed inputs, outputs, preprocessing, and the API.
- [About](about.md) describes the project, its scope, and license.
