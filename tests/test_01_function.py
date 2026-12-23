import pytest

from input_tab import CROP_YIELDS, ending_balance, production_volume, total_sales_volume


@pytest.mark.parametrize(
    "crop, expected_yield, expected_produced",
    [("Подсолнечник", 35, 350), ("Ячмень", 30, 300), ("Пшеница", 31, 310)],
)
def test_production_uses_reference_yield(crop, expected_yield, expected_produced):
    assert CROP_YIELDS[crop] == expected_yield
    assert production_volume(10, CROP_YIELDS[crop]) == expected_produced


def test_ending_balance_includes_both_sales_directions_and_seeds():
    sold = total_sales_volume(200, 300)
    assert sold == 500
    assert ending_balance(350, 100, sold, 50) == 1900


def test_zero_flows_and_shortage():
    assert ending_balance(0, 0, 0, 0) == 2000
    assert ending_balance(0, 0, 2500, 0) == -500
