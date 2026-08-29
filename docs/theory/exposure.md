# Exposure

Exposure describes the people and physical assets that may be affected by an earthquake. An exposure model records where assets are, how they are constructed, how many they represent, and the values needed for the selected loss calculation.

In Loss Calculator, one row or database asset can represent a single building or an aggregate of similar buildings at one location. Important attributes include:

- coordinates in WGS 84 (`lon` and `lat`);
- a building `taxonomy` describing structural characteristics;
- `number`, the represented building count;
- `structural`, the reconstruction value used for building loss;
- `night`, the nighttime occupants used for human loss;
- `occupancy`, the building-use category.

Exposure is not damage. It represents what exists before the scenario. The calculator intersects asset locations with the ground-motion field, maps each taxonomy to an applicable resistance function, and weights the resulting damage or loss by the exposed count or value.

The CLI accepts exposure as CSV or as a SpatiaLite database ending in `.sqlite` or `.db`. Database inputs are copied to the requested output before results are written. See the [reference manual](../manual.md#program-input-parameters) for the complete schema.
