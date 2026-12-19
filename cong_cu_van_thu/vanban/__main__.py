"""Dòng lệnh.

    python -m vanban                         # mở giao diện web trên máy
    python -m vanban ra-soat tep.docx [tep2.xlsx ...] [--he dang|hanh_chinh] [--sua] [--json]
    python -m vanban soan dulieu.json -o van_ban.docx
    python -m vanban mau thu_muc_ra          # tạo văn bản mẫu cho mọi loại, kèm tự rà soát

Bộ não AI (cần đăng nhập: `ant auth login`, hoặc đặt ANTHROPIC_API_KEY):
    python -m vanban ai soan "Soạn công văn ..." [-o tep.docx] [--he ...] [--loai cong_van]
    python -m vanban ai ra-soat tep.docx [--ap-dung]
    python -m vanban ai van-ban-den tep.pdf [--don-vi "Sở Nội vụ"]
    python -m vanban ai hoi "câu hỏi"
    python -m vanban ai day "điều cần nhớ" [--loai quy_uoc] [--pham-vi chung]
    python -m vanban ai tri-nho [--xoa MA]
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


def _ai(args) -> int:
    from .bo_nao import BoNao, LoiBoNao, ap_dung_sua_docx
    from .tri_nho import TriNho

    if args.viec in ("day", "tri-nho"):
        tn = TriNho()
        if args.viec == "day":
            m = tn.them(" ".join(args.noi_dung), args.loai, args.pham_vi)
            print(f"Đã ghi nhớ [{m['id']}]: {m['noi_dung']}")
            return 0
        if args.xoa:
            print("Đã quên." if tn.xoa(args.xoa) else "Không có mục mã này.")
            return 0
        for m in tn.danh_sach():
            print(f"[{m['id']}] ({m['loai']}, {m['pham_vi']}) {m['noi_dung']}")
        print(f"Tổng: {len(tn)} điều — tệp {tn.duong_dan}")
        return 0
    nao = BoNao()
    try:
        if args.viec == "soan":
            kq = nao.soan_thao(" ".join(args.noi_dung), args.he, args.loai)
            ra = args.o or kq.ten_tep()
            with open(ra, "wb") as f:
                f.write(kq.tep)
            print(f"Đã tạo {ra}")
            if kq.giai_thich:
                print(kq.giai_thich)
            for tieu_de, ds in (("Cần bổ sung", kq.can_bo_sung), ("Cần xác minh", kq.can_xac_minh)):
                if ds:
                    print(f"{tieu_de}:")
                    for x in ds:
                        print("  -", x)
            print(kq.ra_soat.van_ban())
            return 0 if kq.ra_soat.dat else 1
        if args.viec == "ra-soat":
            with open(args.noi_dung[0], "rb") as f:
                b = f.read()
            kq = nao.ra_soat(b, args.noi_dung[0], args.he)
            print(f"Kết luận: {kq['ket_luan']} — {kq['danh_gia_chung']}")
            for v in kq["van_de"]:
                print(f"[{v['muc_do']}] {v['nhom']} {v['vi_tri']}: {v['van_de']}")
                if v["trich_doan"]:
                    print(f"    “{v['trich_doan']}” → “{v['de_xuat']}”")
            for x in kq["can_xac_minh"]:
                print("  Cần xác minh:", x)
            if args.ap_dung and kq["co_the_ap_dung"]:
                sua = [{"cu": v["trich_doan"], "moi": v["de_xuat"]} for v in kq["van_de"] if v["trich_doan"] and v["de_xuat"]]
                b2, da, khong = ap_dung_sua_docx(b, sua)
                ra = os.path.splitext(args.noi_dung[0])[0] + "_da_sua_noi_dung.docx"
                with open(ra, "wb") as f:
                    f.write(b2)
                print(f"Đã áp dụng {len(da)} sửa → {ra}" + (f"; không tìm thấy {len(khong)} đoạn" if khong else ""))
            return 0
        if args.viec == "van-ban-den":
            with open(args.noi_dung[0], "rb") as f:
                b = f.read()
            print(json.dumps(nao.xu_ly_van_ban_den(b, os.path.basename(args.noi_dung[0]), don_vi=args.don_vi or ""),
                             ensure_ascii=False, indent=2))
            return 0
        if args.viec == "hoi":
            kq = nao.hoi(" ".join(args.noi_dung))
            print(kq["tra_loi"])
            for m in kq["da_ghi_nho"]:
                print(f"(Đã ghi nhớ [{m['id']}]: {m['noi_dung']})")
            for v in kq["van_ban"]:
                import base64

                with open(v["ten_tep"], "wb") as f:
                    f.write(base64.b64decode(v["tep_b64"]))
                print(f"(Đã lưu văn bản {v['ten_tep']})")
            return 0
    except LoiBoNao as e:
        print("LỖI:", e)
        return 2
    return 0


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
    a = sub.add_parser("ai", help="bộ não AI: soạn, rà soát nội dung, xử lý văn bản đến, hỏi đáp, ghi nhớ")
    a.add_argument("viec", choices=["soan", "ra-soat", "van-ban-den", "hoi", "day", "tri-nho"])
    a.add_argument("noi_dung", nargs="*")
    a.add_argument("-o", default=None)
    a.add_argument("--he", choices=["hanh_chinh", "dang"], default=None)
    a.add_argument("--loai", default=None)
    a.add_argument("--pham-vi", default="chung", choices=["chung", "hanh_chinh", "dang"])
    a.add_argument("--ap-dung", action="store_true", help="ra-soat: áp dụng các sửa vào bản *_da_sua_noi_dung.docx")
    a.add_argument("--don-vi", default=None)
    a.add_argument("--xoa", default=None, help="tri-nho: xóa mục theo mã")
    args = ap.parse_args(argv)
    if args.lenh == "ai":
        if args.viec == "day" and not args.loai:
            args.loai = "quy_uoc"
        if args.viec in ("soan", "ra-soat", "van-ban-den", "hoi", "day") and not args.noi_dung:
            ap.error("thiếu nội dung/tệp cho lệnh ai " + args.viec)
        return _ai(args)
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
