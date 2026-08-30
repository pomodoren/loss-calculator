# Fault-data source

`gem-active-faults-andorra.geojson` is an exact one-feature subset of the GEM Foundation's
[Global Active Faults Database](https://github.com/GEMScienceTools/gem-global-active-faults),
downloaded from `geojson/gem_active_faults.geojson` on 2026-08-30.

Selected feature: `catalog_id = EUR_FRCS007`, originating in the SHARE catalogue. It was the
nearest feature in this GAF-DB release to the Andorra scenario centre (minimum vertex distance
approximately 22 km). The source does not provide a fault name or dip direction for this feature.

GAF-DB is licensed CC BY-SA 4.0. Cite Styron, R. and Pagani, M. (2020), “The GEM Global Active
Faults Database,” *Earthquake Spectra*, 36(1_suppl), 160–180,
<https://doi.org/10.1177/8755293020944182>, as well as the underlying SHARE catalogue.

Selection by proximity is suitable for a workshop demonstration, not proof that this fault is the
controlling source for Andorra. A hazard specialist must review source completeness, activity,
segmentation, dip direction, magnitude capability, and alternative faults.
