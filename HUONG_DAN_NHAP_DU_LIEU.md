# Chuyển dữ liệu từ Chrome, Edge, Cốc Cốc, Firefox… sang Kii

Mở: **Cài đặt → Nhập dữ liệu từ trình duyệt khác** (hoặc Menu → *Nhập dữ liệu từ Chrome/Edge*).
## 0. Lần đầu mở Kii: Kii tự hỏi (Windows)

Ngay lần đầu mở Kii sau khi cài, Kii **quét máy (offline)** xem đã cài trình duyệt nào (Chrome, Edge,
Cốc Cốc, Firefox, Brave, Opera, Vivaldi) và hiện hộp **"Mang dữ liệu sang Kii?"** với 3 lựa chọn:
- **Mang tất cả sang** – nhập Yêu thích + lịch sử của mọi trình duyệt tìm thấy ngay (một chạm).
- **Chọn trình duyệt…** – mở màn hình Nhập dữ liệu để chọn từng cái.
- **Để sau** – không nhập; lúc nào cần vào **Cài đặt → Nhập dữ liệu từ trình duyệt khác**.

Hộp này chỉ hiện **một lần**. Máy chưa cài trình duyệt nào khác thì Kii không hỏi. Mọi thao tác đọc
dữ liệu đều **offline** (chép file ngay trên máy), Kii không gửi gì lên mạng.

## 1b. Nhập tất cả bằng một chạm bất cứ lúc nào (Windows)

- Bấm **Nhập tất cả** ở thẻ trên trang thẻ mới, hoặc ở đầu màn hình **Nhập dữ liệu**.
- Kii tự tìm mọi trình duyệt trên máy (Chrome, Edge, Cốc Cốc, Firefox, Brave, Opera, Vivaldi) và nhập
  **Yêu thích + lịch sử** của tất cả hồ sơ, rồi hiện bảng tóm tắt.
- **Mật khẩu** không nằm trong bước một chạm: Chrome, Edge, Cốc Cốc mã hóa mật khẩu bằng *App-Bound
  Encryption* của Windows nên không trình duyệt nào khác đọc thẳng được (đây cũng là lý do bạn phải nhập
  mã PIN khi tự xuất). Sau khi nhập xong, Kii mở sẵn bước **Nhập mật khẩu** (xuất CSV rồi chọn file) ở mục 3.

| Dữ liệu | Chrome / Edge / Cốc Cốc / Brave / Opera / Vivaldi | Firefox | Safari |
|---|---|---|---|
| Yêu thích (dấu trang) | **Tự động** trên Windows | **Tự động** trên Windows | File HTML |
| Lịch sử duyệt web | **Tự động** trên Windows (3000 trang gần nhất) | **Tự động** trên Windows | – |
| Mật khẩu | Xuất file CSV rồi nhập | Xuất file CSV rồi nhập | – |
| Cookie, phiên đăng nhập, tiện ích | Không chuyển (giống Chrome/Edge khi nhập từ trình duyệt khác) | | |

Kii sắp xếp như Edge: dấu trang ở **thanh dấu trang** và ngoài gốc vào **Yêu thích** (hiện trên thanh
Yêu thích). Mỗi **thư mục** trở thành một **Bộ sưu tập** cùng tên (thư mục con: `Công việc / Học`).
Trang đã có trong Kii được bỏ qua, nên nhập lại nhiều lần không bị trùng.

## 1. Yêu thích và lịch sử – tự động (Windows)

1. Mở **Nhập dữ liệu từ trình duyệt khác**. Kii liệt kê các trình duyệt (Chrome, Edge, Cốc Cốc,
   Firefox, Brave, Opera, Vivaldi) và từng hồ sơ người dùng, kèm số dấu trang.
2. Bấm **Nhập…** → chọn **Yêu thích** và/hoặc **Lịch sử duyệt web** → **Nhập**.
   Hoặc bấm **Nhập Yêu thích và lịch sử từ tất cả**.
3. Thường không cần đóng trình duyệt kia. Nếu Kii báo *"Trình duyệt đang khóa file dữ liệu"*, hãy đóng
   trình duyệt đó rồi bấm lại. Mới thêm dấu trang ở trình duyệt cũ thì bấm 🔄 để tìm lại.

Kii chỉ **đọc bản sao** của file dữ liệu (`Bookmarks`, `History`, `places.sqlite`), không sửa gì ở
trình duyệt cũ.

## 2. Yêu thích – từ file (mọi trình duyệt, cả điện thoại)

Xuất file HTML ở trình duyệt cũ:
- **Chrome, Cốc Cốc, Brave:** `Ctrl+Shift+O` → ⋮ (góc phải) → **Xuất dấu trang**
- **Edge:** `Ctrl+Shift+O` → ⋯ → **Xuất mục yêu thích**
- **Firefox:** `Ctrl+Shift+O` → **Nhập và sao lưu** → **Xuất dấu trang ra HTML**
- **Safari (Mac):** Tệp → Xuất → Dấu trang

Rồi trong Kii: **Chọn file dấu trang** → chọn file `.html` vừa lưu.
Có thể chọn cả file `Bookmarks` chép từ máy khác
(`%LOCALAPPDATA%\Google\Chrome\User Data\Default\Bookmarks`, Edge: `...\Microsoft\Edge\User Data\...`).

Trên **Android**, Kii không đọc được dữ liệu của app khác (Android không cho phép). Hãy xuất file HTML
từ máy tính, chép sang điện thoại rồi chọn file, hoặc đăng nhập **đồng bộ Kii** (xem
`HUONG_DAN_DANG_NHAP.md`) để Yêu thích nhập trên máy tính tự về điện thoại.

## 3. Mật khẩu

Chrome, Edge, Cốc Cốc khóa mật khẩu bằng khóa riêng gắn với chính trình duyệt đó (Chrome từ bản 127
còn dùng *App-Bound Encryption*). Vì vậy **không trình duyệt nào khác đọc thẳng được**, kể cả Kii.
Cách đúng và an toàn là xuất file CSV:

1. Trong Kii, ở mục *Nhập mật khẩu*, bấm 📋 cạnh tên trình duyệt để sao chép địa chỉ:
   - Chrome: `chrome://password-manager/settings` → **Xuất mật khẩu → Tải tệp xuống**
   - Edge: `edge://wallet/passwords` → ⚙ Cài đặt → **Xuất mật khẩu** (Edge cũ: `edge://settings/passwords` → ⋯)
   - Cốc Cốc: `coccoc://password-manager/settings` (hoặc ⋮ → Cài đặt → Tự động điền → Mật khẩu)
   - Brave: `brave://password-manager/settings` · Opera: `opera://settings/passwords`
   - Firefox: `about:logins` → ⋯ → **Xuất mật khẩu**
2. Dán địa chỉ vào ô địa chỉ của trình duyệt cũ → Enter → xuất (thường phải nhập mã PIN Windows).
3. Trong Kii bấm **Chọn file CSV mật khẩu** → chọn file vừa xuất.
4. **Xóa file CSV** (và dọn Thùng rác), vì file chứa mật khẩu ở dạng chữ thường.

Kii đọc được CSV của Chrome, Edge, Cốc Cốc, Brave, Opera, Firefox, Bitwarden, 1Password (cột `url`,
`username`, `password`). Mật khẩu đã có thì được cập nhật, không bị nhân đôi.

## 4. Chuyển ngược từ Kii sang trình duyệt khác

- **Xuất Yêu thích ra file HTML:** gồm Yêu thích (thành *Thanh dấu trang*) và mỗi Bộ sưu tập thành một thư mục.
  Mở trình duyệt kia → Nhập dấu trang → chọn file HTML.
- **Xuất mật khẩu ra CSV:** Trình quản lý mật khẩu → ⋮ → Xuất (cần Windows Hello / PIN).
