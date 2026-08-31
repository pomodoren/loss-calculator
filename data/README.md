# Case data

Reusable inputs are grouped by case. Every case has the same three-part layout:

```text
data/<case>/
  exposure/
  vulnerability/
  hazard/
  risk/             # present after the loss calculator has been run
```

The current cases are `andorra`, `tokyo`, `hiroshima`, `istanbul`, `fro`, `imn`, and `mco`.
Empty folders mark inputs that have not been added yet, so new datasets have one unambiguous
destination. `risk/` is a generated-results folder, rather than a fourth data input.

FRO, IMN, and MCO were run for Mw 6, 7, and 8. Each can be reproduced one magnitude at a time:

```bash
case=fro  # fro, imn, or mco
mw=6      # 6, 7, or 8

.venv/bin/python main.py buildingloss \
  --exposure "data/$case/exposure/exposure.csv" \
  --ground-motion-field "data/$case/hazard/ground_motion_mw$mw.csv" \
  --resistance-source "data/$case/vulnerability/vulnerability_structural.xml" \
  --taxonomy-map "data/$case/exposure/taxonomy_mapping.csv" \
  --output-filepath "data/$case/risk/structural_loss_mw$mw.csv" \
  --assessment-type "scenario_${case}_mw${mw}_synthetic" \
  --hazard-source "${case^^}_M${mw}_synthetic,earthquake"
```

These three cases currently use the same GEM Andorra vulnerability model as the earlier batch
test. That preserves the reproduced calculation, but it is a proxy assumption—not a locally
calibrated vulnerability model.

`data/test-runs/` is separate. It contains internal run fixtures and generated test artifacts,
not the canonical inputs used by the documented cases.
