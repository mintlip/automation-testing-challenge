"""Tes lokal. Jalankan dengan python -m unittest -v dari folder ini."""
import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from excel_data import LABELS, read_excel
from form_challenge import complete_rows, fast_rows
from invoices import HEADER, invoice_date, money, parse_invoice, write_csv
from ocr_challenge import table, verdict


class FakeTable:
    def __init__(self, pages):
        self.pages = iter(pages)
        self.active = next(self.pages)

    def execute_script(self, script):
        if ".click()" in script:
            self.active = next(self.pages)
        else:
            return self.active


class TestHackathon(unittest.TestCase):
    @patch("form_challenge.time.sleep")
    def test_fast_resume_on_same_record(self, _):
        rows = [{"ein": str(i)} for i in range(50)]
        web = Mock()
        web.execute_async_script.side_effect = [
            {"sent": 15, "checks": 1, "action": "submit", "clicked": True, "waiting": "verify"},
            {"sent": 35, "checks": 1},
        ]
        self.assertEqual(fast_rows(web, rows), 2)
        calls = web.execute_async_script.call_args_list
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1].args[1], rows[15:])
        self.assertEqual(calls[1].args[2], {"action": "submit", "clicked": True})

    @patch("form_challenge.time.sleep")
    def test_practice_popup_while_submitting(self, _):
        web = Mock()
        web.execute_script.side_effect = [{"state": state} for state in
                                         ("filled", "practice", "closing", "sent", "filled", "sent")]
        with tempfile.TemporaryDirectory() as folder:
            web.log_dir = Path(folder)
            self.assertEqual(complete_rows(web, [{"ein": "a"}, {"ein": "b"}]), 1)
        actions = [(c.args[1]["ein"], *c.args[2:]) for c in web.execute_script.call_args_list]
        self.assertEqual(actions, [
            ("a", "fill", False), ("a", "submit", False), ("a", "submit", True),
            ("a", "submit", True), ("b", "fill", False), ("b", "submit", False)
        ])

    def test_date_formats(self):
        self.assertEqual(invoice_date("Jun 1, 2019"), date(2019, 6, 1))
        self.assertEqual(invoice_date("2019-06-21"), date(2019, 6, 21))
        with self.assertRaises(ValueError):
            invoice_date("2019-02-31")

    def test_amount(self):
        self.assertEqual(str(money("$ 1 ,204.80")), "1204.8")
        self.assertEqual(money("413960"), money("4139.60"))
        with self.assertRaises(ValueError):
            money("12A.00")

    def test_tax_check(self):
        fields = ["Demo LLC", "Invoice #123456", "2019-06-12", "120.00", "100.00", "20.00"]
        self.assertEqual(parse_invoice(fields), ["123456", "12-06-2019", "Demo LLC", "120.00"])
        fields[3] = "1200.00"
        with self.assertRaises(ValueError):
            parse_invoice(fields)

    def test_due_today_and_order(self):
        records = [[1, "Z", "21-12-2026", ""], [2, "A", "22-12-2026", ""],
                   [3, "C", "20-12-2026", ""]]
        items = [[str(i), "03-06-2019", "Contoh LLC", "50.00"] for i in range(3)]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "check.csv"
            self.assertEqual(write_csv(records, items, path, date(2026, 12, 21)), 2)
            raw = path.read_bytes()
            self.assertTrue(raw.startswith(b"ID,DueDate,InvoiceNo,InvoiceDate,CompanyName,TotalDue\r\n"))
            rows = list(csv.reader(raw.decode().splitlines()))
            self.assertEqual(rows[0], HEADER)
            self.assertEqual([row[0] for row in rows[1:]], ["Z", "C"])
            self.assertEqual(rows[-1][2], "2")
            self.assertEqual(raw.count(b"\r\n"), 3)

    def test_duplicate_id_is_rejected(self):
        rows = [[1, "X", "01-01-2024", ""], [2, "X", "01-01-2024", ""]]
        with self.assertRaises(ValueError):
            write_csv(rows, [[], []], None)

    def test_table_pagination(self):
        data = [[i, f"id-{i}", "01-01-2024", f"url-{i}"] for i in range(1, 13)]
        browser = FakeTable([(data[:4], True), (data[4:8], True), (data[8:], False)])
        self.assertEqual(table(browser, "preview"), data)

    def test_instructions_are_not_a_verdict(self):
        class Page:
            def find_element(self, *args):
                return self
        web = Page()
        web.text = "Any difference will result in a failed challenge."
        self.assertFalse(verdict(web))
        web.text = "CONGRATS!\nYou beat the challenge in 1.234 seconds."
        self.assertTrue(verdict(web))

    def test_excel_maps_by_header(self):
        # Susunan kolom dibalik agar tes gagal jika posisi di-hardcode.
        columns = list(reversed(list(LABELS)))
        samples = ["05/07/2020", "$110.00", "Python", "Jalan A", "n/a", "Contoh", "01-0000020"]
        sheet = ET.Element("worksheet")
        data = ET.SubElement(sheet, "sheetData")
        for i, values in enumerate([columns] + [samples] * 50, 1):
            row = ET.SubElement(data, "row")
            for letter, value in zip("ABCDEFG", values):
                cell = ET.SubElement(row, "c", r=f"{letter}{i}", t="inlineStr")
                ET.SubElement(ET.SubElement(cell, "is"), "t").text = value
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.xlsx"
            with ZipFile(path, "w") as book:
                book.writestr("xl/worksheets/sheet1.xml", ET.tostring(sheet))
            records = read_excel(path)
        self.assertEqual(len(records), 50)
        self.assertEqual(records[0]["ein"], "01-0000020")
        self.assertEqual(records[-1]["annual saving"], "$110.00")
        self.assertEqual(records[25]["sector"], "n/a")


if __name__ == "__main__":
    unittest.main()
