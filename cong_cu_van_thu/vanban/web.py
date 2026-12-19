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


_BO_NAO = None
_KHOA_BO_NAO = threading.Lock()


def bo_nao():
    global _BO_NAO
    with _KHOA_BO_NAO:
        if _BO_NAO is None:
            from .bo_nao import BoNao

            _BO_NAO = BoNao()
        return _BO_NAO


def _tep(du_lieu: dict):
    if not du_lieu.get("tep_b64"):
        return None
    return base64.b64decode(du_lieu["tep_b64"]), du_lieu.get("ten_tep") or "tep"


def xu_ly_bo_nao(duong_dan: str, du_lieu: dict) -> dict:
    from . import bo_nao as bn

    global _BO_NAO
    viec = duong_dan[len("/api/bo-nao/"):]
    if viec == "trang-thai":
        tt = bn.trang_thai_dang_nhap()
        tt["so_tri_nho"] = len(bo_nao().tri_nho)
        tt["tep_tri_nho"] = bo_nao().tri_nho.duong_dan
        return tt
    if viec == "cau-hinh":
        ch = bn.luu_cau_hinh(api_key=(du_lieu.get("api_key") or "").strip() or None,
                             mo_hinh=(du_lieu.get("mo_hinh") or "").strip() or None)
        with _KHOA_BO_NAO:
            _BO_NAO = None  # tạo lại kết nối với khóa mới
        return {"da_luu": True, "co_khoa": bool(ch.get("api_key"))}
    if viec == "tri-nho":
        tn = bo_nao().tri_nho
        hanh_dong = du_lieu.get("hanh_dong", "danh_sach")
        if hanh_dong == "them":
            tn.them(du_lieu.get("noi_dung", ""), du_lieu.get("loai", "quy_uoc"), du_lieu.get("pham_vi", "chung"))
        elif hanh_dong == "sua":
            tn.sua(du_lieu["id"], noi_dung=du_lieu.get("noi_dung"), loai=du_lieu.get("loai"),
                   pham_vi=du_lieu.get("pham_vi"))
        elif hanh_dong == "xoa":
            tn.xoa(du_lieu["id"])
        elif hanh_dong == "nhap":
            tn.nhap(du_lieu.get("du_lieu") or {})
        elif hanh_dong == "xuat":
            return tn.xuat()
        from .tri_nho import LOAI_TRI_NHO, PHAM_VI

        return {"tri_nho": tn.danh_sach(), "loai": LOAI_TRI_NHO, "pham_vi": PHAM_VI}
    if viec == "soan":
        kq = bo_nao().soan_thao(du_lieu.get("yeu_cau", ""), du_lieu.get("he_thong") or None, du_lieu.get("loai") or None)
        return {"tep_b64": base64.b64encode(kq.tep).decode(), "ten_tep": kq.ten_tep(), "ra_soat": kq.ra_soat.to_dict(),
                "thong_tin": _tt_dict(kq.thong_tin), "giai_thich": kq.giai_thich, "can_bo_sung": kq.can_bo_sung,
                "can_xac_minh": kq.can_xac_minh, "so_vong_tu_sua": kq.so_vong_tu_sua}
    if viec == "ra-soat":
        t = _tep(du_lieu)
        if not t:
            raise bn.LoiBoNao("Chưa chọn tệp.")
        return bo_nao().ra_soat(t[0], t[1], du_lieu.get("he_thong") or None, du_lieu.get("yeu_cau_them", ""))
    if viec == "ap-dung-sua":
        t = _tep(du_lieu)
        b2, da_sua, khong_thay = bn.ap_dung_sua_docx(t[0], du_lieu.get("cac_sua") or [])
        kq = ra_soat_docx(b2, ten_tep=t[1], he_thong=du_lieu.get("he_thong") or None)
        return {"tep_b64": base64.b64encode(b2).decode(), "ten_tep": t[1].rsplit(".", 1)[0] + "_da_sua_noi_dung.docx",
                "da_sua": da_sua, "khong_thay": khong_thay, "ra_soat_sau": kq.to_dict()}
    if viec == "van-ban-den":
        t = _tep(du_lieu)
        return bo_nao().xu_ly_van_ban_den(t[0] if t else None, t[1] if t else "", du_lieu.get("van_ban", ""),
                                          du_lieu.get("don_vi", ""))
    if viec == "hoi":
        return bo_nao().hoi(du_lieu.get("cau_hoi", ""), du_lieu.get("lich_su") or [], _tep(du_lieu))
    if viec == "rut-kinh-nghiem":
        ban_goc = du_lieu.get("ban_goc", "")
        ban_sua = du_lieu.get("ban_sua", "")
        if du_lieu.get("tep_goc_b64"):
            ban_goc = bn.doc_chu_docx(base64.b64decode(du_lieu["tep_goc_b64"]))
        if du_lieu.get("tep_sua_b64"):
            ban_sua = bn.doc_chu_docx(base64.b64decode(du_lieu["tep_sua_b64"]))
        if not ban_goc.strip() or not ban_sua.strip():
            raise bn.LoiBoNao("Cần cả bản gốc và bản đã sửa.")
        return {"bai_hoc": bo_nao().rut_kinh_nghiem(ban_goc, ban_sua, du_lieu.get("ghi_chu", ""))}
    raise KeyError(duong_dan)


def xu_ly(duong_dan: str, du_lieu: dict) -> dict:
    if duong_dan.startswith("/api/bo-nao/"):
        from .bo_nao import LoiBoNao

        try:
            return xu_ly_bo_nao(duong_dan, du_lieu)
        except LoiBoNao as e:
            return {"loi": str(e)}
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
