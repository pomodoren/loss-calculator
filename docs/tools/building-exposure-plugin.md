# Building Exposure Plugin

The Building Exposure Plugin is the upstream interactive tool for assembling or reviewing a
building-level exposure model before it enters Loss Calculator.

## Expected hand-off

A release should provide:

- stable building or aggregate identifiers;
- WGS 84 locations and geometries;
- construction taxonomy and occupancy;
- represented building count;
- structural value with currency and valuation year;
- night population with a defined population concept;
- source, licence, version and checksum provenance.

The plugin itself is not bundled in this repository. Its output must be exported through a
documented GDE exposure database or calculator-compatible CSV contract. The
[exposure guidance](../workshop/exposure/index.md) and Andorra exposure example show the checks
expected at hand-off.

