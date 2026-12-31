"""Kiểm thử đầu-cuối (chạy được trên Windows và Linux).

  python tests/windows_e2e.py            -> dòng lệnh, xuất Excel/Word/PDF, cột tùy chọn, kế hoạch tuần
  python tests/windows_e2e.py --gui      -> thêm kiểm thử giao diện + chụp màn hình
  python tests/windows_e2e.py --tasks    -> thêm đăng ký / chạy / gỡ Windows Task Scheduler
  python tests/windows_e2e.py --exe dist\\KiScan\\KiScan.exe  -> chạy bản .exe đã đóng gói

Kết quả (báo cáo, ảnh chụp) được chép vào thư mục e2e_out/ để xem lại.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import test_kiscan  # noqa: E402,F401  (nạp trước: module này tự đặt KISCAN_DATA riêng)
OUT = os.path.join(ROOT, "e2e_out")
RESULTS = []


def step(name):
    def deco(fn):
        def run(*a, **kw):
            t = time.time()
            try:
                fn(*a, **kw)
                RESULTS.append((name, "ĐẠT", f"{time.time() - t:.1f}s"))
                print(f"[ĐẠT] {name}", flush=True)
            except Exception as e:
                RESULTS.append((name, "LỖI", repr(e)))
                print(f"[LỖI] {name}: {e!r}", flush=True)
                import traceback
                traceback.print_exc()
        return run
    return deco


def cli(*args, exe=None, check=True):
    cmd = [exe] if exe else [sys.executable, os.path.join(ROOT, "kiscan_app.py")]
    r = subprocess.run(cmd + list(args), capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=os.environ.copy(), timeout=600)
    if check and r.returncode != 0:
        raise RuntimeError(f"{args} -> {r.returncode}\n{r.stdout}\n{r.stderr}")
    return r.stdout + r.stderr


def make_samples(folder):
    from PIL import Image

    from kiscan.docx_writer import Docx
    from kiscan.pdf_writer import md_to_pdf
    from kiscan.xlsx_writer import Workbook
    from test_kiscan import make_png

    os.makedirs(folder, exist_ok=True)
    d = Docx()
    d.heading("Báo cáo tiến độ dự án cầu Nhật Tân", 0)
    d.paragraph("Dự án cầu Nhật Tân đã hoàn thành 80% khối lượng thi công phần trụ cầu trong tháng 12.")
    d.paragraph("Ban quản lý dự án đề xuất tăng ca để kịp tiến độ bàn giao vào quý 1 năm 2027.")
    d.save(os.path.join(folder, "Tiến độ dự án.docx"))
    wb = Workbook()
    sh = wb.add_sheet("Doanh thu")
    sh.add_table(["Tháng", "Doanh thu (triệu đồng)"], [["Tháng 11", 1200], ["Tháng 12", 1500]])
    wb.save(os.path.join(folder, "Doanh thu quý 4.xlsx"))
    md_to_pdf("# Biên bản nghiệm thu\n\nBiên bản nghiệm thu công trình trường học đã được ký kết giữa "
              "chủ đầu tư và nhà thầu thi công vào cuối tháng mười hai.", os.path.join(folder, "Biên bản.pdf"),
              "Biên bản")
    make_png(os.path.join(folder, "so_do.png"), 800, 600)
    im = Image.new("RGB", (1600, 1200), (90, 140, 200))
    ex = im.getexif()
    ex[271], ex[272], ex[306] = "Canon", "EOS R6", "2026:12:18 09:15:00"
    im.save(os.path.join(folder, "IMG_0001.jpg"), exif=ex)
    with open(os.path.join(folder, "ghi chú.txt"), "w", encoding="utf-8") as f:
        f.write("file txt không được quét")


def latest(folder, ext):
    files = [os.path.join(folder, f) for f in os.listdir(folder) if f.endswith(ext)]
    if not files:
        raise AssertionError(f"Không có file {ext} trong {folder}")
    return max(files, key=os.path.getmtime)


def check_xlsx(path, expect_header=None):
    import openpyxl
    wb = openpyxl.load_workbook(path)
    assert "Chi tiết" in wb.sheetnames, wb.sheetnames
    ws = wb["Chi tiết"]
    header = [c.value for c in ws[1]]
    if expect_header:
        assert header == expect_header, header
    names = [r[header.index("Tên file")].value for r in ws.iter_rows(min_row=2)] if "Tên file" in header else []
    return header, names


def check_pdf(path, must):
    from pypdf import PdfReader
    r = PdfReader(path)
    text = "".join(p.extract_text() or "" for p in r.pages)
    for m in must:
        assert m in text, f"PDF thiếu '{m}'"
    fonts = set()
    for p in r.pages:
        res = p.get("/Resources") or {}
        for f in (res.get("/Font") or {}).values():
            fonts.add(str(f.get_object().get("/BaseFont")))
    return len(r.pages), fonts


def check_docx(path, must):
    import docx  # python-docx
    d = docx.Document(path)
    text = "\n".join(p.text for p in d.paragraphs) + "\n".join(
        c.text for t in d.tables for row in t.rows for c in row.cells)
    for m in must:
        assert m in text, f"Word thiếu '{m}'"
    return len(d.tables)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gui", action="store_true")
    ap.add_argument("--tasks", action="store_true")
    ap.add_argument("--exe")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    work = tempfile.mkdtemp(prefix="kiscan_e2e_")
    docs = os.path.join(work, "Tài liệu công việc")
    data = os.path.join(work, "data")
    os.environ["KISCAN_DATA"] = data
    print("Python", sys.version, "| hệ điều hành:", sys.platform, "| thư mục thử:", work, flush=True)

    @step("Tạo file mẫu Word/Excel/PDF/ảnh (tên tiếng Việt, có dấu cách)")
    def t_samples():
        os.makedirs(docs)
        from kiscan.docx_writer import Docx
        d = Docx()
        d.paragraph("Tài liệu cũ đã có từ trước khi quét lần đầu.")
        d.save(os.path.join(docs, "cũ.docx"))
    t_samples()

    @step("Thêm thư mục + quét lần đầu (lập mốc)")
    def t_baseline():
        out = cli("add-folder", docs)
        assert docs in out, out
        out = cli("scan")
        assert "lập mốc" in out, out
    t_baseline()

    @step("Tạo file mới, sửa file, quét lại -> nhận diện mới/sửa; bỏ qua .txt")
    def t_detect():
        make_samples(docs)
        time.sleep(1.1)
        from kiscan.docx_writer import Docx
        d = Docx()
        d.paragraph("Đã sửa nội dung tài liệu cũ, bổ sung kế hoạch ngân sách năm 2027.")
        d.save(os.path.join(docs, "cũ.docx"))
        out = cli("scan", "--list")
        for n in ("Tiến độ dự án.docx", "Doanh thu quý 4.xlsx", "Biên bản.pdf", "so_do.png", "IMG_0001.jpg"):
            assert "[MỚI]" in out and n in out, f"thiếu {n}:\n{out}"
        assert "[ĐỔI]" in out and "cũ.docx" in out, out
        assert "ghi chú.txt" not in out, out
    t_detect()

    @step("Báo cáo ngày: xuất Excel + Word + PDF (+HTML)")
    def t_report():
        out = cli("report", "--period", "day", "--format", "xlsx,docx,pdf,html", "--no-scan")
        import re
        m = re.search(r"(\d+) mới, (\d+) sửa", out)
        assert m and int(m.group(1)) + int(m.group(2)) == 6, out  # 5 file mới + cũ.docx (tạo hôm nay)
        rep = os.path.join(data, "reports")
        header, names = check_xlsx(latest(rep, ".xlsx"))
        assert "Tiến độ dự án.docx" in names and "ghi chú.txt" not in names, names
        pages, fonts = check_pdf(latest(rep, ".pdf"), ["BÁO CÁO CÔNG VIỆC", "Tiến độ dự án.docx", "Tuần"])
        print("    PDF:", pages, "trang, phông:", fonts)
        check_docx(latest(rep, ".docx"), ["BÁO CÁO CÔNG VIỆC NGÀY", "Doanh thu quý 4.xlsx"])
        for f in os.listdir(rep):
            shutil.copy(os.path.join(rep, f), os.path.join(OUT, "mac_dinh_" + f))
    t_report()

    @step("Cấu hình cột tùy chọn + đổi tên cột + tắt mục -> Excel/PDF theo cột đã chọn")
    def t_columns():
        p = os.path.join(data, "config.json")
        with open(p, encoding="utf-8") as f:
            cfg = json.load(f)
        cfg["report"]["columns"] = ["stt", "ten_file", "loai_file", "so_trang", "kich_thuoc_anh",
                                    "ngay_chup", "thiet_bi", "tom_tat"]
        cfg["report"]["column_labels"] = {"tom_tat": "Nội dung chính", "ten_file": "Tài liệu"}
        cfg["report"]["sections"] = {"theo_thu_muc": False, "theo_ngay": False}
        cfg["report"]["sort_by"] = "ten_file"
        cfg["report"]["accent_color"] = "#2E7D32"
        cfg["report"]["name_pattern"] = "BC_TuyChon_{nam}-W{tuan:02d}_{tu}"
        with open(p, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        cli("report", "--period", "week", "--format", "xlsx,pdf,docx", "--no-scan")
        rep = os.path.join(data, "reports")
        x = latest(rep, ".xlsx")
        assert os.path.basename(x).startswith("BC_TuyChon_"), x
        header, names = check_xlsx(x, ["STT", "Tài liệu", "Loại", "Số trang / sheet", "Kích thước ảnh",
                                       "Ngày chụp", "Thiết bị chụp", "Nội dung chính"])
        assert names == sorted(names, key=str.lower), names
        import openpyxl
        ws = openpyxl.load_workbook(x)["Chi tiết"]
        rows = {r[1].value: [c.value for c in r] for r in ws.iter_rows(min_row=2)}
        assert rows["IMG_0001.jpg"][4] == "1600×1200 px", rows["IMG_0001.jpg"]
        assert rows["IMG_0001.jpg"][6] == "Canon EOS R6", rows["IMG_0001.jpg"]
        assert rows["Doanh thu quý 4.xlsx"][3] == "1 sheet", rows["Doanh thu quý 4.xlsx"]
        assert rows["Biên bản.pdf"][3] == "1 trang", rows["Biên bản.pdf"]
        check_pdf(latest(rep, ".pdf"), ["Nội dung chính", "Canon EOS R6"])
        for f in os.listdir(rep):
            if f.startswith("BC_TuyChon_"):
                shutil.copy(os.path.join(rep, f), os.path.join(OUT, f))
    t_columns()

    @step("Kế hoạch tuần sau: xuất Excel/Word/PDF, số tuần & ngày")
    def t_plan():
        out = cli("plan")
        assert "Kế hoạch tuần" in out, out
        d = os.path.join(data, "plans")
        x = latest(d, ".xlsx")
        import openpyxl
        ws = openpyxl.load_workbook(x).worksheets[0]
        assert str(ws["A1"].value).startswith("KẾ HOẠCH CÔNG VIỆC TUẦN"), ws["A1"].value
        check_pdf(latest(d, ".pdf"), ["KẾ HOẠCH CÔNG VIỆC TUẦN", "Thứ Hai"])
        for f in os.listdir(d):
            if not os.path.isdir(os.path.join(d, f)):
                shutil.copy(os.path.join(d, f), os.path.join(OUT, f))
    t_plan()

    if args.gui:
        gui_tests()
    if args.tasks:
        task_tests()
    if args.exe:
        exe_tests(args.exe, work)

    print("\n===== KẾT QUẢ =====")
    for name, status, info in RESULTS:
        print(f"{status:5} | {name} | {info}")
    with open(os.path.join(OUT, "ket_qua.txt"), "w", encoding="utf-8") as f:
        f.write(f"Python {sys.version}\n{sys.platform}\n\n")
        for r in RESULTS:
            f.write(" | ".join(r) + "\n")
    return 1 if any(s != "ĐẠT" for _, s, _ in RESULTS) else 0


def gui_tests():
    @step("Giao diện: mở cửa sổ, chuyển tab, đổi bảng màu, hộp chọn cột, quét + báo cáo từ giao diện")
    def t_gui():
        from kiscan.cli import setup_logging
        setup_logging()
        from kiscan import gui as gui_mod
        from kiscan.gui import App

        def no_modal(kind):
            def f(title, msg, *a, **kw):
                print(f"    [hộp thoại {kind}] {msg}")
                if kind in ("showerror", "showwarning"):
                    raise AssertionError(msg)
                if kind == "showinfo" and "Hãy thêm" in str(msg):
                    raise AssertionError(msg)
                return True
            return f
        for k in ("showinfo", "showwarning", "showerror", "askyesno", "askokcancel"):
            setattr(gui_mod.messagebox, k, no_modal(k))
        try:
            from PIL import ImageGrab
        except ImportError:
            ImageGrab = None
        app = App()
        app.geometry("1150x720+0+0")
        shots = []

        def shot(name):
            app.update()
            app.update_idletasks()
            time.sleep(0.3)
            app.update()
            if ImageGrab:
                try:
                    x, y = app.winfo_rootx(), app.winfo_rooty()
                    img = ImageGrab.grab(bbox=(x - 8, y - 32, x + app.winfo_width() + 8, y + app.winfo_height() + 8))
                    img.save(os.path.join(OUT, f"giao_dien_{name}.png"))
                    shots.append(name)
                except Exception as e:
                    print("    không chụp được màn hình:", e)

        def wait_worker():
            for _ in range(600):
                app.update()
                if not (app.worker and app.worker.is_alive()):
                    break
                time.sleep(0.05)
            for _ in range(10):
                app.update()
                time.sleep(0.05)

        app.update()
        shot("1_quet")
        app.do_scan()
        wait_worker()
        assert "Đã quét" in app.status.get(), app.status.get()
        app._refresh_scan_history(select_first=True)
        app.nb.select(1)
        for f, v in app.v_formats.items():
            v.set(f in ("xlsx", "docx", "pdf"))
        app.do_report()
        wait_worker()
        assert "Đã lập báo cáo" in app.status.get(), app.status.get()
        shot("2_bao_cao")
        w = app.open_columns_dialog()
        app.update()
        shot_w = getattr(w, "winfo_rootx", None)
        if ImageGrab and shot_w:
            app.update()
            time.sleep(0.3)
            x, y = w.winfo_rootx(), w.winfo_rooty()
            ImageGrab.grab(bbox=(x - 8, y - 32, x + w.winfo_width() + 8, y + w.winfo_height() + 8)).save(
                os.path.join(OUT, "giao_dien_3_chon_cot.png"))
        w.destroy()
        app.nb.select(2)
        app.do_repeat_plan()
        wait_worker()
        shot("4_ke_hoach")
        for i, theme in enumerate(("Tối", "Xanh lá", "Cam ấm", "Tương phản cao")):
            app.v_theme.set(theme)
            app._theme_changed()
            app.nb.select([0, 2, 5, 1][i])
            shot(f"5_mau_{theme.replace(' ', '_')}")
        app.cfg["ui"]["colors"] = {"accent": "#AD1457"}
        app.apply_ui()
        shot("6_mau_tu_chon")
        app.v_theme.set("Sáng")
        app._theme_changed()
        app.cfg["schedule"]["enabled"] = False
        app._on_close()
        print("    ảnh chụp:", shots)
    t_gui()


def task_tests():
    @step("Windows Task Scheduler: cài lịch, kiểm tra lệnh, chạy thử, gỡ")
    def t_tasks():
        if os.name != "nt":
            print("    bỏ qua (không phải Windows)")
            return
        p = os.path.join(os.environ["KISCAN_DATA"], "config.json")
        with open(p, encoding="utf-8") as f:
            cfg = json.load(f)
        for j in cfg["schedule"]["jobs"]:
            j["enabled"] = j["name"] == "BaoCaoNgay"
        with open(p, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        # Task Scheduler không mang theo biến môi trường của tiến trình này -> dùng thư mục data mặc định
        default_data = os.path.join(ROOT, "data")
        os.makedirs(default_data, exist_ok=True)
        shutil.copy(p, os.path.join(default_data, "config.json"))
        env = dict(os.environ)
        env.pop("KISCAN_DATA")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "kiscan_app.py"), "schedule", "install"],
                           capture_output=True, text=True, encoding="utf-8", env=env)
        print("    ", r.stdout.strip(), r.stderr.strip())
        assert "BaoCaoNgay: OK" in r.stdout, r.stdout + r.stderr
        q = subprocess.run(["schtasks", "/Query", "/TN", r"KiScan\BaoCaoNgay", "/XML"],
                           capture_output=True, text=True, errors="replace")
        assert "run-job" in q.stdout and "kiscan_app.py" in q.stdout, q.stdout
        import re
        print("    lệnh trong lịch:", re.findall(r"<Command>(.*?)</Command>.*?<Arguments>(.*?)</Arguments>",
                                                    q.stdout, re.S))
        rep = os.path.join(default_data, "reports")
        before = set(os.listdir(rep)) if os.path.isdir(rep) else set()
        t0 = time.time()
        subprocess.run(["schtasks", "/Run", "/TN", r"KiScan\BaoCaoNgay"], check=True, capture_output=True)
        new = set()
        while time.time() - t0 < 120:
            time.sleep(3)
            if os.path.isdir(rep):
                new = {f for f in os.listdir(rep) if os.path.getmtime(os.path.join(rep, f)) >= t0 - 1} - before
                if any(f.endswith(".xlsx") for f in new) and any(f.endswith(".pdf") for f in new):
                    break
        q2 = subprocess.run(["schtasks", "/Query", "/TN", r"KiScan\BaoCaoNgay", "/V", "/FO", "LIST"],
                            capture_output=True, text=True, errors="replace")
        print("    ", "\n     ".join(l for l in q2.stdout.splitlines() if "Result" in l or "Status" in l))
        assert new, "Task Scheduler không tạo ra báo cáo trong 120 giây"
        print("    báo cáo do Task Scheduler tạo:", sorted(new))
        r = subprocess.run([sys.executable, os.path.join(ROOT, "kiscan_app.py"), "schedule", "uninstall"],
                           capture_output=True, text=True, encoding="utf-8", env=env)
        assert "BaoCaoNgay: đã xóa" in r.stdout, r.stdout
    t_tasks()


def exe_tests(exe, work):
    @step(f"Bản đóng gói .exe: quét + báo cáo Excel/Word/PDF ({os.path.basename(exe)})")
    def t_exe():
        data2 = os.path.join(work, "data_exe")
        os.environ["KISCAN_DATA"] = data2
        docs = os.path.join(work, "Tài liệu công việc")
        cli("add-folder", docs, exe=exe)
        cli("scan", exe=exe)
        cli("report", "--period", "day", "--format", "xlsx,docx,pdf", "--no-scan", exe=exe)
        rep = os.path.join(data2, "reports")
        files = os.listdir(rep)
        assert any(f.endswith(".xlsx") for f in files) and any(f.endswith(".pdf") for f in files) \
            and any(f.endswith(".docx") for f in files), files
        check_pdf(latest(rep, ".pdf"), ["BÁO CÁO CÔNG VIỆC"])
        check_xlsx(latest(rep, ".xlsx"))
        assert os.path.exists(os.path.join(data2, "templates", "mau_bao_cao.md"))
    t_exe()


if __name__ == "__main__":
    raise SystemExit(main())
