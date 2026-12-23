from math import ceil

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QComboBox, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget
from matplotlib.backend_bases import MouseButton
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from database import Record, Session
from input_tab import CROP_YIELDS, format_amount


DIRECTIONS = (
    ("produced", "Производство", "#28629e"),
    ("purchased", "Приобретение", "#138477"),
    ("sold_to_workers", "Реализация работникам", "#b36913"),
    ("sold_to_organizations", "Реализация сторонним организациям", "#754f94"),
    ("seeds", "Семена", "#64748b"),
)


class ChartTab(QWidget):
    def __init__(self, parent_window):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.default_window_title = parent_window.windowTitle()
        self.rows = []
        self.bars = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        filters = QHBoxLayout()
        self.crop_filter = QComboBox()
        self.crop_filter.addItem("Все культуры")
        for crop in CROP_YIELDS:
            self.crop_filter.addItem(crop, crop)
        self.year_filter = QComboBox()
        self.draw_button = QPushButton("Показать диаграмму")
        filters.addWidget(QLabel("Культура:"))
        filters.addWidget(self.crop_filter, 1)
        filters.addWidget(QLabel("Год:"))
        filters.addWidget(self.year_filter)
        filters.addWidget(self.draw_button)
        layout.addLayout(filters)

        self.figure = Figure(layout="constrained")
        self.canvas = FigureCanvas(self.figure)
        layout.addWidget(self.canvas, 1)
        self.canvas.mpl_connect("button_press_event", self.on_click)
        self.canvas.mpl_connect("motion_notify_event", self.on_move)
        self.canvas.mpl_connect("figure_leave_event", self.reset_cursor)
        self.draw_button.clicked.connect(self.draw)
        self.reload_years()
        self.draw()

    def reload_years(self):
        selected_year = self.year_filter.currentData()
        try:
            with Session() as session:
                years = session.scalars(select(Record.year).distinct().order_by(Record.year)).all()
        except SQLAlchemyError as error:
            QMessageBox.critical(self, "Ошибка базы данных", f"Загрузить список лет не удалось.\n{error}")
            return

        self.year_filter.clear()
        self.year_filter.addItem("Все годы")
        for year in years:
            self.year_filter.addItem(str(year), year)
        self.year_filter.setCurrentIndex(max(0, self.year_filter.findData(selected_year)))

    def draw(self):
        crop = self.crop_filter.currentData()
        year = self.year_filter.currentData()
        query = select(Record).order_by(Record.year, Record.id)
        if crop is not None:
            query = query.where(Record.crop == crop)
        if year is not None:
            query = query.where(Record.year == year)
        try:
            with Session() as session:
                self.rows = session.scalars(query).all()
        except SQLAlchemyError as error:
            QMessageBox.critical(self, "Ошибка базы данных", f"Загрузить записи не удалось.\n{error}")
            return

        self.parent_window.setWindowTitle(self.default_window_title)
        self.reset_cursor()
        self.bars = []
        self.figure.clear()
        axes = self.figure.add_subplot(111)
        if not self.rows:
            axes.set_axis_off()
            axes.text(
                0.5, 0.5, "Нет записей для выбранных фильтров",
                ha="center", va="center", transform=axes.transAxes,
            )
            self.canvas.draw()
            return

        positions = range(1, len(self.rows) + 1)
        width = 0.8 / len(DIRECTIONS)
        center = (len(DIRECTIONS) - 1) / 2
        for index, (field, label, color) in enumerate(DIRECTIONS):
            offset = (index - center) * width
            values = [getattr(row, field) for row in self.rows]
            bars = axes.bar(
                [x + offset for x in positions], values,
                width=width * 0.92, label=label, color=color,
            )
            for bar, row, value in zip(bars, self.rows, values):
                if value > 0:
                    self.bars.append((bar, label, row, value))

        spacing = ceil(len(self.rows) / 8)
        ticks = positions[::spacing]
        axes.set_xticks(ticks, [f"{self.rows[x - 1].year}\n№ {self.rows[x - 1].id}" for x in ticks])
        axes.set_xlabel("Год и номер записи")
        axes.set_ylabel("Объём, ц")
        axes.set_ylim(bottom=0)
        axes.set_axisbelow(True)
        axes.grid(axis="y", alpha=0.25)
        axes.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=False)
        self.canvas.draw()

    def _bar_at(self, event):
        if event.inaxes is None:
            return None
        for bar, label, row, value in self.bars:
            if bar.contains(event)[0]:
                return label, row, value
        return None

    def on_click(self, event):
        if event.button != MouseButton.LEFT:
            return
        selected = self._bar_at(event)
        if selected is not None:
            label, row, value = selected
            self.parent_window.setWindowTitle(
                f"{label} · {row.crop} · {row.year} · запись № {row.id} · {format_amount(value)} ц"
            )

    def on_move(self, event):
        cursor = Qt.PointingHandCursor if self._bar_at(event) else Qt.ArrowCursor
        self.canvas.setCursor(cursor)

    def reset_cursor(self, event=None):
        self.canvas.unsetCursor()
