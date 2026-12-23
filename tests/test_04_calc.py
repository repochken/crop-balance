from input_tab import BALANCE_ROWS, InputTab


def test_balance_button_populates_table_and_result():
    tab = InputTab()
    tab.area.setText("10")
    tab.purchased.setText("100")
    tab.sold_to_workers.setText("200")
    tab.sold_to_organizations.setText("300")
    tab.seeds.setText("50")
    tab.balance_button.click()

    assert tab.production_result.text() == "350,00"
    assert tab.sales_result.text() == "500,00"
    assert tab.ending_result.text() == "1900,00"
    assert tuple(tab.balance_table.item(row, 0).text() for row in range(6)) == BALANCE_ROWS
    assert [tab.balance_table.item(row, 1).text() for row in range(6)] == [
        "2000,00", "350,00", "100,00", "500,00", "50,00", "1900,00",
    ]

    tab.seeds.setText("2500")
    assert tab.ending_result.text() == ""
    assert tab.balance_table.item(5, 1).text() == ""
    tab.balance_button.click()
    assert tab.ending_result.text() == "-550,00"
