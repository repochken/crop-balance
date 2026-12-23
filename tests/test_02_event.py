import pytest
from matplotlib.backend_bases import MouseButton, MouseEvent
from PyQt5.QtCore import Qt

from database import Record
from input_tab import InputTab
from main import MainWindow


def test_lookup_and_independent_calculation_buttons():
    tab = InputTab()
    tab.crop.setCurrentText("Пшеница")
    assert tab.yield_per_hectare.text() == "31"
    assert tab.yield_per_hectare.isReadOnly()
    tab.area.setText("10")
    tab.production_button.click()
    assert tab.production_result.text() == "310,00"
    tab.sold_to_workers.setText("20")
    tab.sold_to_organizations.setText("80,5")
    tab.sales_button.click()
    assert tab.sales_result.text() == "100,50"
    assert tab.production_result.text() == "310,00"


@pytest.mark.parametrize(
    "bar_index, label, amount",
    [
        (0, "Производство", "300,00"),
        (1, "Приобретение", "100,00"),
        (2, "Реализация работникам", "60,00"),
        (3, "Реализация сторонним организациям", "90,00"),
        (4, "Семена", "25,00"),
    ],
)
def test_chart_filter_hover_and_click(clean_db, bar_index, label, amount):
    with clean_db.begin() as session:
        for crop, year, yield_value in (
            ("Ячмень", 2024, 30),
            ("Пшеница", 2025, 31),
            ("Ячмень", 2025, 30),
        ):
            session.add(Record(
                crop=crop, year=year, area=10, yield_per_hectare=yield_value,
                produced=10 * yield_value, purchased=100, sold_to_workers=60,
                sold_to_organizations=90, total_sales=150, seeds=25,
                ending_stock=1925 + 10 * yield_value,
            ))

    window = MainWindow()
    tab = window.chart_tab
    tab.crop_filter.setCurrentText("Ячмень")
    tab.year_filter.setCurrentText("2025")
    tab.draw_button.click()
    assert [row.id for row in tab.rows] == [3]
    assert len(tab.bars) == 5

    bar = tab.bars[bar_index][0]
    x = bar.get_x() + bar.get_width() / 2
    y = bar.get_height() / 2
    display_x, display_y = bar.axes.transData.transform((x, y))
    move = MouseEvent("motion_notify_event", tab.canvas, display_x, display_y)
    tab.canvas.callbacks.process(move.name, move)
    assert tab.canvas.cursor().shape() == Qt.PointingHandCursor
    click = MouseEvent("button_press_event", tab.canvas, display_x, display_y, button=MouseButton.LEFT)
    tab.canvas.callbacks.process(click.name, click)
    assert window.windowTitle() == f"{label} · Ячмень · 2025 · запись № 3 · {amount} ц"

    tab.crop_filter.setCurrentText("Подсолнечник")
    tab.draw_button.click()
    assert not tab.rows
    assert not tab.bars
    assert tab.canvas.cursor().shape() == Qt.ArrowCursor
