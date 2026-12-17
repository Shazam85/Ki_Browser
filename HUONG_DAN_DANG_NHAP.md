# Bật đăng nhập Google / Microsoft cho Ki (đồng bộ Yêu thích & cài đặt)

Ki đăng nhập giống Chrome/Edge trên máy tính: bấm **Đăng nhập** → trình duyệt mặc định mở
trang đăng nhập **thật** của Google/Microsoft → bạn đăng nhập → Ki nhận mã qua
`http://127.0.0.1` / `http://localhost`. Ki **không bao giờ thấy mật khẩu** của bạn.

**Được đồng bộ:** Yêu thích, thanh Yêu thích, liên kết nhanh trang thẻ mới, Bộ sưu tập,
ứng dụng thanh bên, ảnh nền, công cụ tìm kiếm, giao diện sáng/tối, ngăn chặn theo dõi,
và (nếu bật) 500 trang lịch sử gần nhất.

**Lưu ở đâu:** một file `ki_sync.json` trong thư mục riêng của Ki:
- Google Drive: thư mục ẩn "dữ liệu ứng dụng" (quyền `drive.appdata`, Ki **không** xem được file khác của bạn).
- OneDrive: thư mục `Ứng dụng/Ki` (quyền `Files.ReadWrite.AppFolder`).

**Mật khẩu:** đồng bộ được, mã hóa đầu-cuối bằng "mật khẩu đồng bộ" riêng (xem Phần E).

**Chưa đồng bộ:** cookie/phiên đăng nhập các trang web, tab đang mở.
Đăng nhập chạy trên Windows, Android và iPhone/iPad (iPhone cần thêm mã riêng, xem Phần F).

Để nút đăng nhập hoạt động, bạn cần tạo **mã ứng dụng (Client ID)**, miễn phí, chỉ làm
một lần, rồi dán vào **GitHub Secrets**. Không có mã thì Ki vẫn chạy bình thường, nút đăng
nhập chỉ ghi "chưa cấu hình".

---

## Phần A – Google (khoảng 10 phút)

1. Vào <https://console.cloud.google.com> và đăng nhập Gmail của bạn.
2. Ở thanh trên cùng, bấm chọn dự án → **New Project** → đặt tên `Ki Browser` → **Create**.
3. Menu ☰ → **APIs & Services → Library** → tìm **Google Drive API** → **Enable**.
4. Menu ☰ → **APIs & Services → OAuth consent screen** (bản mới gọi là **Google Auth Platform**):
   - **Get started**. App name: `Ki`, User support email: email của bạn.
   - Audience: **External**. Contact email: email của bạn → **Create**.
   - Mục **Data Access → Add or remove scopes**: thêm `.../auth/drive.appdata`, `openid`,
     `.../auth/userinfo.email`, `.../auth/userinfo.profile` → **Update → Save**.
   - Mục **Audience → Test users → Add users**: thêm email Gmail của bạn (và người khác muốn dùng thử).
5. Menu **Clients** (hoặc **Credentials → Create credentials → OAuth client ID**):
   - Application type: **Desktop app**, Name: `Ki Desktop` → **Create**.
   - Ghi lại **Client ID** (dạng `123…apps.googleusercontent.com`) và **Client secret**.

> Lưu ý: khi ứng dụng ở chế độ **Testing**, Google chỉ cho tối đa 100 người dùng thử, và
> buộc đăng nhập lại sau khoảng 7 ngày. Muốn dùng lâu dài/bán cho nhiều người thì bấm
> **Publish app**; Google có thể yêu cầu xác minh (cần trang chủ và chính sách quyền riêng tư,
> bạn đã có `PRIVACY_POLICY.md`).

## Phần B – Microsoft (khoảng 10 phút)

1. Vào <https://entra.microsoft.com> (hoặc <https://portal.azure.com>) và đăng nhập tài khoản Microsoft.
   Nếu báo tài khoản không có "directory", hãy tạo tài khoản Azure miễn phí trước
   (<https://azure.microsoft.com/free>), không mất phí cho việc đăng ký ứng dụng.
2. **Identity → Applications → App registrations → New registration**:
   - Name: `Ki`.
   - Supported account types: **Accounts in any organizational directory and personal
     Microsoft accounts** (để dùng được cả Outlook/Hotmail cá nhân).
   - Redirect URI: chọn **Public client/native (mobile & desktop)**, nhập `http://localhost`.
   - **Register**.
3. Ở trang tổng quan, ghi lại **Application (client) ID** (dạng `xxxxxxxx-xxxx-…`).
4. **API permissions → Add a permission → Microsoft Graph → Delegated permissions**, tích:
   `User.Read`, `Files.ReadWrite.AppFolder`, `offline_access` → **Add permissions**.
5. **Authentication** → mục *Advanced settings*: **Allow public client flows = Yes** → **Save**.

Microsoft **không** cần client secret cho Ki.

## Phần C – Đưa mã vào GitHub

1. Mở repo `ki_browser` trên GitHub → **Settings → Secrets and variables → Actions**.
2. Bấm **New repository secret** và tạo lần lượt:

   | Name | Value |
   |---|---|
   | `KI_GOOGLE_CLIENT_ID` | Client ID Google (bước A5) |
   | `KI_GOOGLE_CLIENT_SECRET` | Client secret Google (bước A5) |
   | `KI_MS_CLIENT_ID` | Application (client) ID Microsoft (bước B3) |

3. Vào **Actions → Build Ki → Run workflow** (hoặc đẩy bất kỳ thay đổi nào lên `main`).
   Trong log bước "Build ứng dụng Windows" sẽ thấy `Google: True  Microsoft: True`.
4. Tải **Ki-Windows** mới trong mục Artifacts và cài lại.

## Phần D – Dùng thử

1. Mở Ki → bấm hình người tròn ở góc phải thanh công cụ (điện thoại: Menu → **Tài khoản & đồng bộ**).
2. Chọn **Đăng nhập bằng Google** hoặc **Microsoft** → trình duyệt mở ra → đăng nhập → bấm **Cho phép**.
   - Google ở chế độ Testing sẽ báo "Google hasn't verified this app": bấm **Continue** (vì đó là ứng dụng của chính bạn).
3. Thấy trang "Đăng nhập Ki thành công" thì quay lại Ki. Biểu tượng tài khoản hiện ảnh/chữ cái của bạn.
4. Trên máy thứ hai, cài Ki và đăng nhập **cùng tài khoản**: Yêu thích, liên kết nhanh và cài đặt sẽ tự về.

**Cách đồng bộ hoạt động:** mọi thay đổi được đẩy lên sau khoảng 4 giây. Ki tải bản mới
khi mở app và mỗi 10 phút, hoặc khi bạn bấm **Đồng bộ ngay**. Nếu hai máy cùng sửa trước khi
kịp đồng bộ, Ki **gộp** danh sách lại (không mất mục nào; mục vừa xóa ở máy kia có thể quay lại).

**Đăng xuất:** Cài đặt → Tài khoản & đồng bộ → **Đăng xuất**. Muốn xóa hẳn bản lưu trên mây:
Google: <https://myaccount.google.com/permissions> → Ki → xóa quyền truy cập (Drive → Cài đặt →
Quản lý ứng dụng → Ki → Xóa dữ liệu ứng dụng ẩn). OneDrive: xóa thư mục `Ứng dụng/Ki`.

## Phần E – Trình quản lý mật khẩu (giống Chrome / Cốc Cốc)

**Lưu mật khẩu:** khi bạn đăng nhập một trang, Ki hiện thanh *"Lưu mật khẩu cho …?"* với các nút
**Lưu**, **Để sau**, **Không bao giờ**. Đổi mật khẩu trên trang thì Ki hỏi **Cập nhật**. Các trang đăng
nhập 2 bước (Google, Microsoft: tên ở trang trước, mật khẩu ở trang sau) vẫn nhận đúng tên.

**Tự điền:** mở lại trang đăng nhập là Ki điền sẵn tài khoản dùng gần nhất. Có nhiều tài khoản thì bấm
biểu tượng 🔑 trong ô địa chỉ để chọn. Trang đăng ký: Menu → **Đề xuất mật khẩu mạnh**.

**Quản lý:** Cài đặt → **Trình quản lý mật khẩu** (hoặc Menu → Mật khẩu):
- Tìm kiếm, thêm, sửa, xóa. Muốn **xem / sao chép / xuất** mật khẩu thì Ki hỏi Windows Hello (PIN, vân
  tay, khuôn mặt) hoặc khóa màn hình điện thoại, giống Chrome.
- ⋮ → **Nhập mật khẩu từ file CSV**: chuyển từ Chrome / Cốc Cốc / Edge. Trong trình duyệt cũ, vào
  `chrome://password-manager/settings` (Cốc Cốc: `coccoc://password-manager/settings`,
  Edge: `edge://wallet/passwords`) → **Xuất mật khẩu** → chọn file .csv đó trong Ki. Xong thì **xóa file CSV**.
- ⋮ → **Xuất mật khẩu ra file CSV** (định dạng của Chrome, nhập ngược lại được).
- **Kiểm tra mật khẩu** (🛡): mật khẩu bị lộ (Have I Been Pwned – chỉ gửi 5 ký tự đầu của mã băm),
  mật khẩu dùng lại ở nhiều trang, mật khẩu yếu.

**Đồng bộ mật khẩu:** đăng nhập Google/Microsoft (Phần D) → Cài đặt → Tài khoản & đồng bộ →
**Đồng bộ mật khẩu** → đặt **mật khẩu đồng bộ** (≥ 8 ký tự, không nên trùng mật khẩu Gmail).
- Máy thứ hai: đăng nhập cùng tài khoản → bấm **Đồng bộ mật khẩu** → nhập đúng mật khẩu đồng bộ đó.
- File `ki_passwords.json` trên Drive/OneDrive chỉ chứa dữ liệu đã mã hóa AES-256-GCM. Khóa sinh từ
  mật khẩu đồng bộ (PBKDF2-SHA256, 310.000 vòng) và **không bao giờ** được gửi đi, nên Google, Microsoft
  hay người lấy được file cũng không đọc được.
- **Quên mật khẩu đồng bộ** thì không mở được bản trên mây. Mật khẩu trên máy vẫn còn: chọn
  *Đổi mật khẩu đồng bộ* trên một máy còn mở được để mã hóa lại.
- Xóa mật khẩu ở một máy thì máy khác cũng xóa theo.

Trên máy, kho mật khẩu được mã hóa AES-256-GCM. Khóa nằm trong kho bảo mật của hệ điều hành
(Windows DPAPI / Android Keystore). Nếu cài lại Windows mà mất khóa, kho cũ không mở được, nhưng
bản đồng bộ trên mây vẫn lấy lại được bằng mật khẩu đồng bộ.

## Phần F – iPhone / iPad (khi build bằng Codemagic)

iOS không cho dùng địa chỉ `localhost` như máy tính. Ki dùng cửa sổ đăng nhập an toàn của Apple
(ASWebAuthenticationSession), nên cần thêm mã riêng cho iOS:

1. **Google:** Google Cloud Console → Clients → **Create client** → Application type **iOS** →
   Bundle ID: `com.tenban.kibrowser` (giống `BUNDLE_ID` trong `codemagic.yaml`) → Create.
   Ghi lại **Client ID** (loại iOS không có secret).
2. **Microsoft:** Entra → App registrations → Ki → **Authentication → Add a platform → iOS / macOS**
   → Bundle ID `com.tenban.kibrowser` → Configure. Microsoft tự tạo địa chỉ `msauth.com.tenban.kibrowser://auth`.
3. **Codemagic:** App settings → **Environment variables** → tạo nhóm (group) tên `ki_secrets`, thêm
   `KI_GOOGLE_IOS_CLIENT_ID` (mã ở bước 1) và `KI_MS_CLIENT_ID` (giống Phần B), tick **Secure**.
4. Build lại trên Codemagic → TestFlight → thử đăng nhập trên iPhone.

## Bảo mật

- Mã ứng dụng **không** nằm trong mã nguồn mà chỉ nằm trong GitHub Secrets. Lưu ý: bất kỳ app
  cài trên máy nào cũng có thể bị mổ xẻ để lấy Client ID, vì thế Google và Microsoft thiết kế
  luồng PKCE để Client ID bị lộ cũng không nguy hiểm.
- Token đăng nhập được lưu mã hóa (Windows: Credential Manager/DPAPI, Android: Keystore).
- Đăng nhập dùng trình duyệt hệ thống, đúng khuyến nghị bảo mật của Google (RFC 8252). Google
  chặn đăng nhập bên trong WebView nhúng nên không làm theo cách đó.
