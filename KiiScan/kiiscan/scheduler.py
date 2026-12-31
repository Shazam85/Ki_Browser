"""Lịch trình tự động.

Hai cách:
 1. Bộ hẹn giờ trong ứng dụng (khi KiiScan đang mở / chạy `kiiscan schedule run`).
 2. Đăng ký vào Windows Task Scheduler (chạy cả khi chưa mở ứng dụng).
"""
import json
import logging
import os
import subprocess
import sys
import threading
import time
from datetime import datetime

from .jobs import run_job
from .paths import app_root, data_path
from .timeutil import DAY_KEYS

log = logging.getLogger("kiiscan")
TASK_FOLDER = "KiiScan"


def _state_path():
    return data_path("schedule_state.json")


def load_state() -> dict:
    try:
        with open(_state_path(), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def save_state(state: dict):
    with open(_state_path(), "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def is_due(job: dict, now: datetime, last_run: float | None, catch_up=True) -> bool:
    if not job.get("enabled", True):
        return False
    every = job.get("every_minutes")
    if every:
        return last_run is None or (now.timestamp() - last_run) >= float(every) * 60
    days = job.get("days") or []
    if days and DAY_KEYS[now.weekday()] not in days:
        return False
    try:
        hh, mm = map(int, str(job.get("time", "17:00")).split(":"))
    except ValueError:
        return False
    target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if now < target:
        return False
    if last_run is not None and last_run >= target.timestamp():
        return False  # hôm nay đã chạy
    if not catch_up and (now - target).total_seconds() > 300:
        return False
    return True


class Scheduler(threading.Thread):
    def __init__(self, get_cfg, db, on_message=None, interval=30):
        super().__init__(daemon=True, name="KiiScanScheduler")
        self.get_cfg = get_cfg
        self.db = db
        self.on_message = on_message
        self.interval = interval
        self.stop_event = threading.Event()
        self.busy = threading.Lock()

    def stop(self):
        self.stop_event.set()

    def tick(self):
        cfg = self.get_cfg()
        scfg = cfg.get("schedule", {})
        if not scfg.get("enabled"):
            return
        state = load_state()
        now = datetime.now()
        for job in scfg.get("jobs", []):
            name = job.get("name", "?")
            if is_due(job, now, state.get(name), scfg.get("catch_up", True)):
                if not self.busy.acquire(blocking=False):
                    return
                try:
                    state[name] = time.time()
                    save_state(state)
                    msg = run_job(cfg, self.db, job)
                    if self.on_message:
                        self.on_message(f"[Lịch {name}] {msg}")
                except Exception as e:
                    log.exception("Lỗi khi chạy lịch %s", name)
                    if self.on_message:
                        self.on_message(f"[Lịch {name}] LỖI: {e}")
                finally:
                    self.busy.release()

    def run(self):
        while not self.stop_event.is_set():
            try:
                self.tick()
            except Exception:
                log.exception("Lỗi bộ hẹn giờ")
            self.stop_event.wait(self.interval)


# ---------- Windows Task Scheduler ----------

def _launcher_command(job_name: str) -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" run-job "{job_name}"'
    py = sys.executable
    pyw = os.path.join(os.path.dirname(py), "pythonw.exe")
    if os.path.exists(pyw):
        py = pyw  # chạy ngầm, không hiện cửa sổ đen
    script = os.path.join(app_root(), "kiiscan_app.py")
    return f'"{py}" "{script}" run-job "{job_name}"'


def schtasks_commands(cfg: dict) -> list:
    cmds = []
    for job in cfg.get("schedule", {}).get("jobs", []):
        if not job.get("enabled", True):
            continue
        name = f"{TASK_FOLDER}\\{job['name']}"
        tr = _launcher_command(job["name"])
        if job.get("every_minutes"):
            m = max(1, int(job["every_minutes"]))
            cmds.append(["schtasks", "/Create", "/F", "/TN", name, "/TR", tr, "/SC", "MINUTE",
                         "/MO", str(m)])
            continue
        days = job.get("days") or []
        base = ["schtasks", "/Create", "/F", "/TN", name, "/TR", tr, "/ST", job.get("time", "17:00")]
        if days and len(days) < 7:
            base += ["/SC", "WEEKLY", "/D", ",".join(d.upper() for d in days)]
        else:
            base += ["/SC", "DAILY"]
        cmds.append(base)
    return cmds


def install_windows_tasks(cfg: dict) -> str:
    if os.name != "nt":
        return "Chỉ hỗ trợ trên Windows. Trên Linux/macOS hãy dùng cron: " + \
               "\n".join(f"  {_cron_line(j)}" for j in cfg.get("schedule", {}).get("jobs", [])
                         if j.get("enabled", True))
    out = []
    for c in schtasks_commands(cfg):
        r = subprocess.run(c, capture_output=True, text=True, errors="replace")
        out.append(f"{c[4].split(chr(92))[-1]}: {'OK' if r.returncode == 0 else 'LỖI ' + (r.stderr or r.stdout).strip()}")
    return "\n".join(out) or "Không có lịch nào đang bật."


def uninstall_windows_tasks(cfg: dict) -> str:
    if os.name != "nt":
        return "Chỉ hỗ trợ trên Windows."
    out = []
    for job in cfg.get("schedule", {}).get("jobs", []):
        r = subprocess.run(["schtasks", "/Delete", "/F", "/TN", f"{TASK_FOLDER}\\{job['name']}"],
                           capture_output=True, text=True)
        out.append(f"{job['name']}: {'đã xóa' if r.returncode == 0 else 'không có'}")
        subprocess.run(["schtasks", "/Delete", "/F", "/TN", f"KiScan\\{job['name']}"],  # lịch của bản KiScan cũ
                       capture_output=True, text=True)
    return "\n".join(out)


def _cron_line(job):
    cmd = f'cd "{app_root()}" && {sys.executable} kiiscan_app.py run-job "{job["name"]}"'
    if job.get("every_minutes"):
        return f"*/{int(job['every_minutes'])} * * * * {cmd}"
    hh, mm = str(job.get("time", "17:00")).split(":")
    days = job.get("days") or []
    dow = ",".join(str((DAY_KEYS.index(d) + 1) % 7) for d in days) if days else "*"
    return f"{int(mm)} {int(hh)} * * {dow} {cmd}"
