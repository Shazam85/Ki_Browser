"""Kiểm thử bộ não AI mà không gọi mạng.

Máy chủ Anthropic được giả lập bằng httpx.MockTransport trả về luồng SSE đúng định
dạng, nên thư viện anthropic thật vẫn dựng yêu cầu và đọc luồng như khi chạy thật.
"""

import base64
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import anthropic
    try:  # thư viện anthropic mới dùng httpx2, bản cũ dùng httpx
        import httpx2 as httpx
    except ImportError:
        import httpx
except ImportError:  # pragma: no cover
    anthropic = None

from vanban import bo_nao as bn
from vanban.soan_thao import luu_bytes, mau, tao_van_ban
from vanban.tri_nho import TriNho


def _sse(khoi: list, stop_reason="end_turn", model="claude-opus-5-5") -> bytes:
    """Dựng luồng SSE của Messages API từ danh sách khối ('text', chữ) hoặc ('tool_use', id, tên, dict)."""
    ev = []

    def e(loai, du_lieu):
        ev.append(f"event: {loai}\ndata: {json.dumps(du_lieu, ensure_ascii=False)}\n\n")

    e("message_start", {"type": "message_start", "message": {
        "id": "msg_1", "type": "message", "role": "assistant", "model": model, "content": [],
        "stop_reason": None, "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 1, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}}})
    for i, k in enumerate(khoi):
        if k[0] == "text":
            e("content_block_start", {"type": "content_block_start", "index": i, "content_block": {"type": "text", "text": ""}})
            e("content_block_delta", {"type": "content_block_delta", "index": i, "delta": {"type": "text_delta", "text": k[1]}})
        else:
            e("content_block_start", {"type": "content_block_start", "index": i, "content_block": {
                "type": "tool_use", "id": k[1], "name": k[2], "input": {}}})
            e("content_block_delta", {"type": "content_block_delta", "index": i, "delta": {
                "type": "input_json_delta", "partial_json": json.dumps(k[3], ensure_ascii=False)}})
        e("content_block_stop", {"type": "content_block_stop", "index": i})
    e("message_delta", {"type": "message_delta", "delta": {"stop_reason": stop_reason, "stop_sequence": None},
                        "usage": {"output_tokens": 50}})
    e("message_stop", {"type": "message_stop"})
    return "".join(ev).encode()


class MayChuGia:
    """Trả lần lượt các phản hồi đã chuẩn bị; ghi lại yêu cầu nhận được."""

    def __init__(self, cac_phan_hoi):
        self.cac_phan_hoi = list(cac_phan_hoi)
        self.yeu_cau = []

    def __call__(self, request):
        self.yeu_cau.append({"headers": dict(request.headers), "body": json.loads(request.content)})
        khoi, stop = self.cac_phan_hoi.pop(0)
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=_sse(khoi, stop))

    def client(self):
        return anthropic.Anthropic(api_key="khoa-gia", base_url="http://may-chu-gia", max_retries=0,
                                   http_client=httpx.Client(transport=httpx.MockTransport(self)))


def _van_ban_mau_json(**thay) -> dict:
    d = {k: "" for k in bn.LUOC_DO_VAN_BAN["properties"]}
    d.update({k: [] for k, v in bn.LUOC_DO_VAN_BAN["properties"].items() if v["type"] == "array"})
    d.update({
        "he_thong": "hanh_chinh", "loai": "cong_van", "co_quan_chu_quan": "ỦY BAN NHÂN DÂN TỈNH NINH BÌNH",
        "co_quan_ban_hanh": "SỞ NỘI VỤ", "viet_tat_co_quan": "SNV", "don_vi_soan_thao": "VP", "so": "15",
        "dia_danh": "Ninh Bình", "ngay": "2026-12-18", "trich_yeu": "báo cáo kết quả chuyển đổi số năm 2026",
        "kinh_gui": ["Các phòng, đơn vị thuộc Sở"],
        "noi_dung": "Để tổng hợp báo cáo Ủy ban nhân dân tỉnh, Sở Nội vụ đề nghị các phòng, đơn vị báo cáo kết quả "
                    "chuyển đổi số năm 2026, gửi về Văn phòng Sở trước ngày 25 tháng 12 năm 2026.",
        "dong_ky": ["GIÁM ĐỐC"], "ho_ten": "Nguyễn Văn A", "noi_nhan": ["Như trên", "Lãnh đạo Sở"], "luu": "VT, VP",
    })
    d.update(thay)
    return d


@unittest.skipIf(anthropic is None, "chưa cài anthropic")
class TestBoNao(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["VANBAN_THU_MUC"] = self.tmp.name
        self.tn = TriNho(os.path.join(self.tmp.name, "tri_nho.json"))

    def tearDown(self):
        os.environ.pop("VANBAN_THU_MUC", None)
        self.tmp.cleanup()

    def _nao(self, cac_phan_hoi):
        mc = MayChuGia(cac_phan_hoi)
        return bn.BoNao(tri_nho=self.tn, client=mc.client()), mc

    def test_hinh_dang_yeu_cau(self):
        self.tn.them("Công văn của Sở luôn lưu ở VT, VP.", "quy_uoc", "hanh_chinh")
        kq = {"van_ban": _van_ban_mau_json(), "giai_thich": "Công văn đề nghị báo cáo.", "can_bo_sung": [], "can_xac_minh": []}
        nao, mc = self._nao([([("text", json.dumps(kq, ensure_ascii=False))], "end_turn")])
        ks = nao.soan_thao("Soạn công văn đề nghị báo cáo chuyển đổi số", he_thong="hanh_chinh")
        yc = mc.yeu_cau[0]
        b = yc["body"]
        self.assertEqual(b["model"], "claude-opus-5-5")
        self.assertEqual(b["thinking"], {"type": "adaptive"})
        self.assertEqual(b["output_config"]["effort"], "high")
        self.assertEqual(b["output_config"]["format"]["type"], "json_schema")
        self.assertEqual(b["fallbacks"], "default")
        self.assertIn("server-side-fallback-2026-07-01", yc["headers"].get("anthropic-beta", ""))
        self.assertTrue(b["stream"])
        self.assertEqual(b["system"][0]["cache_control"], {"type": "ephemeral"})
        self.assertIn("Nghị định 30/2020", b["system"][0]["text"])
        self.assertIn("lưu ở VT, VP", b["system"][1]["text"])  # điều đã dạy được đưa vào
        self.assertNotIn("Hôm nay", b["system"][0]["text"])  # phần ổn định không chứa ngày (giữ bộ nhớ đệm)
        self.assertTrue(ks.ra_soat.dat, ks.ra_soat.van_ban())
        self.assertEqual(ks.so_vong_tu_sua, 0)
        self.assertTrue(ks.ten_tep().endswith(".docx"))

    def test_tu_sua_khi_bo_may_bao_loi(self):
        sai = {"van_ban": _van_ban_mau_json(he_thong="dang", loai="cong_dien"), "giai_thich": "", "can_bo_sung": [],
               "can_xac_minh": []}  # Đảng không có loại công điện
        dung = {"van_ban": _van_ban_mau_json(), "giai_thich": "", "can_bo_sung": ["Số văn bản"], "can_xac_minh": []}
        nao, mc = self._nao([([("text", json.dumps(sai, ensure_ascii=False))], "end_turn"),
                             ([("text", json.dumps(dung, ensure_ascii=False))], "end_turn")])
        ks = nao.soan_thao("Soạn công văn")
        self.assertEqual(ks.so_vong_tu_sua, 1)
        self.assertTrue(ks.ra_soat.dat)
        vong2 = mc.yeu_cau[1]["body"]["messages"]
        self.assertEqual([m["role"] for m in vong2], ["user", "assistant", "user"])
        self.assertIn("không có trong", vong2[2]["content"])

    def test_tu_choi(self):
        nao, _ = self._nao([([("text", "")], "refusal")])
        with self.assertRaises(bn.LoiBoNao):
            nao.soan_thao("abc")

    def test_tro_chuyen_ghi_nho_va_soan(self):
        nao, mc = self._nao([
            ([("text", "Tôi sẽ ghi nhớ và soạn luôn."),
              ("tool_use", "toolu_1", "ghi_nho", {"noi_dung": "Giám đốc Sở Nội vụ là ông Nguyễn Văn A.",
                                                  "loai": "thong_tin", "pham_vi": "chung"}),
              ("tool_use", "toolu_2", "soan_van_ban", _van_ban_mau_json())], "tool_use"),
            ([("text", "Đã ghi nhớ và đã soạn công văn, mời anh tải về.")], "end_turn"),
        ])
        kq = nao.hoi("Giám đốc là ông Nguyễn Văn A, nhớ nhé. Soạn công văn đề nghị báo cáo chuyển đổi số.",
                     lich_su=[{"vai": "nguoi_dung", "noi_dung": "Chào"}, {"vai": "tro_ly", "noi_dung": "Chào anh"}])
        self.assertEqual(len(self.tn), 1)
        self.assertEqual(kq["da_ghi_nho"][0]["loai"], "thong_tin")
        self.assertEqual(len(kq["van_ban"]), 1)
        self.assertTrue(kq["van_ban"][0]["ra_soat"]["dat"])
        self.assertIn("tải về", kq["tra_loi"])
        b0 = mc.yeu_cau[0]["body"]
        self.assertEqual({t["name"] for t in b0["tools"]}, {"ghi_nho", "xoa_ghi_nho", "soan_van_ban"})
        self.assertTrue(all(t["strict"] and t["eager_input_streaming"] for t in b0["tools"]))
        self.assertNotIn("tool_choice", b0)  # Opus 5.5 không cho ép công cụ
        self.assertEqual(b0["output_config"]["effort"], "medium")
        b1 = mc.yeu_cau[1]["body"]["messages"]
        self.assertEqual(b1[-2]["role"], "assistant")
        ket = b1[-1]["content"]
        self.assertEqual([k["tool_use_id"] for k in ket], ["toolu_1", "toolu_2"])
        self.assertIn("Đã lưu", ket[0]["content"])
        # lượt sau đã thấy điều vừa học trong lời nhắc hệ thống
        self.assertIn("Nguyễn Văn A", mc.yeu_cau[1]["body"]["system"][1]["text"])

    def test_xoa_ghi_nho_qua_tro_chuyen(self):
        m = self.tn.them("Điều cũ sai", "khac")
        nao, _ = self._nao([([("tool_use", "t1", "xoa_ghi_nho", {"ma": m["id"]})], "tool_use"),
                            ([("text", "Đã quên.")], "end_turn")])
        kq = nao.hoi("Quên điều cũ đi")
        self.assertEqual(kq["da_xoa"], [m["id"]])
        self.assertEqual(len(self.tn), 0)

    def test_ra_soat_noi_dung_va_ap_dung(self):
        b = luu_bytes(tao_van_ban(mau("hanh_chinh", "cong_van")))
        tra = {"danh_gia_chung": "Văn bản rõ ràng.", "ket_luan": "can_sua", "can_xac_minh": [],
               "van_de": [{"muc_do": "goi_y", "nhom": "van_phong", "vi_tri": "Đ10", "trich_doan": "thực hiện tốt",
                           "van_de": "Nên cụ thể hơn.", "de_xuat": "thực hiện nghiêm túc", "can_cu": ""}]}
        nao, mc = self._nao([([("text", json.dumps(tra, ensure_ascii=False))], "end_turn")])
        kq = nao.ra_soat(b, "cv.docx")
        self.assertEqual(kq["ra_soat_the_thuc"]["so_loi"], 0)
        self.assertTrue(kq["co_the_ap_dung"])
        noi = mc.yeu_cau[0]["body"]["messages"][0]["content"]
        self.assertIn("[Đ", noi[0]["text"])
        b2, da, khong = bn.ap_dung_sua_docx(b, [{"cu": v["trich_doan"], "moi": v["de_xuat"]} for v in kq["van_de"]])
        self.assertEqual((len(da), khong), (1, []))
        self.assertIn("thực hiện nghiêm túc", bn.doc_chu_docx(b2))

    def test_van_ban_den_pdf(self):
        tra = {k: "" for k in bn.LUOC_DO_VAN_BAN_DEN["properties"]}
        tra.update({"viec_can_lam": [], "can_tra_loi": False, "luu_y": []})
        nao, mc = self._nao([([("text", json.dumps(tra))], "end_turn")])
        nao.xu_ly_van_ban_den(b"%PDF-1.4 gia", "den.pdf")
        khoi = mc.yeu_cau[0]["body"]["messages"][0]["content"][0]
        self.assertEqual(khoi["type"], "document")
        self.assertEqual(khoi["source"]["media_type"], "application/pdf")


class TestTriNho(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = os.path.join(self.tmp.name, "tn.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_luu_doc_lai_trung_xoa(self):
        tn = TriNho(self.p)
        a = tn.them("Ký hiệu cơ quan là SNV", "quy_uoc", "hanh_chinh")
        tn.them("Ký hiệu cơ quan là SNV ", "quy_uoc", "hanh_chinh")  # trùng → bỏ qua
        tn.them("Chi bộ ký hiệu CB", "thong_tin", "dang")
        tn2 = TriNho(self.p)
        self.assertEqual(len(tn2), 2)
        self.assertEqual(len(tn2.danh_sach("hanh_chinh")), 1)
        tn2.sua(a["id"], noi_dung="Ký hiệu cơ quan là SNV (Sở Nội vụ)")
        self.assertIn("(Sở Nội vụ)", TriNho(self.p).danh_sach()[0]["noi_dung"])
        self.assertTrue(tn2.xoa(a["id"]))
        self.assertFalse(tn2.xoa("khongco"))
        xuat = tn2.xuat()
        tn3 = TriNho(os.path.join(self.tmp.name, "khac.json"))
        self.assertEqual(tn3.nhap(xuat), 1)

    def test_chon_muc_lien_quan_khi_qua_dai(self):
        tn = TriNho(self.p)
        for i in range(60):
            tn.them(f"Quy ước số {i} về nội dung không liên quan " + "x" * 80)
        tn.them("Kế hoạch luôn có mục Kinh phí thực hiện")
        vb = tn.van_ban_cho_mo_hinh(lien_quan_den="soạn kế hoạch kinh phí", gioi_han_ky_tu=1500)
        self.assertIn("Kinh phí thực hiện", vb)
        self.assertIn("không đưa vào", vb)

    def test_bo_qua_noi_dung_rong(self):
        with self.assertRaises(ValueError):
            TriNho(self.p).them("   ")


class TestTienIch(unittest.TestCase):
    def test_thay_chu_qua_nhieu_run(self):
        from docx import Document

        d = Document()
        p = d.add_paragraph()
        p.add_run("Căn cứ Luật ")
        r = p.add_run("Tổ chức")
        r.bold = True
        p.add_run(" chính quyền địa phương")
        o = io.BytesIO()
        d.save(o)
        b2, da, _ = bn.ap_dung_sua_docx(o.getvalue(), [{"cu": "Luật Tổ chức chính", "moi": "Luật Tổ chức Chính"}])
        self.assertEqual(len(da), 1)
        d2 = Document(io.BytesIO(b2))
        self.assertEqual(d2.paragraphs[0].text, "Căn cứ Luật Tổ chức Chính quyền địa phương")

    def test_luoc_do_nghiem_ngat(self):
        def kiem(s):
            if s.get("type") == "object":
                self.assertFalse(s["additionalProperties"])
                self.assertEqual(set(s["required"]), set(s["properties"]))
                for v in s["properties"].values():
                    kiem(v)
            if s.get("type") == "array":
                kiem(s["items"])
        for s in (bn.LUOC_DO_SOAN, bn.LUOC_DO_RA_SOAT, bn.LUOC_DO_VAN_BAN_DEN, bn.LUOC_DO_KINH_NGHIEM):
            kiem(s)
        for t in bn.CONG_CU_TRO_CHUYEN:
            kiem(t["input_schema"])

    def test_web_tri_nho(self):
        from vanban import web

        with tempfile.TemporaryDirectory() as d:
            os.environ["VANBAN_THU_MUC"] = d
            web._BO_NAO = None
            try:
                r = web.xu_ly("/api/bo-nao/tri-nho", {"hanh_dong": "them", "noi_dung": "Lưu: VT, VP", "loai": "quy_uoc"})
                self.assertEqual(len(r["tri_nho"]), 1)
                r = web.xu_ly("/api/bo-nao/tri-nho", {"hanh_dong": "xoa", "id": r["tri_nho"][0]["id"]})
                self.assertEqual(r["tri_nho"], [])
                r = web.xu_ly("/api/bo-nao/ra-soat", {})
                self.assertIn("loi", r)
                tt = web.xu_ly("/api/bo-nao/trang-thai", {})
                self.assertIn("mo_hinh", tt)
                r = web.xu_ly("/api/bo-nao/cau-hinh", {"api_key": "sk-ant-thu"})
                self.assertTrue(r["co_khoa"])
                self.assertEqual(oct(os.stat(os.path.join(d, "cau_hinh.json")).st_mode & 0o777), "0o600")
                web.xu_ly("/api/bo-nao/cau-hinh", {"api_key": ""})
                self.assertNotIn("api_key", bn.doc_cau_hinh())
            finally:
                os.environ.pop("VANBAN_THU_MUC", None)
                web._BO_NAO = None


if __name__ == "__main__":
    unittest.main()
