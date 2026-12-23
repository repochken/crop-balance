import pytest
from PyQt5.QtWidgets import QMessageBox
from sqlalchemy import select

from database import Record
from main import MainWindow


def test_save_writes_source_and_result_values_and_refreshes_years(clean_db, monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    window = MainWindow()
    tab = window.input_tab
    tab.crop.setCurrentText("Ячмень")
    tab.year.setValue(2025)
    tab.area.setText("10,5")
    tab.purchased.setText("85.5")
    tab.sold_to_workers.setText("60")
    tab.sold_to_organizations.setText("90")
    tab.seeds.setText("20")
    tab.save_button.click()

    with clean_db() as session:
        row = session.execute(select(Record)).scalar_one()
        assert row.crop == "Ячмень"
        assert row.year == 2025
        assert row.area == 10.5
        assert row.yield_per_hectare == 30
        assert row.produced == 315
        assert row.purchased == 85.5
        assert row.sold_to_workers == 60
        assert row.sold_to_organizations == 90
        assert row.total_sales == 150
        assert row.seeds == 20
        assert row.ending_stock == 2230.5
    assert window.chart_tab.year_filter.findData(2025) >= 0


@pytest.mark.parametrize("purchased", ["", "-1", "inf", "текст"])
def test_invalid_volume_is_not_saved(clean_db, monkeypatch, purchased):
    messages = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: messages.append(args[-1]))
    window = MainWindow()
    tab = window.input_tab
    tab.area.setText("10")
    tab.purchased.setText(purchased)
    tab.sold_to_workers.setText("0")
    tab.sold_to_organizations.setText("0")
    tab.seeds.setText("0")
    tab.save_button.click()

    assert "Объём приобретения" in messages[0]
    with clean_db() as session:
        assert session.scalars(select(Record)).all() == []
