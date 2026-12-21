"""Baca workbook resmi tanpa memasang Excel. Semua 350 nilai aslinya berupa teks."""
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

# Header Excel berbeda dengan beberapa label yang muncul di browser.
LABELS = {
    "employer_identification_number": "ein",
    "company_name": "company name",
    "sector": "sector",
    "company_address": "address",
    "automation_tool": "automation tool",
    "annual_automation_saving": "annual saving",
    "date_of_first_project": "date",
}


def cell_text(node):
    return "".join(n.text or "" for n in node.iterfind(".//{*}t"))


def read_excel(path):
    # XLSX terdiri dari beberapa file XML di dalam ZIP. Angka pada sel bertipe
    # 's' adalah indeks ke sharedStrings, bukan nilai yang harus diketik.
    with ZipFile(path) as book:
        strings = []
        if "xl/sharedStrings.xml" in book.namelist():
            strings = [cell_text(si) for si in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))

    data = []
    for row in sheet.findall(".//{*}sheetData/{*}row"):
        values = {}
        for cell in row.findall("{*}c"):
            column = cell.get("r").rstrip("0123456789")
            raw = cell.findtext("{*}v", "")
            kind = cell.get("t")
            if kind == "s":
                raw = strings[int(raw)]
            elif kind == "inlineStr":
                raw = cell_text(cell)
            elif raw and kind != "str":
                raise ValueError("Ada angka atau tanggal yang diformat ulang. Gunakan Excel asli.")
            if raw:
                values[column] = raw
        if values:
            data.append(values)

    if len(data) != 51:
        raise ValueError(f"Perlu 50 baris data. Ditemukan {max(0, len(data)-1)}.")
    headers = {col: title.strip().lower() for col, title in data[0].items()}
    if set(headers.values()) != set(LABELS) or len(headers) != len(LABELS):
        raise ValueError("Header Excel tidak cocok dengan 7 kolom resmi.")
    records = []
    for index, row in enumerate(data[1:], 2):
        if row.keys() != headers.keys():
            raise ValueError(f"Baris Excel {index} tidak lengkap.")
        records.append({LABELS[headers[col]]: value for col, value in row.items()})
    return records
