# Hazard

Hazard describes the potentially damaging earthquake shaking. For a scenario calculation, Loss Calculator consumes a ground-motion field: sampled intensity values distributed across the affected region.

Supported inputs are OpenQuake-style CSV and USGS ShakeMap HDF. A CSV starts with `lon` and `lat`, followed by one or more intensity columns such as `gmv_PGA`, `gmv_SA(0.3)`, or `gmv_SA(1.0)`.

The calculator interpolates the field at every exposure location. The selected fragility or vulnerability function determines which intensity measure is needed for each taxonomy. Consequently, the field must provide—or be mappable to—all intensity measures required by the resistance model.

Hazard is distinct from risk: strong shaking in a place with no exposed assets produces no modeled loss, while the same shaking in a dense and vulnerable building stock may produce substantial loss. The `--hazard-source` argument records the event name and hazard type, separated by a comma, so results retain their provenance.
