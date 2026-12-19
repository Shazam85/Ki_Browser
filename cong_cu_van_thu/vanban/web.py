"""Giao diện web chạy trên máy của người dùng (http://127.0.0.1:8765).

Chỉ dùng thư viện chuẩn của Python; tệp tải lên được xử lý trong bộ nhớ,
không gửi đi đâu và không lưu lại trên máy.
"""

from __future__ import annotations

import base64
import dataclasses
import json
import os
import threading
import traceback
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import quy_dinh as qd
from .ra_soat_excel import ra_soat_xlsx, sua_xlsx
from .ra_soat_word import ra_soat_docx
from .soan_thao import ThongTinVanBan, chuoi_so_ky_hieu, luu_bytes, mau, tao_van_ban
from .sua_word import sua_docx

GIOI_HAN = 40 * 1024 * 1024
THU_MUC = os.path.dirname(os.path.abspath(__file__))


def _tt_dict(tt: ThongTinVanBan) -> dict:
    d = dataclasses.asdict(tt)
    for k, v in d.items():
        if isinstance(v, date):
            d[k] = v.isoformat()
    return d


def du_lieu_quy_dinh() -> dict:
    out = {}
    for ma, bo in qd.BO_QUY_TAC.items():
        out[ma] = {
            "ten": bo.ten, "can_cu": bo.can_cu, "ghi_chu": bo.ghi_chu,
            "le_mm": bo.le_mm, "tham_quyen_ky": bo.tham_quyen_ky,
            "loai": [{"ma": l.ma, "ten": l.ten, "viet_tat": l.viet_tat, "doi_chieu": l.doi_chieu,
                      "co_ten_loai": l.co_ten_loai} for l in bo.loai],
            "thanh_phan": [{"ten": s.ten, "mo_ta": s.mo_ta(), "nguon": s.nguon, "doi_chieu": s.doi_chieu}
                           for s in bo.thanh_phan.values()],
        }
    out["viet_hoa"] = qd.QUY_TAC_VIET_HOA
    out["ban_sao"] = {k: list(v) for k, v in qd.HANH_CHINH_BAN_SAO.items()}
    return out


def xu_ly(duong_dan: str, du_lieu: dict) -> dict:
    if duong_dan == "/api/mau":
        tt = mau(du_lieu.get("he_thong", "hanh_chinh"), du_lieu.get("loai", "quyet_dinh"))
        return {"thong_tin": _tt_dict(tt), "so_ky_hieu": chuoi_so_ky_hieu(tt)}
    if duong_dan == "/api/soan":
        tt = ThongTinVanBan.tu_dict(du_lieu)
        b = luu_bytes(tao_van_ban(tt))
        kq = ra_soat_docx(b, ten_tep="(văn bản vừa soạn)", he_thong=tt.he_thong)
        ten = f"{tt.loai_vb.ten.replace(' ', '_')}_{chuoi_so_ky_hieu(tt).replace('Số', '').replace(':', '').replace('/', '-').strip(' -')}.docx"
        return {"tep_b64": base64.b64encode(b).decode(), "ten_tep": ten, "ra_soat": kq.to_dict()}
    if duong_dan == "/api/ra-soat":
        ten = du_lieu.get("ten_tep") or "tep"
        b = base64.b64decode(du_lieu["tep_b64"])
        he = du_lieu.get("he_thong") or None
        duoi = ten.lower().rsplit(".", 1)[-1]
        if duoi in ("docx", "docm", "dotx"):
            kq = ra_soat_docx(b, ten_tep=ten, he_thong=he)
            out = {"ra_soat": kq.to_dict()}
            if du_lieu.get("sua"):
                b2, nk, kq2 = sua_docx(b, he_thong=he)
                out.update({"nhat_ky": nk, "tep_b64": base64.b64encode(b2).decode(),
                            "ten_tep": ten.rsplit(".", 1)[0] + "_da_sua.docx", "ra_soat_sau": kq2.to_dict()})
            return out
        if duoi in ("xlsx", "xlsm"):
            kq = ra_soat_xlsx(b, ten_tep=ten, he_thong=he)
            out = {"ra_soat": kq.to_dict()}
            if du_lieu.get("sua"):
                b2, nk, kq2 = sua_xlsx(b, he_thong=he)
                out.update({"nhat_ky": nk, "tep_b64": base64.b64encode(b2).decode(),
                            "ten_tep": ten.rsplit(".", 1)[0] + "_da_sua.xlsx", "ra_soat_sau": kq2.to_dict()})
            return out
        if duoi in ("doc", "xls"):
            return {"loi": "Tệp .doc/.xls (định dạng cũ): hãy mở bằng Word/Excel và chọn Lưu thành (Save As) .docx/.xlsx rồi rà soát lại."}
        return {"loi": "Chỉ hỗ trợ tệp .docx và .xlsx."}
    raise KeyError(duong_dan)


class _XuLy(BaseHTTPRequestHandler):
    server_version = "VanThu/1.0"

    def log_message(self, fmt, *args):  # yên lặng
        pass

    def _gui(self, ma: int, noi_dung: bytes, kieu: str):
        self.send_response(ma)
        self.send_header("Content-Type", kieu)
        self.send_header("Content-Length", str(len(noi_dung)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(noi_dung)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(os.path.join(THU_MUC, "giao_dien.html"), "rb") as f:
                self._gui(200, f.read(), "text/html; charset=utf-8")
        elif self.path == "/api/quy-dinh":
            self._gui(200, json.dumps(du_lieu_quy_dinh(), ensure_ascii=False).encode(), "application/json; charset=utf-8")
        else:
            self._gui(404, b"Khong tim thay", "text/plain")

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > GIOI_HAN:
            self._gui(413, json.dumps({"loi": "Tệp quá lớn (tối đa 40 MB)."}, ensure_ascii=False).encode(),
                      "application/json; charset=utf-8")
            return
        try:
            du_lieu = json.loads(self.rfile.read(n) or b"{}")
            kq = xu_ly(self.path, du_lieu)
            self._gui(200, json.dumps(kq, ensure_ascii=False).encode(), "application/json; charset=utf-8")
        except KeyError:
            self._gui(404, b"{}", "application/json")
        except Exception as e:  # trả lỗi dễ hiểu cho người dùng
            traceback.print_exc()
            self._gui(200, json.dumps({"loi": f"Không xử lý được: {e}"}, ensure_ascii=False).encode(),
                      "application/json; charset=utf-8")


def chay(cong: int = 8765, mo_trinh_duyet: bool = True):
    may_chu = ThreadingHTTPServer(("127.0.0.1", cong), _XuLy)
    url = f"http://127.0.0.1:{cong}/"
    print(f"Chương trình soạn thảo & rà soát văn bản đang chạy tại {url}")
    print("Đóng cửa sổ này (hoặc bấm Ctrl+C) để thoát.")
    if mo_trinh_duyet:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        may_chu.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        may_chu.server_close()
