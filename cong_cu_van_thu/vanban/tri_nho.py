"""Bộ nhớ của "bộ não": những điều người dùng dạy cho chương trình.

Lưu thành một tệp JSON trên máy người dùng (mặc định ~/.vanban/tri_nho.json,
đổi bằng biến môi trường VANBAN_THU_MUC). Mỗi mục là một điều đã học:
quy ước riêng của cơ quan, cách hành văn ưa dùng, thông tin cơ quan, người ký,
mẫu câu, hoặc một lỗi đã được người dùng sửa.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import unicodedata
import uuid
from datetime import datetime

LOAI_TRI_NHO = {
    "quy_uoc": "Quy ước của cơ quan",
    "van_phong": "Cách hành văn, dùng từ",
    "thong_tin": "Thông tin cơ quan, người ký, nơi nhận",
    "mau_cau": "Mẫu câu, đoạn văn mẫu",
    "sua_loi": "Lỗi đã được sửa (rút kinh nghiệm)",
    "khac": "Khác",
}
PHAM_VI = {"chung": "Mọi văn bản", "hanh_chinh": "Văn bản hành chính (NĐ 30)", "dang": "Văn bản của Đảng"}


def thu_muc_du_lieu() -> str:
    d = os.environ.get("VANBAN_THU_MUC") or os.path.join(os.path.expanduser("~"), ".vanban")
    os.makedirs(d, exist_ok=True)
    return d


def _ghi_an_toan(duong_dan: str, noi_dung: str, rieng_tu: bool = False):
    """Ghi qua tệp tạm rồi thay thế, để không hỏng tệp khi mất điện giữa chừng."""
    thu_muc = os.path.dirname(duong_dan)
    fd, tam = tempfile.mkstemp(dir=thu_muc, prefix=".tam_", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(noi_dung)
        if rieng_tu:
            try:
                os.chmod(tam, 0o600)
            except OSError:
                pass
        os.replace(tam, duong_dan)
    except Exception:
        if os.path.exists(tam):
            os.remove(tam)
        raise


def _bo_dau(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower()).replace("đ", "d")
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _tu_khoa(s: str) -> set:
    return {t for t in re.findall(r"\w+", _bo_dau(s)) if len(t) > 1}


class TriNho:
    """Kho tri thức người dùng dạy, an toàn khi nhiều luồng cùng dùng."""

    def __init__(self, duong_dan: str | None = None):
        self.duong_dan = duong_dan or os.path.join(thu_muc_du_lieu(), "tri_nho.json")
        self._khoa = threading.RLock()
        self._ds: list[dict] = []
        self._doc()

    # -- lưu trữ ---------------------------------------------------------
    def _doc(self):
        with self._khoa:
            if not os.path.exists(self.duong_dan):
                self._ds = []
                return
            with open(self.duong_dan, encoding="utf-8") as f:
                du_lieu = json.load(f)
            self._ds = [m for m in du_lieu.get("tri_nho", []) if isinstance(m, dict) and m.get("noi_dung")]

    def _luu(self):
        os.makedirs(os.path.dirname(self.duong_dan) or ".", exist_ok=True)
        _ghi_an_toan(self.duong_dan, json.dumps({"phien_ban": 1, "tri_nho": self._ds}, ensure_ascii=False, indent=2))

    # -- thao tác --------------------------------------------------------
    def them(self, noi_dung: str, loai: str = "quy_uoc", pham_vi: str = "chung", nguon: str = "người dùng dạy") -> dict:
        noi_dung = unicodedata.normalize("NFC", (noi_dung or "").strip())
        if not noi_dung:
            raise ValueError("Nội dung cần ghi nhớ đang trống.")
        if loai not in LOAI_TRI_NHO:
            loai = "khac"
        if pham_vi not in PHAM_VI:
            pham_vi = "chung"
        with self._khoa:
            for m in self._ds:  # không ghi trùng
                if _bo_dau(m["noi_dung"]) == _bo_dau(noi_dung) and m["pham_vi"] == pham_vi:
                    return m
            muc = {"id": uuid.uuid4().hex[:8], "noi_dung": noi_dung, "loai": loai, "pham_vi": pham_vi,
                   "nguon": nguon, "tao_luc": datetime.now().isoformat(timespec="seconds")}
            self._ds.append(muc)
            self._luu()
            return muc

    def sua(self, ma: str, **thay_doi) -> dict:
        with self._khoa:
            for m in self._ds:
                if m["id"] == ma:
                    if "noi_dung" in thay_doi and thay_doi["noi_dung"]:
                        m["noi_dung"] = unicodedata.normalize("NFC", thay_doi["noi_dung"].strip())
                    if thay_doi.get("loai") in LOAI_TRI_NHO:
                        m["loai"] = thay_doi["loai"]
                    if thay_doi.get("pham_vi") in PHAM_VI:
                        m["pham_vi"] = thay_doi["pham_vi"]
                    m["sua_luc"] = datetime.now().isoformat(timespec="seconds")
                    self._luu()
                    return m
        raise KeyError(f"Không có mục ghi nhớ mã {ma}")

    def xoa(self, ma: str) -> bool:
        with self._khoa:
            n = len(self._ds)
            self._ds = [m for m in self._ds if m["id"] != ma]
            if len(self._ds) != n:
                self._luu()
                return True
            return False

    def danh_sach(self, pham_vi: str | None = None) -> list[dict]:
        with self._khoa:
            return [dict(m) for m in self._ds
                    if pham_vi is None or m["pham_vi"] in ("chung", pham_vi)]

    def nhap(self, du_lieu: dict | list) -> int:
        """Nhập từ tệp đã xuất (bỏ qua mục trùng). Trả về số mục thêm mới."""
        ds = du_lieu.get("tri_nho", []) if isinstance(du_lieu, dict) else du_lieu
        truoc = len(self._ds)
        for m in ds:
            if isinstance(m, dict) and m.get("noi_dung"):
                self.them(m["noi_dung"], m.get("loai", "khac"), m.get("pham_vi", "chung"), m.get("nguon", "nhập từ tệp"))
        return len(self._ds) - truoc

    def xuat(self) -> dict:
        with self._khoa:
            return {"phien_ban": 1, "tri_nho": [dict(m) for m in self._ds]}

    def __len__(self):
        return len(self._ds)

    # -- dùng trong lời nhắc cho mô hình ---------------------------------
    def van_ban_cho_mo_hinh(self, pham_vi: str | None = None, lien_quan_den: str = "",
                            gioi_han_ky_tu: int = 40000) -> str:
        """Danh sách điều đã học, kèm mã để mô hình có thể xóa/sửa khi được yêu cầu.

        Khi quá dài, ưu tiên các mục liên quan đến yêu cầu hiện tại (trùng từ khóa)
        và các mục mới nhất.
        """
        ds = self.danh_sach(pham_vi)
        if not ds:
            return ""
        dong = [f"[{m['id']}] ({LOAI_TRI_NHO.get(m['loai'], m['loai'])}; áp dụng: {PHAM_VI.get(m['pham_vi'], m['pham_vi'])}) "
                f"{m['noi_dung']}" for m in ds]
        if sum(len(x) + 1 for x in dong) <= gioi_han_ky_tu:
            return "\n".join(dong)
        tk = _tu_khoa(lien_quan_den)
        diem = [(len(tk & _tu_khoa(m["noi_dung"])), i) for i, m in enumerate(ds)]
        diem.sort(key=lambda x: (-x[0], -x[1]))
        chon, tong = set(), 0
        for _, i in diem:
            if tong + len(dong[i]) + 1 > gioi_han_ky_tu:
                continue
            chon.add(i)
            tong += len(dong[i]) + 1
        bo = len(ds) - len(chon)
        return "\n".join(dong[i] for i in sorted(chon)) + (
            f"\n(Còn {bo} mục ít liên quan hơn không đưa vào lần này.)" if bo else "")
