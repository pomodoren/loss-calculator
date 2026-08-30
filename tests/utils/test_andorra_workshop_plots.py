import pytest

import plot_andorra_workshop as workshop


def test_buildings_aggregates_asset_rows_to_entities(tmp_path):
    result = tmp_path / "loss.csv"
    result.write_text(
        "# command: buildingloss\n"
        "id_1,lon,lat,PGA,structural,night,loss_value,occupancy\n"
        "1,1.5,42.5,0.2,100,2,10,RES\n"
        "1,1.5,42.5,0.2,300,4,60,RES\n"
        "2,1.6,42.6,0.1,200,1,5,COM\n"
    )
    buildings = workshop._buildings(result).set_index("id_1")
    assert len(buildings) == 2
    assert buildings.loc["1", "structural"] == 400
    assert buildings.loc["1", "night"] == 6
    assert buildings.loc["1", "loss"] == 70
    assert buildings.loc["1", "loss_ratio"] == pytest.approx(0.175)


def test_rupture_reads_trace_direction_and_magnitude(tmp_path):
    source = tmp_path / "rupture.xml"
    source.write_text(
        '<nrml xmlns:gml="http://www.opengis.net/gml" '
        'xmlns="http://openquake.org/xmlns/nrml/0.5">'
        "<simpleFaultRupture><magnitude>7</magnitude><rake>90</rake>"
        '<hypocenter lon="1.5" lat="42.5" depth="13.5"/>'
        "<simpleFaultGeometry><gml:LineString><gml:posList>"
        "1.4 42.4 1.6 42.4"
        "</gml:posList></gml:LineString><dip>45</dip>"
        "</simpleFaultGeometry></simpleFaultRupture></nrml>"
    )
    rupture = workshop._rupture(source)
    assert rupture["magnitude"] == 7
    assert rupture["dip"] == 45
    assert rupture["hypocenter"] == (1.5, 42.5)
    assert rupture["trace"] == [(1.4, 42.4), (1.6, 42.4)]
