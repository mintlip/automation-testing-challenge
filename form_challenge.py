"""Excel -> validasi -> Start -> temukan tujuh field -> isi dan Submit 50 kali."""
import argparse
import base64
import re
import time
from pathlib import Path

from selenium.common.exceptions import JavascriptException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from browser import ROOT, chrome, evidence, run_folder
from excel_data import read_excel

URL = "https://www.theautomationchallenge.com/"
FIELDS = (ROOT / "fields.js").read_text(encoding="utf-8")


def download_excel(web, folder):
    label = "//*[contains(@class, 'content') and contains(normalize-space(.), 'Download Excel Spreadsheet')]"
    link = WebDriverWait(web, 35).until(
        lambda w: next((el for el in w.find_elements(By.XPATH, label) if el.is_displayed()), None),
        "Tautan Excel tidak ditemukan",
    )
    link.click()
    return WebDriverWait(web, 35, poll_frequency=0.15).until(
        lambda _: next((p for p in folder.glob("*.xlsx") if p.stat().st_size > 0), None),
        "Unduhan gagal. Pakai python form_challenge.py --excel <path-ke-file.xlsx>",
    )


def start_button(web):
    buttons = web.find_elements(By.XPATH, "//button[normalize-space(.)='Start' or normalize-space(.)='START']")
    return next((b for b in buttons if b.is_displayed() and b.is_enabled()), None)


def checkpoint(web, message):
    print(message, flush=True)
    with (web.log_dir / "progres.txt").open("a", encoding="utf-8") as log:
        print(message, file=log)


def start(web, first_row):
    WebDriverWait(web, 45).until(start_button).click()
    waiting_login = False
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        try:
            state = web.execute_script(FIELDS, first_row, "check")["state"]
        except JavascriptException:
            time.sleep(0.15)
            continue
        if state == "login":
            if not waiting_login:
                print("Login atau daftar sendiri di Chrome yang terbuka. Bot tidak membaca password.")
            waiting_login = True
        elif state == "start" and waiting_login:
            # Sesudah login, beberapa sesi kembali ke halaman awal.
            button = start_button(web)
            if button and not any("SIGN UP OR LOGIN" in x.text.upper()
                                  for x in web.find_elements(By.TAG_NAME, "button")):
                button.click()
                waiting_login = False
        elif state not in {"wait", "start"}:
            checkpoint(web, "Form aktif. " + state)
            return
        time.sleep(0.12 if waiting_login else 0.035)
    raise TimeoutError("Form belum aktif. Periksa status login dan tombol Start.")


def complete_rows(web, rows, delay=0.045):
    checks = 0
    for index, record in enumerate(rows, 1):
        mode = "fill"
        clicked = False
        deadline = time.monotonic() + 35
        paused = False
        last = None
        while True:
            last = web.execute_script(FIELDS, record, mode, clicked)
            state = last["state"]
            if state == "practice":
                clicked = True
                checks += 1
                time.sleep(0.012)
            elif state == "filled":
                mode = "submit"
                time.sleep(delay)
            elif state == "sent":
                checkpoint(web, f"Submit {index:02}/{len(rows)}")
                break
            elif state in {"verify", "covered", "login"}:
                if not paused:
                    print("Ada verifikasi atau popup. Selesaikan di Chrome, lalu bot akan lanjut.")
                    deadline = time.monotonic() + 300
                    paused = True
                time.sleep(0.15)
            elif state == "mismatch":
                raise ValueError(f"Baris {index} tidak cocok dengan Excel. Submit dibatalkan.")
            else:
                time.sleep(0.02)
            if time.monotonic() > deadline:
                checkpoint(web, str(last))
                raise TimeoutError(f"Baris {index} belum aman diproses. Detail {last}")
    return checks


def fast_rows(web, rows):
    print("Mode cepat aktif. Checklist latihan ditangani otomatis.")
    web.set_script_timeout(45)
    loop = (ROOT / "fast_rows.js").read_text(encoding="utf-8")
    sent = checks = 0
    resume = {"action": "fill", "clicked": False}
    waiting_since = None
    script = "function step() {\n" + FIELDS + "\n}\n" + loop
    while sent < len(rows):
        status = web.execute_async_script(script, rows[sent:], resume)
        sent += status["sent"]
        checks += status["checks"]
        if status.get("error"):
            raise RuntimeError(f"Mode cepat berhenti di baris {sent + 1}. {status['error']}")
        if sent == len(rows):
            break
        resume = {"action": status["action"], "clicked": status["clicked"]}
        if waiting_since is None or status["sent"]:
            waiting_since = time.monotonic()
            if status["waiting"] in {"verify", "covered", "login"}:
                print(f"Menunggu baris {sent + 1}. Jika verifikasi eksternal muncul, selesaikan di Chrome.")
        if time.monotonic() - waiting_since > 240:
            raise TimeoutError(f"Baris {sent + 1} masih tertahan. {status['waiting']}")
        time.sleep(0.1)
    print(f"Submit {sent}/{len(rows)}")
    return checks


def final_text(web):
    text = web.find_element(By.TAG_NAME, "body").text
    if "Download Excel Spreadsheet" in text and "Instructions" in text:
        return False
    has_score = re.search(r"\d+(?:[.,]\d+)?\s*%", text)
    has_result = re.search(r"congrat|completed|accuracy|score|seconds?|milliseconds?|your time|results?", text, re.I)
    return text if has_score and has_result else False


def score_screenshot(web, folder):
    # Rekam area situs dan skor langsung dari Chrome tanpa menu profil di kanan.
    clip = web.execute_script("""
        const title = [...document.querySelectorAll('div,span,p')]
            .find(el => el.children.length === 0 && /your success rate is/i.test(el.innerText || ''));
        const r = title?.getBoundingClientRect();
        const width = Math.floor(window.innerWidth * 0.81);
        const height = Math.min(window.innerHeight, Math.ceil((r?.bottom || 330) + 75));
        if (r && (r.right > width || r.top < 0 || r.bottom > height)) return null;
        return {x: 0, y: 0, width, height, scale: 1};
    """)
    if clip:
        data = web.execute_cdp_cmd("Page.captureScreenshot", {"format": "png", "clip": clip})
        (folder / "Form-Skor.png").write_bytes(base64.b64decode(data["data"]))


def run(excel=None, delay=0.045, hold=True, fast=False):
    folder = run_folder("form")
    print(f"Folder run ini {folder}")
    web = chrome(folder, keep_login=True)
    web.log_dir = folder
    try:
        web.get(URL)
        file = Path(excel).resolve() if excel else download_excel(web, folder)
        rows = read_excel(file)
        print(f"{len(rows)} baris dari {file.name} siap. Biarkan tab Chrome tetap aktif.")
        start(web, rows[0])
        checks = fast_rows(web, rows) if fast else complete_rows(web, rows, delay)
        checkpoint(web, f"Checklist latihan otomatis {checks} kali")
        WebDriverWait(web, 240, poll_frequency=0.25).until(
            final_text, "Skor belum muncul. Cek tampilan akhir atau verifikasi di Chrome."
        )
        time.sleep(1.25)
        result = web.find_element(By.TAG_NAME, "body").text
        evidence(web, folder, "Form-Hasil", result)
        score_screenshot(web, folder)
        return folder
    except Exception as error:
        print("Proses berhenti.", str(error).split("Stacktrace")[0])
        (folder / "error.txt").write_text(str(error).split("Stacktrace")[0], encoding="utf-8")
        # Hindari merekam layar login atau isian kredensial.
        try:
            if not web.find_elements(By.CSS_SELECTOR, "input[type=password]") and "OR LOGIN" not in web.find_element(By.TAG_NAME, "body").text:
                web.save_screenshot(str(folder / "debug.png"))
        except Exception:
            pass
        raise
    finally:
        if hold:
            input("Tekan Enter untuk menutup Chrome...")
        web.quit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--excel", type=Path, help="File Excel resmi lokal. Default unduh ulang.")
    parser.add_argument("--delay", type=float, default=0.045, help="Jeda sebelum Submit, dalam detik.")
    parser.add_argument("--fast", action="store_true", help="Jalankan loop langsung di tab Chrome.")
    args = parser.parse_args()
    run(args.excel, max(0.0, args.delay), fast=args.fast)
