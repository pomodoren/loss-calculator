# Loss Calculator

Loss Calculator estimates earthquake damage, structural loss, and fatalities for a scenario. It combines four ingredients: an **exposure** model of the assets at risk, a **hazard** field describing shaking, **fragility or vulnerability** functions describing how assets respond, and a calculation that turns those inputs into **risk** results.

The command-line interface supports three assessments:

- `damage` calculates the probabilities or expected counts of structural damage states.
- `buildingloss` calculates structural monetary loss.
- `humanloss` calculates fatalities using nighttime occupancy.

[Get started](getting-started.md){ .md-button }

## Documentation map

- **Practical Info** covers installation, the shared workflow, modelling concepts, validation and the reference manual.
- **Andorra**, **Tokyo**, **Hiroshima** and **Istanbul** each follow the same Exposure → Vulnerability → Hazard → Risk sequence.
- `docs/workshop/` contains the organized workshop and published notebooks; `docs/legacy/` retains the older runnable examples.
- [Reference manual](manual.md) documents detailed inputs, outputs, preprocessing, and the API.
- [About](about.md) describes the project, its scope, and license.
