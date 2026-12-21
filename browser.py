"""Chrome khusus demo. Tidak memakai profil Chrome pribadi."""
import os
from datetime import datetime
from pathlib import Path

from selenium import webdriver
from selenium.common.exceptions import SessionNotCreatedException
from selenium.webdriver.chrome.service import Service

ROOT = Path(__file__).resolve().parent


def run_folder(task):
    folder = ROOT / "hasil" / f"{task}_{datetime.now():%Y%m%d_%H%M%S_%f}"
    folder.mkdir(parents=True)
    return folder


def cached_driver():
    # Pakai ChromeDriver lokal hanya jika versi mayor cocok dengan Chrome.
    major = None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Google\Chrome\BLBeacon") as key:
            major = winreg.QueryValueEx(key, "version")[0].split(".")[0]
    except (ImportError, OSError):
        pass
    if not major:
        for name in ["ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"]:
            if name not in os.environ:
                continue
            app = Path(os.environ[name]) / "Google" / "Chrome" / "Application"
            versions = [p.name for p in app.glob("[0-9]*.*") if p.is_dir()]
            if versions:
                major = str(max(int(v.split(".")[0]) for v in versions if v.split(".")[0].isdigit()))
                break
    if major:
        folder = Path.home() / ".cache" / "selenium" / "chromedriver" / "win64"
        choices = list(folder.glob(f"{major}.*/chromedriver.exe"))
        if choices:
            return max(choices, key=lambda path: path.stat().st_mtime)
    return None


def chrome(folder, keep_login=False, headless=False):
    options = webdriver.ChromeOptions()
    options.add_argument("--window-size=1600,1000")
    if headless:
        options.add_argument("--headless=new")
    if keep_login:
        profile = Path(os.environ.get("LOCALAPPDATA", ROOT)) / "MiniHackathon" / "Chrome"
        options.add_argument(f"--user-data-dir={profile}")
    options.add_experimental_option("prefs", {
        "download.default_directory": str(folder.resolve()),
        "download.prompt_for_download": False,
        "credentials_enable_service": False,
        "profile.password_manager_enabled": False,
    })
    driver = cached_driver()
    try:
        web = webdriver.Chrome(service=Service(str(driver)) if driver else Service(), options=options)
    except SessionNotCreatedException as exc:
        if not driver or "version" not in str(exc).lower():
            raise
        web = webdriver.Chrome(options=options)
    web.set_page_load_timeout(60)
    web.set_script_timeout(40)
    return web


def evidence(web, directory, label, text):
    """Ambil tampilan browser apa adanya. Jangan tambahkan angka ke screenshot."""
    (directory / "hasil.txt").write_text(text, encoding="utf-8")
    target = directory / (label + ".png")
    if not web.save_screenshot(str(target)):
        raise OSError("Screenshot gagal disimpan")
    print(f"Screenshot tersimpan di {target}")
    print(text[-550:])
