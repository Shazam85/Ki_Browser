# KiiScan 4 — bản Rust (gọn nhẹ, ổn định, chạy OFFLINE trên Windows)

KiiScan 4 viết lại toàn bộ bằng **Rust** — ngôn ngữ biên dịch ra mã máy, an toàn bộ nhớ (không có lỗi con trỏ treo,
tràn bộ đệm, tranh chấp dữ liệu giữa các luồng), không cần bộ thông dịch Python.

**Tải về:** <https://github.com/shazam85/ki_browser/releases/tag/kiiscan-v4.0.0> → `KiiScan-Rust-Windows-x64.zip`,
giải nén, chạy `KiiScan\KiiScan.exe`. Không cần cài đặt, không cần Internet.

## Vì sao nhẹ & ổn định hơn

| | Bản Python 3.x | Bản Rust 4.x |
|---|---|---|
| Chương trình | thư mục ~58 MB (Python + thư viện) | **1 file KiiScan.exe** vài MB |
| RAM khi mở giao diện | vài chục MB | thấp hơn nhiều (xem số đo thực tế trong trang phát hành) |
| Khởi động | 1–3 giây | gần như tức thì |
| Giao diện | Tkinter | FLTK: vẽ bằng GDI, **không cần card đồ họa**, chạy tốt qua Remote Desktop / máy ảo / máy cũ |
| Lỗi bất ngờ | có thể làm dừng tác vụ | mỗi tác vụ được cô lập: lỗi chỉ báo trên màn hình + ghi nhật ký, chương trình không tắt |
| Việc lâu (quét ổ đĩa, lập báo cáo) | chạy luồng nền | luồng nền với **kết nối CSDL riêng**; giao diện không bao giờ bị treo, bấm **Dừng** bất cứ lúc nào |

Thiết kế an toàn: mọi nút bấm gửi một thông điệp vào **một vòng xử lý duy nhất**, nên không có hai thao tác cùng sửa
dữ liệu một lúc. File được ghi qua file tạm rồi đổi tên (không bao giờ để lại file hỏng khi mất điện), CSDL SQLite
chế độ WAL.

## Dùng chung dữ liệu với bản 3.x

Bản Rust đọc / ghi **đúng định dạng** của bản Python: `data\config.json`, `data\kiiscan.db` (hồ sơ, nhật ký hồ sơ,
lịch sử quét), `data\templates\`, `data\plans\json\*.json`. Chép `KiiScan.exe` vào thư mục KiiScan cũ là dùng tiếp
ngay, hoặc chép thư mục `data` sang cạnh `KiiScan.exe`.

## Đầy đủ chức năng

- **Tổng quan điều hành** cho lãnh đạo: hồ sơ đang giải quyết, quá hạn, đến hạn / sắp đến hạn, chờ bổ sung, đã giải
  quyết, tỷ lệ đúng hạn, giấy phép sắp hết hiệu lực, file mới hôm nay; việc cần chỉ đạo; kết quả theo lĩnh vực;
  **Lập báo cáo lãnh đạo** Excel / Word / PDF.
- **Hồ sơ cấp phép** đa lĩnh vực và Trung tâm tài chính quốc tế: tiếp nhận → thẩm định → chờ bổ sung → trình ký →
  cấp phép / từ chối; hạn tính theo **ngày làm việc** (trừ T7, CN, lễ, **Tết âm lịch tự tính**, nghỉ bù; thời gian chờ
  bổ sung không tính); lọc, tìm; **nhập Excel/CSV** sẵn có; xuất danh sách; **nhật ký thay đổi** từng hồ sơ.
- **Văn bản hành chính**: tự nhận số/ký hiệu, loại, ngày ban hành, cơ quan, trích yếu, độ mật, độ khẩn, mã số DN,
  số tiền, lĩnh vực → **Sổ văn bản**, danh sách **MẬT / KHẨN**.
- **Quét** thư mục / ổ đĩa (Word, Excel, PDF, ảnh): file mới / sửa / xóa; đọc & **tóm tắt** nội dung theo mẫu.
- **Báo cáo công việc** theo ngày / tuần / tháng / giai đoạn, **tự chọn cột**, đổi tên cột, bật/tắt mục,
  xuất **Excel, Word, PDF** (PDF tự nhúng phông chữ tiếng Việt), HTML, Markdown, CSV, TXT.
- **Kế hoạch tuần**: lặp sang tuần sau, số tuần ISO, việc định kỳ, chuyển tiếp việc chưa xong.
- **Lịch tự động** trong ứng dụng hoặc **Windows Task Scheduler** (chạy cả khi chưa mở KiiScan), **sao lưu / khôi
  phục** dữ liệu, 8 **bảng màu** + tự chọn từng màu + cỡ chữ.

## Dòng lệnh

Cùng lệnh với bản Python (lịch Task Scheduler cũ vẫn chạy):

```bat
KiiScan.exe                                  :: mở giao diện
KiiScan.exe add-folder "D:\TaiLieu"
KiiScan.exe scan --list
KiiScan.exe report --period week --format xlsx,docx,pdf
KiiScan.exe plan --show
KiiScan.exe hoso import "D:\So theo doi.xlsx"
KiiScan.exe hoso canh-bao                    :: mã thoát 2 nếu có hồ sơ quá hạn
KiiScan.exe lanhdao --period month
KiiScan.exe ngay-nghi --nam 2027
KiiScan.exe backup        |  KiiScan.exe backup --restore file.zip
KiiScan.exe schedule install | uninstall | list
KiiScan.exe run-job BaoCaoNgay
KiiScan.exe gui-selftest thu_muc_anh         :: tự kiểm tra giao diện, chụp ảnh từng tab
```

## Tự build

```bat
cd KiiScan\rust
cargo build --release          :: -> target\release\KiiScan.exe
cargo test --release
python ..\tests\windows_e2e.py --bin target\release\KiiScan.exe --gui --tasks
```

Tóm tắt bằng AI Claude hiện chỉ có ở bản Python 3.x (cần Internet); bản Rust dùng bộ tóm tắt offline.
Thời hạn thủ tục mẫu là gợi ý — hãy đối chiếu quy định hiện hành (nhất là các thủ tục của Trung tâm tài chính quốc tế).
