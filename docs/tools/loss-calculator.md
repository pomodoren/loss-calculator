# Loss Calculator

Loss Calculator is the central CLI and Python package in this repository. It combines exposure,
hazard and resistance inputs to calculate:

- damage-state probabilities or counts with `damage`;
- expected structural loss with `buildingloss`;
- expected fatalities with `humanloss`.

```bash
losscalculator --help
python main.py --help
```

It accepts CSV or SpatiaLite exposure, OpenQuake CSV or USGS ShakeMap hazard, and NRML XML or CSV
resistance functions. A taxonomy mapping normally bridges exposure classes to function IDs.

See the [reference manual](../manual.md) for the complete input and output contract and the
Andorra risk example for expanded commands.

