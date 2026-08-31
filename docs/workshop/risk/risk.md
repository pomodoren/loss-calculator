# Risk

Risk is the modeled consequence of hazard acting on exposed, vulnerable assets. In this project, it is evaluated for a particular real or scenario earthquake rather than averaged over all earthquakes that might occur in future years.

Loss Calculator expresses consequences in three ways:

- **Damage:** probabilities or expected building counts for structural damage states.
- **Building loss:** expected monetary loss, calculated from loss ratio and structural value.
- **Human loss:** expected fatalities, calculated from the relevant loss ratio and nighttime occupancy.

Results are conditional on the inputs. They inherit uncertainty and limitations from the exposure inventory, ground-motion field, taxonomy mapping, and resistance functions. They should therefore be interpreted as model estimates, not observed outcomes or guarantees.

Reproducibility depends on provenance. Use descriptive, unique `--assessment-type` values and a stable `--hazard-source` value for the event. Keep the exact input sources with the result database or CSV.
