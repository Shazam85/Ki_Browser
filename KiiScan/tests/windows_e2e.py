"""Kiểm thử đầu-cuối (chạy được trên Windows và Linux).

  python tests/windows_e2e.py            -> dòng lệnh, xuất Excel/Word/PDF, cột tùy chọn, kế hoạch tuần
  python tests/windows_e2e.py --gui      -> thêm kiểm thử giao diện + chụp màn hình
  python tests/windows_e2e.py --tasks    -> thêm đăng ký / chạy / gỡ Windows Task Scheduler
  python tests/windows_e2e.py --exe dist\\KiiScan\\KiiScan.exe  -> chạy bản .exe đã đóng gói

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
import test_kiiscan  # noqa: E402,F401  (nạp trước: module này tự đặt KIISCAN_DATA riêng)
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


BIN = None  # --bin: chạy toàn bộ kiểm thử dòng lệnh với bản KiiScan Rust (KiiScan.exe)


def base_cmd():
    return [BIN] if BIN else [sys.executable, os.path.join(ROOT, "kiiscan_app.py")]


def cli(*args, exe=None, check=True):
    cmd = [exe] if exe else base_cmd()
    r = subprocess.run(cmd + list(args), capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=os.environ.copy(), timeout=600)
    if check and r.returncode != 0:
        raise RuntimeError(f"{args} -> {r.returncode}\n{r.stdout}\n{r.stderr}")
    return r.stdout + r.stderr


def make_samples(folder):
    from PIL import Image

    from kiiscan.docx_writer import Docx
    from kiiscan.pdf_writer import md_to_pdf
    from kiiscan.xlsx_writer import Workbook
    from test_kiiscan import make_png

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
    q = Docx()
    for line in QD_TEXT.splitlines():
        q.paragraph(line)
    q.save(os.path.join(folder, "QĐ cấp phép thành viên TTTC.docx"))


QD_TEXT = """ỦY BAN NHÂN DÂN
THÀNH PHỐ HỒ CHÍ MINH
CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
Số: 1234/QĐ-UBND
MẬT
KHẨN
Thành phố Hồ Chí Minh, ngày 15 tháng 12 năm 2026
QUYẾT ĐỊNH
Về việc cấp phép thành viên Trung tâm tài chính quốc tế cho Công ty TNHH Delta Capital
Căn cứ Nghị quyết số 222/2025/QH15; xét hồ sơ của Công ty TNHH Delta Capital, mã số doanh nghiệp: 0319876543.
Thành viên Trung tâm tài chính quốc tế thực hiện báo cáo trước ngày 30/06/2027."""


def make_hoso_xlsx(path):
    """Danh sách hồ sơ theo mẫu thường gặp ở bộ phận một cửa (tiêu đề cột có dấu, có dòng tiêu đề bảng)."""
    from datetime import date, timedelta
    from kiiscan.xlsx_writer import Workbook
    t = date.today()
    f = lambda d: d.strftime("%d/%m/%Y")  # noqa: E731
    wb = Workbook()
    sh = wb.add_sheet("Hồ sơ")
    sh.add_row(["SỔ THEO DÕI HỒ SƠ TIẾP NHẬN"])
    sh.add_table(["STT", "Số hồ sơ", "Tên doanh nghiệp", "Mã số thuế", "Tên thủ tục", "Kênh tiếp nhận",
                  "Ngày tiếp nhận", "Tình trạng", "Cán bộ thụ lý", "Ngày trả kết quả", "Số GCN", "Hiệu lực đến"],
                 [[1, "MC-001", "Công ty TNHH Alpha", "0312345678", "Đăng ký thành lập doanh nghiệp", "Trực tuyến",
                   f(t - timedelta(days=20)), "Đã trả kết quả", "Nguyễn Văn An", f(t - timedelta(days=18)),
                   "0312345678", f(t + timedelta(days=20))],
                  [2, "MC-002", "Beta Capital Ltd", "", "Đăng ký thành viên Trung tâm tài chính quốc tế", "Trực tuyến",
                   f(t - timedelta(days=60)), "Đang thẩm định", "Trần Thị Bình", "", "", ""],
                  [3, "MC-003", "Gamma JSC", "0109999999", "Cấp Giấy chứng nhận đăng ký đầu tư", "Trực tiếp",
                   f(t), "Mới tiếp nhận", "Nguyễn Văn An", "", "", ""],
                  [4, "MC-004", "Omega Fintech", "", "Cấp phép tham gia cơ chế thử nghiệm (sandbox) tại TTTC quốc tế",
                   "Trực tuyến", f(t - timedelta(days=3)), "Chờ bổ sung", "Trần Thị Bình", "", "", ""]])
    wb.save(path)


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
    ap.add_argument("--bin", help="kiểm thử bản Rust: đường dẫn KiiScan(.exe)")
    args = ap.parse_args()
    global BIN
    BIN = os.path.abspath(args.bin) if args.bin else None
    os.makedirs(OUT, exist_ok=True)
    work = tempfile.mkdtemp(prefix="kiiscan_e2e_")
    docs = os.path.join(work, "Tài liệu công việc")
    data = os.path.join(work, "data")
    os.environ["KIISCAN_DATA"] = data
    print("Python", sys.version, "| hệ điều hành:", sys.platform, "| thư mục thử:", work, flush=True)

    @step("Tạo file mẫu Word/Excel/PDF/ảnh (tên tiếng Việt, có dấu cách)")
    def t_samples():
        os.makedirs(docs)
        from kiiscan.docx_writer import Docx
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
        from kiiscan.docx_writer import Docx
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
        assert m and int(m.group(1)) + int(m.group(2)) == 7, out  # 6 file mới + cũ.docx (tạo hôm nay)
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

    @step("Văn bản hành chính: nhận số/ký hiệu, trích yếu, độ mật/khẩn, lĩnh vực -> Sổ văn bản")
    def t_vanban():
        cli("report", "--period", "day", "--format", "md,xlsx", "--no-scan")
        rep = os.path.join(data, "reports")
        with open(latest(rep, ".md"), encoding="utf-8") as f:
            md = f.read()
        for m in ("1234/QĐ-UBND", "Sổ văn bản", "MẬT / KHẨN", "Trung tâm tài chính quốc tế"):
            assert m in md, f"thiếu '{m}'"
        import openpyxl
        wb = openpyxl.load_workbook(latest(rep, ".xlsx"))
        assert "Sổ văn bản" in wb.sheetnames, wb.sheetnames
        row = [c.value for c in list(wb["Sổ văn bản"].iter_rows(min_row=2))[0]]
        assert row[1] == "1234/QĐ-UBND" and row[2] == "15/12/2026" and row[3] == "Quyết định", row
    t_vanban()

    @step("Hồ sơ cấp phép: nhập Excel, hạn theo ngày làm việc, cảnh báo, báo cáo lãnh đạo Excel/Word/PDF, sao lưu")
    def t_hoso():
        x = os.path.join(work, "Sổ theo dõi hồ sơ.xlsx")
        make_hoso_xlsx(x)
        out = cli("hoso", "import", x)
        assert "thêm 4" in out, out
        out = cli("hoso", "add", "--doanh-nghiep", "Công ty CP Sigma", "--thu-tuc", "Cấp giấy phép xây dựng",
                  "--can-bo", "Lê Văn Cường")
        assert "Đã lưu HS-" in out, out
        out = cli("hoso", "canh-bao", check=False)
        assert "quá hạn" in out and "MC-002" in out, out
        out = cli("hoso", "list")
        assert "Tạm dừng — chờ bổ sung" in out and "Trước hạn" in out, out
        out = cli("lanhdao", "--period", "month", "--format", "xlsx,docx,pdf")
        assert "đúng hạn" in out, out
        rep = os.path.join(data, "reports")
        lx = latest(rep, ".xlsx")
        assert os.path.basename(lx).startswith("BaoCaoLanhDao_"), lx
        import openpyxl
        wb = openpyxl.load_workbook(lx)
        for sh in ("Tổng hợp", "Theo lĩnh vực", "Theo cán bộ", "Cảnh báo", "GP sắp hết hạn", "Danh sách hồ sơ"):
            assert sh in wb.sheetnames, wb.sheetnames
        warn = [r[0].value for r in wb["Cảnh báo"].iter_rows(min_row=2)]
        assert "MC-002" in warn, warn
        check_pdf(latest(rep, ".pdf"), ["KẾT QUẢ GIẢI QUYẾT HỒ SƠ", "Tỷ lệ giải quyết đúng hạn", "MC-002"])
        check_docx(latest(rep, ".docx"), ["Kết quả theo lĩnh vực", "Trung tâm tài chính quốc tế"])
        for f in os.listdir(rep):
            if f.startswith("BaoCaoLanhDao_"):
                shutil.copy(os.path.join(rep, f), os.path.join(OUT, f))
        out = cli("hoso", "export", "--format", "xlsx,pdf")
        assert out.count("->") == 2, out
        out = cli("backup")
        assert "KiiScan_SaoLuu_" in out, out
        out = cli("ngay-nghi", "--tu", "12/02/2026", "--so-ngay", "15")
        assert "12 tháng 03 năm 2026" in out, out
    t_hoso()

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
    if BIN:
        @step("Giao diện bản Rust: mọi tab, tiếp nhận hồ sơ, quét, báo cáo, kế hoạch, báo cáo lãnh đạo, đổi màu")
        def t_gui_rust():
            out = os.path.join(OUT, "gui_rust")
            r = subprocess.run([BIN, "gui-selftest", out], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=300)
            print("    " + r.stdout.strip().replace("\n", "\n    "))
            assert r.returncode == 0 and "GUI SELFTEST OK" in r.stdout, r.stdout + r.stderr
            try:
                from PIL import Image
                for f in os.listdir(out):
                    if f.endswith(".bmp"):
                        Image.open(os.path.join(out, f)).save(os.path.join(out, f[:-4] + ".png"))
                        os.remove(os.path.join(out, f))
            except ImportError:
                pass
            assert len([f for f in os.listdir(out) if f.endswith((".png", ".bmp"))]) >= 10
        t_gui_rust()
        return
    @step("Giao diện: Tổng quan, Hồ sơ (tiếp nhận, lọc), báo cáo lãnh đạo, quét, báo cáo, chọn cột, đổi màu")
    def t_gui():
        from kiiscan.cli import setup_logging
        setup_logging()
        from kiiscan import gui as gui_mod
        from kiiscan.gui import App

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

        app.testing = True
        app.update()
        shot("0_tong_quan")
        app.nb.select(app.tab_hoso)
        shot("0_ho_so")
        app.hoso_tab.show_filter("qua_han")
        assert app.hoso_tab.tree.get_children(), "lọc quá hạn không có hồ sơ"
        app.hoso_tab.show_filter("all")
        from kiiscan.gui_hoso import HoSoForm
        form = HoSoForm(app.hoso_tab)
        form.v["doanh_nghiep"].set("Công ty Giao Diện")
        form.v["thu_tuc"].set("Đăng ký thành lập doanh nghiệp")
        app.update()
        assert form.v["so_ngay"].get() == "3" and form.v["han_xl"].get(), form.v["han_xl"].get()
        shot_win = form.win
        app.update()
        time.sleep(0.3)
        if ImageGrab:
            x, y = shot_win.winfo_rootx(), shot_win.winfo_rooty()
            ImageGrab.grab(bbox=(x - 8, y - 32, x + shot_win.winfo_width() + 8, y + shot_win.winfo_height() + 8)).save(
                os.path.join(OUT, "giao_dien_0_tiep_nhan_ho_so.png"))
        assert form.save(), "không lưu được hồ sơ từ giao diện"
        assert any(app.hoso_tab.tree.item(i)["values"][1] == "Công ty Giao Diện"
                   for i in app.hoso_tab.tree.get_children())
        hs = app.hoso_tab.open_settings()
        app.update()
        hs.destroy()
        app.nb.select(app.tab_dash)
        app.dash.do_report()
        wait_worker()
        assert "Đã lập báo cáo lãnh đạo" in app.status.get(), app.status.get()
        app.nb.select(app.tab_scan)
        shot("1_quet")
        app.do_scan()
        wait_worker()
        assert "Đã quét" in app.status.get(), app.status.get()
        app._refresh_scan_history(select_first=True)
        app.nb.select(app.tab_report)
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
        app.nb.select(app.tab_plan)
        app.do_repeat_plan()
        wait_worker()
        shot("4_ke_hoach")
        for i, theme in enumerate(("Tối", "Xanh lá", "Cam ấm", "Tương phản cao")):
            app.v_theme.set(theme)
            app._theme_changed()
            app.nb.select([app.tab_dash, app.tab_hoso, app.tab_theme, app.tab_report][i])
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
        p = os.path.join(os.environ["KIISCAN_DATA"], "config.json")
        with open(p, encoding="utf-8") as f:
            cfg = json.load(f)
        for j in cfg["schedule"]["jobs"]:
            j["enabled"] = j["name"] == "BaoCaoNgay"
        with open(p, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        # Task Scheduler không mang theo biến môi trường của tiến trình này -> dùng thư mục data mặc định
        default_data = os.path.join(os.path.dirname(BIN) if BIN else ROOT, "data")
        os.makedirs(default_data, exist_ok=True)
        shutil.copy(p, os.path.join(default_data, "config.json"))
        env = dict(os.environ)
        env.pop("KIISCAN_DATA")
        r = subprocess.run(base_cmd() + ["schedule", "install"],
                           capture_output=True, text=True, encoding="utf-8", env=env)
        print("    ", r.stdout.strip(), r.stderr.strip())
        assert "BaoCaoNgay: OK" in r.stdout, r.stdout + r.stderr
        q = subprocess.run(["schtasks", "/Query", "/TN", r"KiiScan\BaoCaoNgay", "/XML"],
                           capture_output=True, text=True, errors="replace")
        assert "run-job" in q.stdout and (os.path.basename(BIN) if BIN else "kiiscan_app.py") in q.stdout, q.stdout
        import re
        print("    lệnh trong lịch:", re.findall(r"<Command>(.*?)</Command>.*?<Arguments>(.*?)</Arguments>",
                                                    q.stdout, re.S))
        rep = os.path.join(default_data, "reports")
        before = set(os.listdir(rep)) if os.path.isdir(rep) else set()
        t0 = time.time()
        subprocess.run(["schtasks", "/Run", "/TN", r"KiiScan\BaoCaoNgay"], check=True, capture_output=True)
        new = set()
        while time.time() - t0 < 120:
            time.sleep(3)
            if os.path.isdir(rep):
                new = {f for f in os.listdir(rep) if os.path.getmtime(os.path.join(rep, f)) >= t0 - 1} - before
                if any(f.endswith(".xlsx") for f in new) and any(f.endswith(".pdf") for f in new):
                    break
        q2 = subprocess.run(["schtasks", "/Query", "/TN", r"KiiScan\BaoCaoNgay", "/V", "/FO", "LIST"],
                            capture_output=True, text=True, errors="replace")
        print("    ", "\n     ".join(l for l in q2.stdout.splitlines() if "Result" in l or "Status" in l))
        assert new, "Task Scheduler không tạo ra báo cáo trong 120 giây"
        print("    báo cáo do Task Scheduler tạo:", sorted(new))
        r = subprocess.run(base_cmd() + ["schedule", "uninstall"],
                           capture_output=True, text=True, encoding="utf-8", env=env)
        assert "BaoCaoNgay: đã xóa" in r.stdout, r.stdout
    t_tasks()


def exe_tests(exe, work):
    @step(f"Bản đóng gói .exe: quét + báo cáo Excel/Word/PDF ({os.path.basename(exe)})")
    def t_exe():
        data2 = os.path.join(work, "data_exe")
        os.environ["KIISCAN_DATA"] = data2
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
