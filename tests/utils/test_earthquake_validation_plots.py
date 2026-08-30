import math

import pytest

import plot_validation


def test_distance_is_zero_at_scenario_center():
    center = (139.6917, 35.6895)
    assert plot_validation._distance_km(*center, center) == 0


def test_distance_uses_longitude_latitude_scale():
    center = (0, 60)
    assert plot_validation._distance_km(1, 60, center) == pytest.approx(
        111.32 * math.cos(math.radians(60))
    )


def test_quantile_interpolates_between_ordered_values():
    assert plot_validation._quantile([0, 10, 20, 30], 0.25) == pytest.approx(7.5)
    assert plot_validation._quantile([0, 10, 20, 30], 0.5) == pytest.approx(15)


def test_panel_layout_keeps_every_scenario():
    figure, axes = plot_validation._panel_axes(5)
    try:
        assert len(axes) == 5
        assert all(axis.get_visible() for axis in axes)
    finally:
        plot_validation.plt.close(figure)
