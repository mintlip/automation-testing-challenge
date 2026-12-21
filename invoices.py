"""OCR dua jenis invoice challenge. Semua nilai dibaca dari piksel JPG."""
import csv
import json
import os
import re
import subprocess
import tempfile
from bisect import bisect_right
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from PIL import Image

HEADER = ["ID", "DueDate", "InvoiceNo", "InvoiceDate", "CompanyName", "TotalDue"]
DATE_FORMAT = "%d-%m-%Y"
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
# Setiap baris di grid menyimpan perusahaan, nomor, tanggal, total, subtotal, pajak.
COLUMNS = (8, 230, 400, 610, 750, 880)
ROW_HEIGHT = 54


def boxes(image):
    """Pilih area teks berdasarkan ukuran dua template yang disediakan situs."""
    if image.size == (816, 1056):
        # Jumlah item bervariasi. Cari baris Total terakhir untuk menemukan
        # posisi subtotal dan pajak yang berjarak sekitar 30 piksel per baris.
        ink = image.crop((660, 500, 770, 880)).point(lambda p: 255 if p < 150 else 0)
        bounds = ink.getbbox()
        if not bounds:
            raise ValueError("Bagian total tidak terbaca")
        bottom = 500 + bounds[3]
        return [(50, 177, 202, 200), (680, 76, 786, 108), (630, 146, 788, 175),
                (650, 179, 779, 208), (655, bottom-76, 770, bottom-53),
                (655, bottom-47, 770, bottom-23)]
    if image.size == (793, 1122):
        return [(48, 50, 234, 95), (618, 122, 750, 145), (642, 99, 758, 123),
                (639, 666, 734, 688), (639, 625, 734, 643), (639, 645, 734, 664)]
    raise ValueError(f"Ukuran invoice baru {image.size}. Cek template sebelum upload.")


def make_grid(files):
    # Satu panggilan OCR untuk seluruh tabel lebih cepat daripada 12 panggilan.
    grid = Image.new("L", (1000, ROW_HEIGHT * len(files)), "white")
    for i, file in enumerate(files):
        with Image.open(file) as source:
            gray = source.convert("L")
        for x, box in zip(COLUMNS, boxes(gray)):
            patch = gray.crop(box)
            y = i * ROW_HEIGHT + (ROW_HEIGHT - patch.height) // 2
            grid.paste(patch, (x, y))
    return grid


class WindowsOCR:
    """Siapkan mesin sebelum Start. Kirim hanya gambar lokal, tanpa API/cloud."""
    def __enter__(self):
        self.temp = tempfile.TemporaryDirectory()
        self.counter = 0
        Image.new("L", (128, 64), "white").save(Path(self.temp.name) / "warmup.png")
        script = Path(__file__).with_name("windows_ocr.ps1").read_text(encoding="utf-8")
        self.process = subprocess.Popen(
            ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            env={**os.environ, "INVOICE_WORK": self.temp.name},
            text=True, encoding="utf-8", errors="replace",
        )
        result = self.process.stdout.readline().strip().lstrip("\ufeff")
        if result != "READY":
            self.__exit__()
            raise RuntimeError("Windows OCR gagal dimulai. " + result)
        return self

    def __exit__(self, *args):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.process.stdout.close()
        self.temp.cleanup()

    def read(self, grid, scale):
        large = grid.resize((grid.width * scale, grid.height * scale), Image.Resampling.LANCZOS)
        self.counter += 1
        large.save(Path(self.temp.name) / f"grid{self.counter}.png", compress_level=1)
        self.process.stdin.write(f"READ{self.counter}\n")
        self.process.stdin.flush()
        response = self.process.stdout.readline()
        if not response.startswith("["):
            raise RuntimeError("Tidak ada respons OCR yang valid. " + response.strip())
        # Masukkan setiap kata ke selnya berdasarkan posisi, urut kiri ke kanan.
        data = [[[] for x in COLUMNS] for _ in range(grid.height // ROW_HEIGHT)]
        for word in json.loads(response):
            row = word["y"] // (scale * ROW_HEIGHT)
            col = bisect_right(COLUMNS, word["x"] / scale + 3) - 1
            if 0 <= row < len(data) and col >= 0:
                data[row][col].append((word["x"], word["text"]))
        return [[" ".join(t for x, t in sorted(cell)) for cell in row] for row in data]


def money(raw):
    # Di kedua template, dua angka terakhir selalu sen. Validasi silang di bawah.
    value = re.sub(r"[\s$,]", "", raw).translate(str.maketrans("Oo", "00"))
    if not re.fullmatch(r"\d+\.?\d{2}", value):
        raise ValueError(f"Nominal tidak jelas {raw!r}")
    return Decimal(value.replace(".", "")) / 100


def invoice_date(raw):
    text = re.sub(r"\s+", "", raw).lower()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return date.fromisoformat(text)
    # Nama bulan Inggris di gambar tetap dikenali pada Windows berbahasa Indonesia.
    match = re.fullmatch(r"([a-z]{3})(\d{1,2}),?(\d{4})", text)
    if not match:
        raise ValueError(f"Tanggal tidak jelas {raw!r}")
    month, day, year = match.groups()
    return date(int(year), MONTHS.index(month) + 1, int(day))


def parse_invoice(fields):
    company, number, issued, total, subtotal, tax = fields
    company = " ".join(company.split())
    if not re.fullmatch(r"[A-Za-z][A-Za-z .&'-]{2,60}", company):
        raise ValueError(f"Nama perusahaan tidak jelas {company!r}")
    number = re.sub(r"(?i)invoice|#|\s", "", number)
    if not re.fullmatch(r"\d{5,6}", number):
        raise ValueError(f"Nomor invoice tidak jelas {number!r}")
    amount, base, vat = map(money, [total, subtotal, tax])
    if amount != base + vat or abs(vat - base * Decimal("0.20")) > Decimal("0.01"):
        raise ValueError(f"Cek total {amount}, subtotal {base} dan pajak {vat}")
    return [number, invoice_date(issued).strftime(DATE_FORMAT), company, f"{amount:.2f}"]


def extract(files, engine):
    grid = make_grid(files)
    errors = []
    for scale in (2, 3, 1):
        cells = engine.read(grid, scale)
        try:
            return [parse_invoice(row) for row in cells]
        except ValueError as error:
            errors.append(str(error))
    raise ValueError("OCR belum konsisten. CSV tidak diunggah. " + " / ".join(errors))


def write_csv(rows, invoices, path, today=None):
    """rows berisi (nomor urut, ID, due date, URL) sesuai urutan tabel."""
    today = today or date.today()
    if not rows or len(rows) != len(invoices):
        raise ValueError("Jumlah baris dan invoice berbeda")
    if [r[0] for r in rows] != list(range(1, len(rows) + 1)):
        raise ValueError("Urutan tabel berubah atau ada halaman terlewat")
    if len({r[1] for r in rows}) != len(rows):
        raise ValueError("Terdapat ID ganda")
    output = []
    for (_, key, due, _), invoice in zip(rows, invoices):
        if datetime.strptime(due, DATE_FORMAT).date() <= today:
            output.append([key, due, *invoice])
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\r\n")
        writer.writerow(HEADER)
        writer.writerows(output)
    return len(output)
