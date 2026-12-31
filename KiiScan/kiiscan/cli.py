"""Giao diện dòng lệnh. Chạy không tham số để mở giao diện đồ họa."""
import argparse
import logging
import os
import sys
import time
from datetime import date
from logging.handlers import RotatingFileHandler

from . import __version__
from . import timeutil as tu
from .config import load_config, save_config
from .paths import data_dir, data_path


def setup_logging(verbose=False):
    log = logging.getLogger("kiiscan")
    if log.handlers:
        return log
    log.setLevel(logging.INFO)
    fh = RotatingFileHandler(data_path("kiiscan.log"), maxBytes=2_000_000, backupCount=3,
                             encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%d/%m/%Y %H:%M:%S"))
    log.addHandler(fh)
    if verbose and sys.stderr:
        sh = logging.StreamHandler()
        sh.setFormatter(logging.Formatter("%(message)s"))
        log.addHandler(sh)
    return log


def _print(*a):
    try:
        print(*a)
    except (UnicodeEncodeError, AttributeError, OSError):
        pass


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    argv = sys.argv[1:] if argv is None else argv
    p = argparse.ArgumentParser(prog="kiiscan", description="KiiScan - quét file, tóm tắt, báo cáo, kế hoạch tuần")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd")

    sub.add_parser("gui", help="Mở giao diện (mặc định)")
    s = sub.add_parser("scan", help="Quét thay đổi ngay")
    s.add_argument("folders", nargs="*", help="Thư mục/ổ đĩa (mặc định: theo cấu hình)")
    s.add_argument("--list", action="store_true", help="In danh sách file mới/đổi")

    r = sub.add_parser("report", help="Lập báo cáo")
    r.add_argument("--period", default="day", choices=list(tu.PERIODS))
    r.add_argument("--date", help="Ngày tham chiếu dd/mm/yyyy (cho day/week/month)")
    r.add_argument("--from", dest="date_from", help="Từ ngày dd/mm/yyyy (period=range)")
    r.add_argument("--to", dest="date_to", help="Đến ngày dd/mm/yyyy (period=range)")
    r.add_argument("--format", help="md,html,docx,csv,txt")
    r.add_argument("--no-scan", action="store_true", help="Không quét trước khi báo cáo")

    pl = sub.add_parser("plan", help="Lập / lặp kế hoạch cho tuần sau")
    pl.add_argument("--date", help="Ngày trong tuần hiện tại (mặc định hôm nay)")
    pl.add_argument("--repeat-all", action="store_true", help="Lặp lại toàn bộ việc của tuần này")
    pl.add_argument("--show", action="store_true", help="In kế hoạch ra màn hình")

    sub.add_parser("week", help="Xem thông tin tuần/ngày hôm nay")

    a = sub.add_parser("add-folder", help="Thêm thư mục/ổ đĩa cần theo dõi")
    a.add_argument("folders", nargs="+")
    rm = sub.add_parser("remove-folder", help="Bỏ theo dõi thư mục")
    rm.add_argument("folders", nargs="+")

    j = sub.add_parser("run-job", help="Chạy 1 lịch theo tên (dùng cho Task Scheduler)")
    j.add_argument("name")

    sc = sub.add_parser("schedule", help="Lịch trình: run | install | uninstall | list")
    sc.add_argument("action", choices=["run", "install", "uninstall", "list"])

    hs = sub.add_parser("hoso", help="Hồ sơ cấp phép: list | add | import | export | canh-bao | history")
    hs.add_argument("action", choices=["list", "add", "import", "export", "canh-bao", "history"])
    hs.add_argument("file", nargs="?", help="File Excel/CSV để nhập (import)")
    for k in ("ma_ho_so", "doanh_nghiep", "ma_so_dn", "linh_vuc", "thu_tuc", "kenh", "ngay_nhan", "so_ngay",
              "han_xl", "trang_thai", "can_bo", "ngay_hoan_thanh", "so_giay_phep", "han_giay_phep", "ghi_chu"):
        hs.add_argument("--" + k.replace("_", "-"), dest=k)
    hs.add_argument("--format", default="xlsx", help="xlsx,docx,pdf (export)")

    ld = sub.add_parser("lanhdao", help="Báo cáo lãnh đạo: kết quả giải quyết hồ sơ + cảnh báo + văn bản")
    ld.add_argument("--period", default="month", choices=list(tu.PERIODS))
    ld.add_argument("--date", help="Ngày tham chiếu dd/mm/yyyy")
    ld.add_argument("--from", dest="date_from")
    ld.add_argument("--to", dest="date_to")
    ld.add_argument("--format", help="xlsx,docx,pdf,html")

    bk = sub.add_parser("backup", help="Sao lưu dữ liệu ra file .zip (hoặc --restore file.zip)")
    bk.add_argument("--dir", help="Thư mục lưu bản sao (mặc định data/backup)")
    bk.add_argument("--restore", help="Khôi phục từ file .zip")

    ng = sub.add_parser("ngay-nghi", help="Xem ngày nghỉ lễ, Tết trong năm / tính hạn theo ngày làm việc")
    ng.add_argument("--nam", type=int, default=date.today().year)
    ng.add_argument("--tu", help="Ngày nhận dd/mm/yyyy để tính hạn")
    ng.add_argument("--so-ngay", type=int, help="Số ngày làm việc")

    args = p.parse_args(argv)
    if args.cmd in (None, "gui"):
        setup_logging()
        from .gui import run_gui
        return run_gui()

    setup_logging(verbose=True)
    cfg = load_config()
    from .db import Database
    db = Database()

    if args.cmd == "week":
        today = date.today()
        w = tu.week_info(today)
        _print(tu.vn_full(today))
        _print(f"Tuần {w['week']:02d}/{w['year']}: từ {tu.fmt_date(w['monday'])} đến "
               f"{tu.fmt_date(w['sunday'])} — năm {w['year']} có {w['weeks_in_year']} tuần")
        return 0

    if args.cmd == "ngay-nghi":
        from .ngaylamviec import Calendar
        cal = Calendar(cfg)
        if args.tu and args.so_ngay is not None:
            han = cal.add_working_days(tu.parse_date(args.tu), args.so_ngay)
            _print(f"Nhận {args.tu} + {args.so_ngay} ngày làm việc -> hạn: {tu.vn_full(han)}")
            return 0
        _print(f"Ngày nghỉ lễ, Tết năm {args.nam} (đã gồm nghỉ bù):")
        for dd in cal.holidays_in(args.nam):
            _print("  ", tu.vn_full(dd))
        return 0

    if args.cmd == "backup":
        from .backup import make_backup, restore_backup
        if args.restore:
            db.close()
            names = restore_backup(args.restore)
            _print(f"Đã khôi phục {len(names)} file.")
            return 0
        _print("Đã sao lưu:", make_backup(cfg, args.dir))
        return 0

    if args.cmd == "hoso":
        return _cmd_hoso(args, cfg, db)

    if args.cmd == "lanhdao":
        from .lanhdao import build as build_lanhdao
        start = tu.parse_date(args.date_from or args.date) if (args.date_from or args.date) else None
        end = tu.parse_date(args.date_to) if args.date_to else None
        fmts = [f.strip() for f in args.format.split(",")] if args.format else None
        r = build_lanhdao(cfg, db, args.period, start, end, fmts)
        t = r["context"]["tong"]
        _print(f"Kỳ: {r['context']['ky_bao_cao']} — nhận {t['tong']} hồ sơ, đã giải quyết {t['da_gq']} "
               f"(đúng hạn {r['context']['ty_le']}), đang giải quyết {t['dang_gq']} ({t['dang_qua_han']} quá hạn)")
        for x in r["paths"]:
            _print("  ->", x)
        for w in r.get("warnings", []):
            _print("  [!]", w)
        return 0

    if args.cmd == "add-folder":
        for f in args.folders:
            f = os.path.abspath(f)
            if f not in cfg["folders"]:
                cfg["folders"].append(f)
        save_config(cfg)
        _print("Đang theo dõi:\n  " + "\n  ".join(cfg["folders"]))
        return 0
    if args.cmd == "remove-folder":
        rmset = {os.path.abspath(f) for f in args.folders}
        cfg["folders"] = [f for f in cfg["folders"] if f not in rmset]
        save_config(cfg)
        _print("Đang theo dõi:\n  " + "\n  ".join(cfg["folders"]))
        return 0

    from .scanner import Scanner
    if args.cmd == "scan":
        folders = [os.path.abspath(f) for f in args.folders] or None
        if not (folders or cfg["folders"]):
            _print("Chưa có thư mục nào. Dùng: kiiscan add-folder <thư mục>")
            return 1
        res = Scanner(cfg, db).scan(folders, progress=lambda m, n: _print(m))
        if args.list:
            for k, lst in (("MỚI", res.new), ("ĐỔI", res.modified), ("XÓA", res.deleted)):
                for x in lst:
                    _print(f"[{k}] {x}")
        return 0

    if args.cmd == "report":
        from .report import build_report
        if not args.no_scan and cfg["report"].get("scan_before_report", True) and cfg["folders"]:
            Scanner(cfg, db).scan(trigger="report")
        start = tu.parse_date(args.date_from or args.date) if (args.date_from or args.date) else None
        end = tu.parse_date(args.date_to) if args.date_to else None
        fmts = [f.strip() for f in args.format.split(",")] if args.format else None
        r = build_report(cfg, db, args.period, start, end, fmts, progress=lambda m, n: None)
        _print(f"Kỳ: {r['context']['ky_bao_cao']} — {r['context']['so_moi']} mới, "
               f"{r['context']['so_sua']} sửa, {r['context']['so_xoa']} xóa")
        for x in r["paths"]:
            _print("  ->", x)
        for w in r.get("warnings", []):
            _print("  [!]", w)
        return 0

    if args.cmd == "plan":
        from .planner import create_next_week_plan, render_plan_md, save_plan
        ref = tu.parse_date(args.date) if args.date else date.today()
        plan = create_next_week_plan(cfg, db, ref, repeat_all=args.repeat_all or None, save=False)
        paths = save_plan(cfg, plan)
        _print(f"Kế hoạch tuần {plan['week']:02d}/{plan['year']} "
               f"({tu.fmt_date(date.fromisoformat(plan['start']))} – "
               f"{tu.fmt_date(date.fromisoformat(plan['end']))}): {len(plan['tasks'])} việc")
        for x in paths:
            _print("  ->", x)
        if args.show:
            _print(render_plan_md(plan, cfg))
        return 0

    from . import scheduler as sch
    if args.cmd == "run-job":
        job = next((x for x in cfg["schedule"]["jobs"] if x.get("name") == args.name), None)
        if not job:
            _print(f"Không có lịch tên '{args.name}'")
            return 1
        from .jobs import run_job
        state = sch.load_state()
        state[args.name] = time.time()  # để bộ hẹn giờ trong app không chạy trùng
        sch.save_state(state)
        _print(run_job(cfg, db, job))
        return 0

    if args.cmd == "schedule":
        if args.action == "list":
            for x in cfg["schedule"]["jobs"]:
                _print(x)
            if os.name == "nt":
                for c in sch.schtasks_commands(cfg):
                    _print(" ".join(c))
            else:
                _print("Dòng cron gợi ý (crontab -e):")
                for x in cfg["schedule"]["jobs"]:
                    if x.get("enabled", True):
                        _print("  " + sch._cron_line(x))
        elif args.action == "install":
            _print(sch.install_windows_tasks(cfg))
        elif args.action == "uninstall":
            _print(sch.uninstall_windows_tasks(cfg))
        else:
            def forced_cfg():
                c = load_config()
                c["schedule"]["enabled"] = True  # chạy lệnh này nghĩa là muốn bật lịch
                return c
            _print(f"Bộ hẹn giờ đang chạy (dữ liệu: {data_dir()}). Nhấn Ctrl+C để dừng.")
            s = sch.Scheduler(forced_cfg, db, on_message=_print)
            s.start()
            try:
                while s.is_alive():
                    s.join(1)
            except KeyboardInterrupt:
                s.stop()
        return 0
    return 0


def _cmd_hoso(args, cfg, db):
    from .hoso import FIELDS, HoSoStore, vn
    from .jobs import canh_bao_text
    store = HoSoStore(db, cfg)
    if args.action == "add":
        data = {k: getattr(args, k) for k in FIELDS if getattr(args, k, None) not in (None, "")}
        hid = store.save(data)
        r = store.get(hid)
        _print(f"Đã lưu {r['ma_ho_so']}: {r['thu_tuc'] or ''} — hạn {vn(r['han_xl'])} ({store.tinh_trang(r)[1]})")
        return 0
    if args.action == "import":
        if not args.file:
            _print("Cần đường dẫn file Excel/CSV")
            return 1
        from .xlsx_reader import read_table
        res = store.import_rows(read_table(args.file))
        _print(f"Nhập xong: thêm {res['them']}, cập nhật {res['cap_nhat']}, bỏ qua {res['bo_qua']} "
               f"(cột nhận ra: {', '.join(res['cot'])})")
        for e in res["loi"][:20]:
            _print("  [!]", e)
        return 0
    if args.action == "export":
        from .lanhdao import export_list
        for p in export_list(cfg, db, formats=[f.strip() for f in args.format.split(",")]):
            _print("  ->", p)
        return 0
    if args.action == "canh-bao":
        cb = store.canh_bao()
        _print(canh_bao_text(cb))
        for key in ("qua_han", "den_han_hom_nay", "sap_han"):
            for r in cb[key]:
                _print(f"  [{r['_tinh_trang']}] {r['ma_ho_so']} {r['doanh_nghiep'] or ''} — {r['thu_tuc'] or ''}"
                       f" — hạn {vn(r['han_xl'])} — {r['can_bo'] or 'chưa giao'}")
        return 2 if cb["qua_han"] else 0
    if args.action == "history":
        for h in store.history(limit=100):
            _print(f"{tu.fmt_dt(h['thoi_gian'])} {h['ma_ho_so']} [{h['hanh_dong']}] {h['noi_dung']}")
        return 0
    for r in store.all():
        _print(f"{r['ma_ho_so']:<18} {vn(r['ngay_nhan'])} → {vn(r['han_xl'])}  {r['trang_thai']:<15} "
               f"{store.tinh_trang(r)[1]:<28} {r['doanh_nghiep'] or ''} — {r['thu_tuc'] or ''}")
    return 0
