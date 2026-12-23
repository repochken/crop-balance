from datetime import date
from math import isfinite

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from sqlalchemy.exc import SQLAlchemyError

from database import Record, Session


CROP_YIELDS = {"Подсолнечник": 35, "Ячмень": 30, "Пшеница": 31}
OPENING_STOCK = 2000
BALANCE_ROWS = (
    "Остаток на начало",
    "Произведено",
    "Приобретено",
    "Реализация",
    "Семена",
    "Остаток на конец",
)


def _finite_amount(value):
    if not isfinite(value):
        raise ValueError("Результат выходит за допустимый диапазон. Уменьшите исходные значения.")
    return value


def production_volume(area, yield_per_hectare):
    return _finite_amount(area * yield_per_hectare)


def total_sales_volume(sold_to_workers, sold_to_organizations):
    return _finite_amount(sold_to_workers + sold_to_organizations)


def ending_balance(produced, purchased, total_sales, seeds):
    return _finite_amount(OPENING_STOCK + produced + purchased - total_sales - seeds)


def format_amount(value):
    return f"{value:.2f}".replace(".", ",")


class InputTab(QWidget):
    record_saved = pyqtSignal()

    def __init__(self):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(12)
        layout.addLayout(left, 3)

        self.crop = QComboBox()
        self.crop.addItems(CROP_YIELDS)
        self.year = QSpinBox()
        self.year.setRange(1, 9999)
        self.year.setValue(date.today().year)
        self.yield_per_hectare = QLineEdit()
        self.yield_per_hectare.setReadOnly(True)
        self.area = QLineEdit()
        self.purchased = QLineEdit()
        self.sold_to_workers = QLineEdit()
        self.sold_to_organizations = QLineEdit()
        self.seeds = QLineEdit()

        data_group = QGroupBox("Исходные данные")
        form = QFormLayout(data_group)
        form.setVerticalSpacing(8)
        form.addRow("&Культура:", self.crop)
        form.addRow("&Год:", self.year)
        form.addRow("Урожайность по справочнику, ц/га:", self.yield_per_hectare)
        form.addRow("Площадь посева, га:", self.area)
        form.addRow("Объём приобретения, ц:", self.purchased)
        form.addRow("Реализация работникам, ц:", self.sold_to_workers)
        form.addRow("Реализация сторонним организациям, ц:", self.sold_to_organizations)
        form.addRow("Объём на семена, ц:", self.seeds)
        left.addWidget(data_group)

        self.production_result = QLineEdit()
        self.sales_result = QLineEdit()
        self.ending_result = QLineEdit()
        result_group = QGroupBox("Результаты")
        results = QFormLayout(result_group)
        for label, field in (
            ("Объём производства, ц:", self.production_result),
            ("Общий объём реализации, ц:", self.sales_result),
            ("Остаток на конец периода, ц:", self.ending_result),
        ):
            field.setReadOnly(True)
            results.addRow(label, field)
        left.addWidget(result_group)

        self.production_button = QPushButton("Объём производства")
        self.sales_button = QPushButton("Общий объём реализации")
        self.balance_button = QPushButton("Баланс продукции")
        self.save_button = QPushButton("Сохранить в БД")
        buttons = QGridLayout()
        buttons.addWidget(self.production_button, 0, 0)
        buttons.addWidget(self.sales_button, 0, 1)
        buttons.addWidget(self.balance_button, 1, 0)
        buttons.addWidget(self.save_button, 1, 1)
        left.addLayout(buttons)
        left.addStretch()

        table_group = QGroupBox("Баланс продукции")
        table_layout = QVBoxLayout(table_group)
        self.balance_table = QTableWidget(len(BALANCE_ROWS), 2)
        self.balance_table.setHorizontalHeaderLabels(["Статья баланса", "Объём, ц"])
        self.balance_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.balance_table.setAlternatingRowColors(True)
        row_header = self.balance_table.verticalHeader()
        row_header.hide()
        row_header.setSectionResizeMode(QHeaderView.Fixed)
        row_header.setDefaultSectionSize(self.balance_table.fontMetrics().height() + 12)
        header = self.balance_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        for row, name in enumerate(BALANCE_ROWS):
            self.balance_table.setItem(row, 0, QTableWidgetItem(name))
            amount = QTableWidgetItem()
            amount.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.balance_table.setItem(row, 1, amount)
        self.balance_table.setFixedHeight(
            header.sizeHint().height() + row_header.length() + 2 * self.balance_table.frameWidth()
        )
        table_layout.addWidget(self.balance_table)
        layout.addWidget(table_group, 2, Qt.AlignTop)

        self.crop.currentIndexChanged.connect(self.update_yield)
        self.area.textChanged.connect(self.clear_production)
        self.purchased.textChanged.connect(self.clear_balance)
        self.sold_to_workers.textChanged.connect(self.clear_sales)
        self.sold_to_organizations.textChanged.connect(self.clear_sales)
        self.seeds.textChanged.connect(self.clear_balance)
        self.production_button.clicked.connect(self.calculate_production)
        self.sales_button.clicked.connect(self.calculate_sales)
        self.balance_button.clicked.connect(self.calculate_balance)
        self.save_button.clicked.connect(self.save)
        self.update_yield()

    def update_yield(self):
        self.yield_per_hectare.setText(str(CROP_YIELDS[self.crop.currentText()]))
        self.clear_production()

    def clear_production(self):
        self.production_result.clear()
        self.clear_balance()

    def clear_sales(self):
        self.sales_result.clear()
        self.clear_balance()

    def clear_balance(self):
        self.ending_result.clear()
        self.balance_table.item(0, 1).setText(format_amount(OPENING_STOCK))
        for row in range(1, self.balance_table.rowCount()):
            self.balance_table.item(row, 1).setText("")

    @staticmethod
    def _read_number(field, name):
        try:
            value = float(field.text().strip().replace(",", "."))
        except ValueError:
            value = float("nan")
        if not isfinite(value) or value < 0:
            field.setFocus()
            raise ValueError(f"В поле «{name}» введите число не меньше нуля.")
        return value

    def _production(self):
        area = self._read_number(self.area, "Площадь посева")
        yield_per_hectare = CROP_YIELDS[self.crop.currentText()]
        return area, production_volume(area, yield_per_hectare)

    def _sales(self):
        workers = self._read_number(self.sold_to_workers, "Реализация работникам")
        organizations = self._read_number(
            self.sold_to_organizations, "Реализация сторонним организациям"
        )
        return workers, organizations, total_sales_volume(workers, organizations)

    def calculate_production(self):
        try:
            _, produced = self._production()
        except ValueError as error:
            QMessageBox.warning(self, "Проверьте данные", str(error))
            return
        self.production_result.setText(format_amount(produced))

    def calculate_sales(self):
        try:
            _, _, sold = self._sales()
        except ValueError as error:
            QMessageBox.warning(self, "Проверьте данные", str(error))
            return
        self.sales_result.setText(format_amount(sold))

    def calculate_balance(self):
        try:
            area, produced = self._production()
            purchased = self._read_number(self.purchased, "Объём приобретения")
            workers, organizations, sold = self._sales()
            seeds = self._read_number(self.seeds, "Объём на семена")
            ending_stock = ending_balance(produced, purchased, sold, seeds)
        except ValueError as error:
            QMessageBox.warning(self, "Проверьте данные", str(error))
            return None

        self.production_result.setText(format_amount(produced))
        self.sales_result.setText(format_amount(sold))
        self.ending_result.setText(format_amount(ending_stock))
        amounts = (OPENING_STOCK, produced, purchased, sold, seeds, ending_stock)
        for row, value in enumerate(amounts):
            self.balance_table.item(row, 1).setText(format_amount(value))

        crop = self.crop.currentText()
        return Record(
            crop=crop,
            year=self.year.value(),
            area=area,
            yield_per_hectare=CROP_YIELDS[crop],
            produced=produced,
            purchased=purchased,
            sold_to_workers=workers,
            sold_to_organizations=organizations,
            total_sales=sold,
            seeds=seeds,
            ending_stock=ending_stock,
        )

    def save(self):
        record = self.calculate_balance()
        if record is None:
            return
        try:
            with Session.begin() as session:
                session.add(record)
        except SQLAlchemyError as error:
            QMessageBox.critical(self, "Ошибка базы данных", f"Сохранить запись не удалось.\n{error}")
            return
        self.record_saved.emit()
        QMessageBox.information(self, "Готово", "Запись сохранена.")
