# Công cụ soạn thảo và rà soát thể thức văn bản

Chương trình chạy trên máy tính (Windows, macOS, Linux), **không cần Internet, không gửi tệp đi đâu**.
Nó làm ba việc:

1. **Soạn thảo** văn bản `.docx` đúng thể thức cho **29 loại văn bản hành chính** (Nghị định 30/2020/NĐ-CP)
   và **24 loại văn bản của Đảng** (Hướng dẫn 05-HD/VPTW năm 2026). Văn bản tạo xong được rà soát lại ngay.
2. **Rà soát** tệp Word (`.docx`) và Excel (`.xlsx`): báo từng lỗi, kèm vị trí và căn cứ quy định.
3. **Tự sửa** các lỗi kỹ thuật (khổ giấy, lề, phông, tiêu ngữ, số 0 trước ngày/tháng/số, canh lề,
   giãn dòng, số trang, nơi nhận…), rồi cho tải bản đã sửa và rà soát lại bản đó.

## Căn cứ áp dụng

| Hệ thống | Văn bản quy định | Ghi chú |
|---|---|---|
| Văn bản hành chính | **Nghị định số 30/2020/NĐ-CP** ngày 05/3/2020 của Chính phủ về công tác văn thư: Điều 7 (29 loại), Điều 8 (thành phần thể thức), Phụ lục I (kỹ thuật trình bày), Phụ lục II (viết hoa), Phụ lục III (viết tắt tên loại) | Đến 12/2026 vẫn đang có hiệu lực. Bộ Nội vụ đã thông báo sẽ nghiên cứu sửa đổi, nhưng chưa có văn bản thay thế. |
| Văn bản của Đảng | **Hướng dẫn số 05-HD/VPTW** ngày 27/5/2026 của Văn phòng Trung ương Đảng, thực hiện **Quy định số 399-QĐ/TW** ngày 09/01/2026 của Ban Bí thư | Có hiệu lực từ ngày ký, **thay thế Hướng dẫn 36-HD/VPTW (2018)**. Áp dụng cho cả văn bản giấy và văn bản điện tử. |
| Bảng tính Excel | Không có quy định riêng | Rà soát theo kỹ thuật trình bày chung cho phụ lục, bảng biểu (A4, lề, Times New Roman, màu đen, thể thức Quốc hiệu, số ký hiệu, ngày tháng) và các lỗi dữ liệu khi in, nộp báo cáo. |

> **Mức độ tin cậy.** Mỗi thông số trong `vanban/quy_dinh.py` ghi rõ nguồn. Những thông số **chưa đối chiếu
> được với bản gốc** được đánh dấu `doi_chieu=True` và hiện nhãn *"cần đối chiếu"* trong giao diện; với các
> thông số này chương trình chỉ báo **Cảnh báo**, không báo **Lỗi**. Hiện gồm:
> - Văn bản của Đảng: cỡ chữ của tên cơ quan, số ký hiệu, ngày tháng, tên loại, trích yếu, nội dung, chữ ký,
>   nơi nhận (lấy theo Hướng dẫn 36-HD/VPTW; các bài phân tích cho biết Hướng dẫn 05 giữ nguyên kỹ thuật
>   trình bày cơ bản) và chữ viết tắt của Thông tri, Quy hoạch, Thông cáo, Dự án, các loại giấy, phiếu.
> - Văn bản hành chính: chữ viết tắt của Bản ghi nhớ, Bản thỏa thuận, Giấy nghỉ phép và bản trích sao.
>
> Đã đối chiếu được: tiêu đề "ĐẢNG CỘNG SẢN VIỆT NAM" in hoa cỡ 15 đứng đậm; phông Times New Roman, Unicode
> TCVN 6909:2001, màu đen; khổ A4; số dưới 10 có số 0 phía trước; số trang giữa đầu trang, ẩn ở trang đầu
> (Hướng dẫn 05). Khi có thay đổi, chỉ cần sửa `vanban/quy_dinh.py`.
>
> Chương trình là công cụ hỗ trợ. Văn bản vẫn cần cán bộ văn thư, pháp chế kiểm tra trước khi ban hành.

## Cài đặt và chạy

Cần **Python 3.9 trở lên** (Windows: tải ở python.org, khi cài nhớ tích *Add Python to PATH*).

- **Windows:** bấm đúp `chay_chuong_trinh.bat`. Lần đầu chương trình tự cài thư viện, sau đó mở trình duyệt.
- **macOS / Linux:** `./chay_chuong_trinh.sh`
- Hoặc tự cài và chạy:

```bash
pip install -r requirements.txt
python -m vanban          # mở giao diện tại http://127.0.0.1:8765
```

### Dòng lệnh

```bash
python -m vanban ra-soat cong_van.docx bao_cao.xlsx        # rà soát (tự nhận diện hành chính / Đảng)
python -m vanban ra-soat nghi_quyet.docx --he dang --sua   # rà soát theo HD 05 và lưu nghi_quyet_da_sua.docx
python -m vanban ra-soat *.docx --json                     # xuất kết quả dạng JSON
python -m vanban soan du_lieu.json -o quyet_dinh.docx      # soạn văn bản từ tệp JSON (các trường như bên dưới)
python -m vanban mau thu_muc_mau                           # tạo văn bản mẫu cho cả 53 loại
```

Mã thoát của `ra-soat` là `1` nếu còn lỗi, nên dùng được trong quy trình tự động.

Ví dụ `du_lieu.json`:

```json
{
  "he_thong": "hanh_chinh", "loai": "quyet_dinh",
  "co_quan_chu_quan": "ỦY BAN NHÂN DÂN TỈNH NINH BÌNH", "co_quan_ban_hanh": "SỞ NỘI VỤ",
  "viet_tat_co_quan": "SNV", "so": 5, "dia_danh": "Ninh Bình", "ngay": "2026-01-05",
  "trich_yeu": "Về việc ban hành Quy chế công tác văn thư",
  "tham_quyen_ban_hanh": "GIÁM ĐỐC SỞ NỘI VỤ",
  "can_cu": ["Căn cứ Nghị định số 30/2020/NĐ-CP ngày 05 tháng 3 năm 2020 của Chính phủ về công tác văn thư"],
  "noi_dung": "Điều 1. Ban hành kèm theo Quyết định này Quy chế công tác văn thư.\nĐiều 2. Quyết định này có hiệu lực kể từ ngày ký.",
  "dong_ky": ["KT. GIÁM ĐỐC", "PHÓ GIÁM ĐỐC"], "ho_ten": "Nguyễn Văn A",
  "noi_nhan": ["Như Điều 3", "Lãnh đạo Sở"], "luu": "VT, VP"
}
```

## Chương trình kiểm tra những gì

**Trang:** khổ A4 (hướng ngang chỉ cho phụ lục, bảng biểu), lề trên/dưới 20–25 mm, trái 30–35 mm, phải 15–20 mm,
số trang ở giữa đầu trang và ẩn ở trang thứ nhất.

**Chữ:** Times New Roman ở mọi đoạn (kể cả đầu/chân trang, định dạng kế thừa từ style, phông theo theme), phát
hiện phông TCVN3/VNI cũ, Unicode tổ hợp, chữ màu, tô nền, khoảng trắng thừa, khoảng trắng trước dấu câu.

**Thành phần thể thức:** Quốc hiệu, Tiêu ngữ (dấu gạch nối, khoảng cách, viết hoa, đường kẻ dưới), tiêu đề Đảng,
tên cơ quan (đường kẻ hoặc dấu sao), số ký hiệu (dấu hai chấm, số 0, gạch chéo, gạch nối, chữ viết tắt **khớp
với tên loại**), địa danh và ngày tháng (dấu phẩy, số 0 của ngày < 10 và tháng 1, 2, ngày có thật), tên loại,
trích yếu, "V/v" của công văn, "Kính gửi", căn cứ ban hành (nghiêng, dấu ";" và "."), Chương/Mục/Điều, độ khẩn,
phạm vi lưu hành, quyền hạn ký (TM./KT./TL./TUQ./Q. cho văn bản hành chính; T/M, K/T, T/L, T/U cho văn bản của
Đảng), chỗ ký, họ tên người ký (không ghi học hàm, học vị), nơi nhận ("Nơi nhận:", gạch đầu dòng, ";" và ".",
dòng "- Lưu: VT, ...").

Mỗi thành phần được kiểm tra **cỡ chữ, in hoa/in thường, đậm, nghiêng, gạch chân, canh lề** theo bảng quy định.

**Nội dung:** cỡ chữ 13–14 (Đảng: 14–15) và thống nhất một cỡ, canh đều hai lề, lùi đầu dòng 1–1,27 cm,
khoảng cách đoạn tối thiểu 6 pt, khoảng cách dòng từ dòng đơn đến 1,5 dòng; viết hoa khi viện dẫn
("Quyết định số…", "Điều 5", "khoản 1", "Ủy ban nhân dân") theo Phụ lục II.

**Excel:** khổ A4, hướng giấy, lề, vừa chiều ngang trang, dòng tiêu đề lặp lại, phông, màu chữ, công thức lỗi
(`#REF!`, `#DIV/0!`…), công thức chưa tính, số lưu dạng chữ, định dạng hàng nghìn, và các thành phần thể thức
(Quốc hiệu, Tiêu ngữ, số ký hiệu, ngày tháng) nếu có trong bảng.

## Bộ não AI (thẻ “Bộ não AI”)

Bộ não dùng mô hình Claude của Anthropic để suy nghĩ như một chuyên viên văn thư, pháp chế. Mọi văn bản bộ não
soạn đều được bộ máy thể thức của chương trình dựng thành tệp Word và rà soát lại. Nếu còn lỗi, bộ não tự sửa
(tối đa 2 vòng) rồi mới đưa cho bạn.

| Việc | Bộ não làm gì |
|---|---|
| **Trò chuyện** | Hỏi đáp về quy định và cách viết. Có thể nhờ soạn văn bản ngay trong cuộc trò chuyện (có tệp tải về). Điều bạn dạy (“từ nay…”, “nhớ là…”) được tự ghi nhớ; bảo “quên điều…” thì bộ não xóa. |
| **Soạn bằng lời** | Bạn mô tả việc cần làm. Bộ não chọn loại văn bản, viết đủ thành phần và nội dung, rồi chương trình tạo .docx và tự rà soát. Bộ não liệt kê thông tin **cần bổ sung** (số, người ký…) và căn cứ **cần xác minh**. |
| **Rà soát nội dung** | Bổ sung cho rà soát thể thức: văn phong, chính tả, dùng từ, viết hoa, logic và nhất quán, căn cứ pháp lý, thẩm quyền, nội dung còn thiếu. Bạn chọn các đề xuất sửa rồi áp dụng thẳng vào tệp Word; định dạng chữ được giữ nguyên. |
| **Xử lý văn bản đến** | Đọc được .pdf, ảnh chụp/quét, .docx, .xlsx. Kết quả: trích thể thức, tóm tắt, việc cần làm kèm thời hạn, đề xuất đơn vị chủ trì, ý bút phê, ý trả lời. Có nút chuyển sang soạn văn bản trả lời. |
| **Dạy & ghi nhớ** | Xem, thêm, xóa những điều đã học. Có thể xuất ra tệp hoặc nhập từ tệp, để chép sang máy khác hay dùng chung trong cơ quan. Mục “Học từ bản đã sửa” so bản chương trình soạn với bản bạn sửa, rút ra quy tắc để bạn chọn ghi nhớ. |

**Ghi nhớ.** Những điều đã học được lưu tại `~/.vanban/tri_nho.json`; có thể đổi thư mục bằng biến môi trường
`VANBAN_THU_MUC`. Mọi lần gọi đều đưa các điều này vào lời nhắc của mô hình. Khi kho quá lớn, bộ não ưu tiên các
mục liên quan đến yêu cầu đang làm. Nếu một điều đã dạy trái quy định bắt buộc, bộ não vẫn làm theo nhưng nói rõ
chỗ vênh.

**Đăng nhập** (một trong các cách):

```bash
ant auth login            # cách nên dùng: đăng nhập tài khoản Claude Console qua trình duyệt, không cần tạo khóa
# hoặc đặt biến môi trường ANTHROPIC_API_KEY, hoặc nhập khóa API ở thẻ Bộ não AI → Cài đặt
```

Khóa nhập trong giao diện được lưu ở `~/.vanban/cau_hinh.json`, quyền đọc chỉ dành cho người dùng máy. Mô hình
mặc định là `claude-opus-5-5`, đổi được trong Cài đặt. Nếu mô hình từ chối một yêu cầu, chương trình tự chuyển
sang mô hình dự phòng (tham số `fallbacks="default"`).

**Dòng lệnh:**

```bash
python -m vanban ai soan "Soạn công văn của Sở Nội vụ đề nghị các phòng báo cáo ..." -o cong_van.docx
python -m vanban ai ra-soat du_thao.docx --ap-dung
python -m vanban ai van-ban-den cong_van_den.pdf --don-vi "Sở Nội vụ tỉnh Ninh Bình"
python -m vanban ai hoi "Khi nào dùng KT. và khi nào dùng TL.?"
python -m vanban ai day "Công văn của Sở luôn lưu: VT, VP" --pham-vi hanh_chinh
python -m vanban ai tri-nho            # liệt kê; --xoa MA để quên một mục
```

**Lưu ý bảo mật.** Ở thẻ Bộ não AI, nội dung văn bản được gửi tới máy chủ Anthropic để xử lý. Các thẻ khác chỉ
xử lý trên máy. Không dùng bộ não cho văn bản mật. Căn cứ pháp lý do bộ não viện dẫn phải được kiểm tra lại
trước khi ban hành.

## Cấu trúc mã

```
vanban/
  quy_dinh.py       cơ sở tri thức: thông số, loại văn bản, chữ viết tắt, quy tắc viết hoa (kèm nguồn)
  soan_thao.py      tạo .docx đúng thể thức; dữ liệu mẫu cho từng loại
  dinh_dang.py      đọc định dạng thực tế của đoạn/chữ (kế thừa style, docDefaults, theme)
  kiem_tra_chu.py   kiểm tra chữ: Quốc hiệu, Tiêu ngữ, số ký hiệu, ngày tháng, nơi nhận, viết hoa
  ra_soat_word.py   rà soát .docx
  sua_word.py       tự sửa .docx
  ra_soat_excel.py  rà soát và tự sửa .xlsx
  bo_nao.py         bộ não AI: soạn, rà soát nội dung, xử lý văn bản đến, trò chuyện, rút kinh nghiệm
  tri_nho.py        kho ghi nhớ những điều người dùng dạy (JSON trên máy)
  web.py            máy chủ giao diện (chỉ nghe 127.0.0.1)
  giao_dien.html    giao diện
tests/              kiểm thử: python -m unittest discover tests
```

## Giới hạn

- Tệp `.doc`, `.xls` (định dạng cũ) cần mở bằng Word/Excel và *Lưu thành* `.docx`/`.xlsx` trước.
- Không kiểm tra con dấu, chữ ký số, nội dung chuyên môn và thẩm quyền ban hành.
- Văn bản quy phạm pháp luật có thể thức riêng (Luật Ban hành văn bản quy phạm pháp luật và nghị định hướng
  dẫn), chưa thuộc phạm vi chương trình.
- Đường kẻ dưới Tiêu ngữ/tên cơ quan được nhận biết khi là viền đoạn, gạch chân hoặc hình vẽ; độ dài đường kẻ
  không đo được nên không báo lỗi về độ dài.
