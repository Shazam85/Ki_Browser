"""Dòng lệnh.

    python -m vanban                         # mở giao diện web trên máy
    python -m vanban ra-soat tep.docx [tep2.xlsx ...] [--he dang|hanh_chinh] [--sua] [--json]
    python -m vanban soan dulieu.json -o van_ban.docx
    python -m vanban mau thu_muc_ra          # tạo văn bản mẫu cho mọi loại, kèm tự rà soát
"""

from __future__ import annotations

import argparse
import json
import os
import sys


def _ra_soat(args) -> int:
    from .ra_soat_excel import ra_soat_xlsx, sua_xlsx
    from .ra_soat_word import ra_soat_docx
    from .sua_word import sua_docx

    con_loi = 0
    for duong_dan in args.tep:
        duoi = duong_dan.lower().rsplit(".", 1)[-1]
        with open(duong_dan, "rb") as f:
            b = f.read()
        if duoi in ("docx", "docm", "dotx"):
            kq = ra_soat_docx(b, ten_tep=duong_dan, he_thong=args.he)
            sua = sua_docx if args.sua else None
            duoi_ra = ".docx"
        elif duoi in ("xlsx", "xlsm"):
            kq = ra_soat_xlsx(b, ten_tep=duong_dan, he_thong=args.he)
            sua = sua_xlsx if args.sua else None
            duoi_ra = ".xlsx"
        else:
            print(f"Bỏ qua {duong_dan}: chỉ hỗ trợ .docx, .xlsx (tệp .doc/.xls hãy lưu lại dạng mới).")
            continue
        if args.json:
            print(json.dumps(kq.to_dict(), ensure_ascii=False, indent=2))
        else:
            print(kq.van_ban())
            print()
        if sua:
            b2, nhat_ky, kq2 = sua(b, he_thong=args.he)
            ra = os.path.splitext(duong_dan)[0] + "_da_sua" + duoi_ra
            with open(ra, "wb") as f:
                f.write(b2)
            print(f"ĐÃ TỰ SỬA → {ra}")
            for x in nhat_ky:
                print("  +", x)
            print(f"Sau khi sửa: {kq2.so_loi} lỗi, {kq2.so_canh_bao} cảnh báo, {kq2.so_goi_y} gợi ý.")
            print()
            kq = kq2
        con_loi += kq.so_loi
    return 1 if con_loi else 0


def _soan(args) -> int:
    from .ra_soat_word import ra_soat_docx
    from .soan_thao import ThongTinVanBan, luu_bytes, tao_van_ban

    with open(args.du_lieu, encoding="utf-8") as f:
        tt = ThongTinVanBan.tu_dict(json.load(f))
    b = luu_bytes(tao_van_ban(tt))
    with open(args.o, "wb") as f:
        f.write(b)
    kq = ra_soat_docx(b, ten_tep=args.o, he_thong=tt.he_thong)
    print(f"Đã tạo {args.o}")
    print(kq.van_ban())
    return 0 if kq.dat else 1


def _mau(args) -> int:
    from . import quy_dinh as qd
    from .ra_soat_word import ra_soat_docx
    from .soan_thao import luu_bytes, mau, tao_van_ban

    os.makedirs(args.thu_muc, exist_ok=True)
    loi = 0
    for he, bo in qd.BO_QUY_TAC.items():
        for l in bo.loai:
            b = luu_bytes(tao_van_ban(mau(he, l.ma)))
            ten = os.path.join(args.thu_muc, f"{he}_{l.ma}.docx")
            with open(ten, "wb") as f:
                f.write(b)
            kq = ra_soat_docx(b, he_thong=he)
            loi += kq.so_loi
            print(f"{'ĐẠT ' if kq.dat else 'LỖI '} {ten}  ({kq.so_loi} lỗi, {kq.so_canh_bao} cảnh báo)")
    return 1 if loi else 0


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(prog="vanban", description="Soạn thảo và rà soát thể thức văn bản (NĐ 30/2020, HD 05-HD/VPTW)")
    sub = ap.add_subparsers(dest="lenh")
    w = sub.add_parser("web", help="mở giao diện web trên máy (mặc định)")
    w.add_argument("--cong", type=int, default=8765)
    w.add_argument("--khong-mo", action="store_true", help="không tự mở trình duyệt")
    r = sub.add_parser("ra-soat", help="rà soát tệp .docx/.xlsx")
    r.add_argument("tep", nargs="+")
    r.add_argument("--he", choices=["hanh_chinh", "dang"], default=None, help="bỏ trống để tự nhận diện")
    r.add_argument("--sua", action="store_true", help="tự sửa và lưu tệp *_da_sua")
    r.add_argument("--json", action="store_true")
    s = sub.add_parser("soan", help="tạo văn bản từ tệp JSON")
    s.add_argument("du_lieu")
    s.add_argument("-o", default="van_ban.docx")
    m = sub.add_parser("mau", help="tạo văn bản mẫu cho tất cả các loại")
    m.add_argument("thu_muc", nargs="?", default="van_ban_mau")
    args = ap.parse_args(argv)
    if args.lenh == "ra-soat":
        return _ra_soat(args)
    if args.lenh == "soan":
        return _soan(args)
    if args.lenh == "mau":
        return _mau(args)
    from .web import chay

    chay(cong=getattr(args, "cong", 8765), mo_trinh_duyet=not getattr(args, "khong_mo", False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
