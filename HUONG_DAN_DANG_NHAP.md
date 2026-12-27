# Liên kết tài khoản và bật đồng bộ cho Kii (Gmail, Microsoft, email khác)

Giống Chrome, Edge, Cốc Cốc: đăng nhập một lần, Yêu thích, cài đặt, mật khẩu… của bạn có mặt trên mọi
máy cài Kii (Windows, Android, iPhone/iPad).

**Kii đăng nhập thế nào:** bấm **Đăng nhập** → trình duyệt mặc định mở trang đăng nhập **thật** của
Google/Microsoft → bạn đăng nhập và bấm **Cho phép** → Kii nhận mã qua `http://127.0.0.1` / `http://localhost`
(iPhone: cửa sổ đăng nhập an toàn của Apple). Kii **không bao giờ thấy mật khẩu tài khoản** của bạn.

**Dữ liệu nằm ở đâu:** Kii không có máy chủ riêng. Dữ liệu đồng bộ nằm trong **chính tài khoản đám mây
của bạn**:
- Google Drive: thư mục ẩn "dữ liệu ứng dụng" (quyền `drive.appdata`). Kii **không** xem được file khác.
- OneDrive: thư mục `Ứng dụng/Kii` (quyền `Files.ReadWrite.AppFolder`; tên thư mục theo tên bạn đặt ở bước B2).

---

## 0. Tổng quan – làm gì, ai làm

| Bước | Ai làm | Làm mấy lần | Thời gian |
|---|---|---|---|
| A. Tạo mã ứng dụng **Google** | Bạn (chủ dự án Kii) | 1 lần | 10–15 phút |
| B. Tạo mã ứng dụng **Microsoft** | Bạn (chủ dự án Kii) | 1 lần | 10–15 phút |
| C. Dán mã vào GitHub, build lại | Bạn | 1 lần | 20 phút (chờ build) |
| D. Đăng nhập và bật đồng bộ trong Kii | **Mỗi người dùng**, trên mỗi máy | Mỗi máy 1 lần | 1 phút |
| E. Đồng bộ mật khẩu (tùy chọn) | Mỗi người dùng | Mỗi máy 1 lần | 1 phút |
| F. iPhone/iPad | Bạn, khi build iOS | 1 lần | 10 phút |

Bước A–C chỉ cần làm **một lần cho cả dự án**. Người dùng Kii sau này chỉ làm bước D.
Chưa làm A–C thì Kii vẫn chạy bình thường, nút đăng nhập ghi **"chưa cấu hình"**.

**Chỉ dùng Gmail?** Làm A rồi C (bỏ B). **Chỉ dùng Outlook/Hotmail?** Làm B rồi C (bỏ A).

### Kii đồng bộ những gì (so với Chrome / Edge / Cốc Cốc)

| Dữ liệu | Kii | Chrome / Edge / Cốc Cốc |
|---|---|---|
| Yêu thích, thanh Yêu thích, Bộ sưu tập | ✅ | ✅ |
| Mật khẩu | ✅ (mã hóa đầu-cuối, Phần E) | ✅ |
| Cài đặt: công cụ tìm kiếm, giao diện sáng/tối, ngăn chặn theo dõi, tab ngủ, tab dọc, thanh bên, ảnh nền, tin tức | ✅ | ✅ |
| Liên kết nhanh trang thẻ mới | ✅ | ✅ |
| Tab đang mở trên máy khác (Thư viện → **Thiết bị khác**) | ✅ (cập nhật ~10 phút/lần) | ✅ |
| **Gửi tab tới thiết bị**: chuột phải vào tab (điện thoại: nhấn giữ thẻ tab) → *Gửi tab tới thiết bị của bạn* | ✅ máy nhận hiện thanh "Tab từ …" ở lần đồng bộ tới (khi mở Kii, hoặc tối đa 10 phút) | ✅ |
| Nhóm tab | ❌ chỉ lưu trên từng máy | ✅ (Chrome) |
| Địa chỉ và thông tin tự điền | ✅ | ✅ |
| Lịch sử | ✅ nếu bật "Đồng bộ cả lịch sử" (500 trang gần nhất) | ✅ |
| Tiện ích (extension) | ❌ cài lại trên từng máy | ✅ |
| Cookie / phiên đăng nhập các trang web | ❌ (Chrome, Edge cũng không đồng bộ) | ❌ |

---

## Phần A – Mã ứng dụng Google (cho tài khoản Gmail)

1. Mở <https://console.cloud.google.com> → đăng nhập Gmail của bạn → đồng ý điều khoản nếu được hỏi.
2. Thanh trên cùng → ô chọn dự án → **New Project** → *Project name*: `Kii Browser` → **Create**
   → chờ vài giây rồi chọn đúng dự án vừa tạo ở ô chọn dự án.
3. Ô tìm kiếm trên cùng gõ **Google Drive API** → mở kết quả → **Enable**.
4. Ô tìm kiếm gõ **Google Auth Platform** (trước đây tên là *OAuth consent screen*) → **Get started**:
   - *App information*: App name `Kii`, User support email: email của bạn → **Next**.
   - *Audience*: **External** → **Next**.
   - *Contact information*: email của bạn → **Next** → tick đồng ý → **Create**.
5. Trong Google Auth Platform, menu trái **Data Access** → **Add or remove scopes** → tick (dùng ô lọc):
   `openid`, `.../auth/userinfo.email`, `.../auth/userinfo.profile`, `.../auth/drive.appdata`
   → **Update** → **Save**.
6. **Test users – rất quan trọng.** Khi app còn ở chế độ *Testing*, **chỉ** những email có trong danh
   sách này mới đăng nhập được; email khác sẽ bị chặn với lỗi *403: access_denied*. Làm như sau:
   - Menu trái **Audience**. Kéo xuống mục **Test users**.
   - Bấm **+ Add users**. Một ô nhập hiện ra bên phải.
   - Gõ **địa chỉ Gmail đầy đủ** của bạn (vd `ban@gmail.com`). Mỗi dòng một email, hoặc nhập nhiều email
     cách nhau bằng dấu phẩy hay Enter. Thêm luôn email của những người sẽ dùng thử Kii.
   - Bấm **Save**. Danh sách hiện lại các email vừa thêm.
   - **Lưu ý:**
     - Tối đa **100** test user cho mỗi app. Thêm/bớt lúc nào cũng được (quay lại đúng mục này).
     - Phải là **tài khoản Google thật** (Gmail, hoặc email bất kỳ đã đăng ký tài khoản Google ở
       <https://accounts.google.com/signup> → *Dùng địa chỉ email hiện tại*). Email chưa phải tài khoản
       Google thì thêm vào đây cũng không đăng nhập được.
     - Email bạn thêm phải **trùng khít** email bạn bấm *Đăng nhập* trong Kii (sai một ký tự là bị chặn).
     - Dù chỉ mình bạn dùng, **vẫn phải** thêm email của bạn vào đây thì mới đăng nhập được.
     - Nếu quên bước này: khi đăng nhập Kii sẽ thấy *"Kii has not completed the Google verification
       process"* / *Error 403: access_denied* → quay lại thêm email rồi thử lại.
7. Menu trái **Clients** → **Create client** → *Application type*: **Desktop app** → Name `Kii Desktop`
   → **Create**. Bấm vào client vừa tạo, ghi lại:
   - **Client ID** (dạng `123456-abc….apps.googleusercontent.com`)
   - **Client secret** (dạng `GOCSPX-…`)

> **Chế độ Testing** (mặc định): chỉ người có tên trong *Test users* đăng nhập được, và **Google bắt đăng
> nhập lại sau 7 ngày**. Khi dùng ổn định: **Audience → Publish app** (chuyển *In production*), sau đó đăng
> xuất rồi đăng nhập lại trong Kii để nhận mã mới không hết hạn. Google có thể yêu cầu xác minh ứng dụng:
> cần trang chủ, chính sách quyền riêng tư (`PRIVACY_POLICY.md` đã điền tên và email) và có thể mất vài ngày.

## Phần B – Mã ứng dụng Microsoft (cho Outlook, Hotmail, Live, MSN, Microsoft 365)

1. Mở <https://entra.microsoft.com> → đăng nhập tài khoản Microsoft của bạn.
   - Nếu không vào được, hoặc thấy báo không có quyền tạo ứng dụng / không có thư mục (directory): tài
     khoản Microsoft cá nhân cần một thư mục Microsoft Entra. Cách phổ biến là đăng ký tài khoản Azure miễn
     phí tại <https://azure.microsoft.com/free> (có thể phải xác minh bằng thẻ, việc đăng ký ứng dụng
     không mất phí), rồi quay lại bước này.
2. Ô tìm kiếm trên cùng gõ **App registrations** → **New registration**:
   - *Name*: `Kii` (đây cũng là tên thư mục trên OneDrive và tên hiện khi người dùng cấp quyền).
   - *Supported account types*: **Accounts in any organizational directory and personal Microsoft
     accounts** (bắt buộc chọn mục này để Outlook/Hotmail cá nhân đăng nhập được).
   - *Redirect URI*: ô chọn nền tảng chọn **Public client/native (mobile & desktop)**, ô địa chỉ nhập
     `http://localhost` (không có số cổng, không có dấu `/` cuối).
   - **Register**.
3. Trang *Overview* của ứng dụng: ghi lại **Application (client) ID** (dạng `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`).
4. Menu trái **API permissions** → **Add a permission** → **Microsoft Graph** → **Delegated permissions**
   → tick `offline_access`, `User.Read`, `Files.ReadWrite.AppFolder` → **Add permissions**.
   (Không cần bấm "Grant admin consent" – người dùng tự đồng ý khi đăng nhập.)
5. Menu trái **Authentication** → kéo xuống *Advanced settings* → **Allow public client flows: Yes** → **Save**.

Microsoft **không** cần client secret cho Kii.

## Phần C – Đưa mã vào GitHub và build lại

1. Mở repo trên GitHub → **Settings** → menu trái **Secrets and variables → Actions** → tab **Secrets**.
2. **New repository secret**, tạo lần lượt (dán đúng, không thừa dấu cách):

   | Name | Value |
   |---|---|
   | `KI_GOOGLE_CLIENT_ID` | Client ID Google (A7) |
   | `KI_GOOGLE_CLIENT_SECRET` | Client secret Google (A7) |
   | `KI_MS_CLIENT_ID` | Application (client) ID Microsoft (B3) |

   (Tên secret vẫn bắt đầu bằng `KI_` – đúng như vậy, không đổi thành `KII_`.)
3. **Actions** → cột trái **Build Kii** → **Run workflow** → Branch `main` → **không** tick "Phát hành"
   → **Run workflow**. Chờ dấu ✅ (khoảng 15–20 phút).
4. Kiểm tra: bấm vào lần chạy → job **windows** → bước **Build ứng dụng Windows** → dòng đầu phải là
   `Google: True  Microsoft: True` (chỉ làm A thì `Microsoft: False` – đúng như mong đợi).
5. Tải artifact **Kii-Windows** (hoặc phát hành bản mới theo README) và cài đè lên bản cũ.
   Yêu thích, mật khẩu, cài đặt đang có trên máy được giữ nguyên.

## Phần D – Đăng nhập và bật đồng bộ (mỗi người dùng làm trên mỗi máy)

1. Mở Kii → bấm **hình người tròn** ở góc phải thanh công cụ.
   Trên điện thoại: **Menu (⋯) → Tài khoản & đồng bộ**. Hoặc **Cài đặt → Tài khoản & đồng bộ**.
2. Bấm **Đăng nhập bằng Google (Gmail)** hoặc **Đăng nhập bằng Microsoft (Outlook/Hotmail)**.
3. Trình duyệt mặc định của máy mở trang đăng nhập → chọn tài khoản → đăng nhập → **Cho phép / Accept**.
   - Google ở chế độ Testing báo **"Google hasn't verified this app"** → bấm **Continue** (vì là ứng dụng của bạn).
4. Thấy trang **"Đăng nhập Kii thành công"** → đóng trang đó, quay lại Kii. Hình tròn hiện ảnh/chữ cái của bạn,
   dòng trạng thái ghi **"Đã đồng bộ vừa xong"**.
5. Tùy chọn trong cùng bảng: **Đồng bộ cả lịch sử duyệt web**, **Đồng bộ mật khẩu** (Phần E), **Đồng bộ ngay**.
6. Máy thứ hai: cài Kii → đăng nhập **cùng tài khoản** → sau vài giây Yêu thích, cài đặt, địa chỉ… tự về.
   Lần đầu trên máy mới, dữ liệu sẵn có của máy đó được **gộp** với dữ liệu trên mây (không mất mục nào).

**Đồng bộ chạy thế nào:** thay đổi được gửi lên sau khoảng 4 giây; Kii nhận bản mới khi mở app, mỗi 10 phút,
hoặc khi bấm **Đồng bộ ngay**. Hai máy cùng sửa trước khi kịp đồng bộ thì Kii gộp danh sách (một mục vừa
xóa ở máy này có thể quay lại nếu máy kia vẫn còn và đã sửa cùng lúc).

**Mỗi lần một tài khoản:** Kii đăng nhập một tài khoản (Google *hoặc* Microsoft) tại một thời điểm. Đổi
tài khoản: **Đăng xuất** rồi đăng nhập tài khoản khác – dữ liệu trên máy được giữ và gộp vào tài khoản mới.

**Đăng xuất / xóa dữ liệu trên mây:** Cài đặt → Tài khoản & đồng bộ → **Đăng xuất**. Xóa hẳn bản lưu:
- Google: Google Drive (web) → ⚙ **Cài đặt → Quản lý ứng dụng** → Kii → **Tùy chọn → Xóa dữ liệu ứng dụng ẩn**;
  thu hồi quyền tại <https://myaccount.google.com/permissions>.
- Microsoft: xóa thư mục `Ứng dụng/Kii` (Apps/Kii) trong OneDrive; thu hồi quyền tại <https://account.live.com/consent/Manage>.

### Dùng email khác (Yahoo, iCloud, Zalo, email công ty/trường…)

Kii lưu dữ liệu đồng bộ trên **Google Drive hoặc OneDrive**, nên cần một tài khoản Google hoặc Microsoft.
Bạn **không cần đổi email**: tạo tài khoản Microsoft (hoặc Google) **bằng chính địa chỉ email bạn đang dùng**:

- **Tài khoản Microsoft bằng email bất kỳ:** mở <https://signup.live.com> → nhập email hiện có
  (vd `ban@yahoo.com`, `ban@congty.vn`) → tạo mật khẩu → Microsoft gửi mã xác minh vào hộp thư đó → nhập mã.
  Xong, trong Kii chọn **Đăng nhập bằng Microsoft** và dùng email đó. Mỗi tài khoản Microsoft có sẵn 5 GB
  OneDrive miễn phí – dữ liệu Kii chỉ chiếm vài trăm KB.
- **Tài khoản Google bằng email bất kỳ:** mở <https://accounts.google.com/signup> → **Dùng địa chỉ email
  hiện tại của bạn** (*Use your existing email*) → xác minh mã gửi về email đó → trong Kii chọn
  **Đăng nhập bằng Google**.
- **Email công ty/trường dùng Microsoft 365** (vd `ten@congty.com.vn` đăng nhập Outlook web của công ty):
  chọn **Đăng nhập bằng Microsoft** dùng luôn tài khoản đó, nếu quản trị viên công ty cho phép ứng dụng
  bên ngoài; nếu bị chặn sẽ thấy thông báo "Need admin approval" – nhờ quản trị viên duyệt ứng dụng Kii.
- **Google Workspace của công ty/trường:** tương tự, chọn **Đăng nhập bằng Google**; nếu bị chặn, nhờ quản
  trị viên cho phép ứng dụng (và bạn cần thêm email đó vào *Test users* khi app còn ở chế độ Testing).

---

## Phần E – Đồng bộ mật khẩu (tùy chọn, mã hóa đầu-cuối)

Mật khẩu **không** đồng bộ tự động như Yêu thích – bạn phải bật và đặt **mật khẩu đồng bộ** (giống
"Mã hóa bằng cụm mật khẩu đồng bộ" của Chrome):

1. Đã đăng nhập (Phần D) → Cài đặt → **Tài khoản & đồng bộ** → **Đồng bộ mật khẩu (mã hóa đầu-cuối)**.
2. Máy đầu tiên: đặt **mật khẩu đồng bộ** (≥ 8 ký tự, **không** trùng mật khẩu Gmail/Microsoft), nhập lại → OK.
3. Máy thứ hai: đăng nhập cùng tài khoản → **Đồng bộ mật khẩu** → nhập đúng mật khẩu đồng bộ đã đặt.
4. Mật khẩu xóa/sửa ở máy này thì máy kia cũng thay đổi theo.

- File `ki_passwords.json` trên Drive/OneDrive chỉ chứa dữ liệu đã mã hóa AES-256-GCM. Khóa sinh từ mật
  khẩu đồng bộ (PBKDF2-SHA256, 310.000 vòng) và **không bao giờ** được gửi đi: Google, Microsoft hay bất kỳ
  ai lấy được file đều không đọc được.
- **Quên mật khẩu đồng bộ** thì không mở được bản trên mây. Mật khẩu trên máy vẫn còn: trên một máy còn mở
  được, chọn **Đồng bộ mật khẩu → Đổi mật khẩu đồng bộ** để mã hóa lại; các máy khác nhập mật khẩu mới.

**Trình quản lý mật khẩu:** Cài đặt → **Trình quản lý mật khẩu** (hoặc Menu → Mật khẩu): tìm, thêm, sửa,
xóa; xem/sao chép/xuất mật khẩu cần Windows Hello (PIN, vân tay, khuôn mặt) hoặc khóa màn hình điện thoại;
nhập/xuất CSV (chuyển từ Chrome, Edge, Cốc Cốc – xem `HUONG_DAN_NHAP_DU_LIEU.md`); **Kiểm tra mật khẩu**
(bị lộ, dùng lại, yếu). Khi đăng nhập trang web, Kii hỏi **Lưu / Để sau / Không bao giờ**; lần sau tự điền,
nhiều tài khoản thì bấm 🔑 trong ô địa chỉ để chọn.

Trên máy, kho mật khẩu được mã hóa AES-256-GCM, khóa nằm trong kho bảo mật của hệ điều hành (Windows Credential Manager /
Android Keystore / iOS Keychain). Cài lại Windows làm mất khóa thì kho trên máy không mở được, nhưng bản đồng bộ
trên mây vẫn lấy lại được bằng mật khẩu đồng bộ.

## Phần F – iPhone / iPad (khi build bằng Codemagic)

iOS không cho dùng `localhost` như máy tính, nên cần thêm mã riêng:

1. **Google:** Google Auth Platform → **Clients → Create client** → *Application type* **iOS** →
   *Bundle ID*: `com.tenban.kibrowser` (giống `BUNDLE_ID` trong `codemagic.yaml`) → **Create**.
   Ghi lại **Client ID** (loại iOS không có secret).
2. **Microsoft:** App registrations → Kii → **Authentication → Add a platform → iOS / macOS** →
   *Bundle ID* `com.tenban.kibrowser` → **Configure** (Microsoft tự tạo `msauth.com.tenban.kibrowser://auth`).
3. **Codemagic:** App settings → **Environment variables** → nhóm (group) tên `ki_secrets`: thêm
   `KI_GOOGLE_IOS_CLIENT_ID` (bước 1) và `KI_MS_CLIENT_ID` (giống Phần B), tick **Secure**.
4. Build lại trên Codemagic → TestFlight → thử đăng nhập trên iPhone.

---

## Lỗi thường gặp

| Thông báo | Nguyên nhân | Cách sửa |
|---|---|---|
| Nút đăng nhập ghi **"chưa cấu hình"** | Bản Kii build khi chưa có secret | Làm Phần C, cài bản build mới |
| Google: **Error 403: access_denied** ("…has not completed the Google verification process") | Email chưa có trong *Test users* | A6: thêm email vào Test users |
| Google: **Error 400: redirect_uri_mismatch** | Client tạo sai loại (Web application) | A7: tạo lại client loại **Desktop app**, cập nhật 2 secret |
| Google: **Error 401: invalid_client** | Dán sai Client ID / Client secret | Kiểm tra lại 2 secret (không thừa dấu cách) |
| Sau ~7 ngày Kii báo **"Phiên đăng nhập đã hết hạn"** | App Google còn ở chế độ Testing | **Publish app** (xem ghi chú Phần A), đăng nhập lại |
| Microsoft: **AADSTS50011** (redirect URI không khớp) | Thiếu `http://localhost` ở nền tảng *Mobile and desktop* | B2/Authentication: thêm `http://localhost` dưới **Mobile and desktop applications** |
| Microsoft: **AADSTS700016** (application not found) | Sai Application (client) ID | Kiểm tra lại secret `KI_MS_CLIENT_ID` |
| Microsoft: **AADSTS50020** hoặc "tài khoản cá nhân không dùng được" | Chọn sai *Supported account types* | Authentication → *Supported account types* → chọn mục có **personal Microsoft accounts** |
| Microsoft: **AADSTS7000218** (cần client_secret) | Địa chỉ `http://localhost` bị đặt ở nền tảng *Web* | Xóa ở *Web*, thêm lại ở **Mobile and desktop applications**; bật *Allow public client flows* |
| Microsoft công ty: **Need admin approval** | Công ty chặn ứng dụng bên ngoài | Nhờ quản trị viên duyệt, hoặc dùng tài khoản Microsoft cá nhân |
| Trình duyệt báo không mở được `127.0.0.1` / `localhost` sau khi bấm Cho phép | Phần mềm diệt virus/tường lửa chặn kết nối nội bộ, hoặc đã quá 5 phút | Thử lại; tạm cho phép Kii trong tường lửa |
| Trạng thái **"Lỗi đồng bộ: Google Drive lỗi 403"** | Chưa bật Google Drive API (A3) hoặc chưa cấp quyền `drive.appdata` | Bật API, đăng xuất rồi đăng nhập lại để cấp quyền |

## Bảo mật

- Mã ứng dụng **không** nằm trong mã nguồn mà chỉ nằm trong GitHub Secrets, được đưa vào lúc build. Mọi ứng
  dụng cài trên máy đều có thể bị mổ xẻ để đọc Client ID – Google và Microsoft thiết kế luồng đăng nhập
  **PKCE** để việc lộ Client ID (và "client secret" của loại Desktop app) không gây nguy hiểm.
- Token đăng nhập được lưu mã hóa (Windows: kho bảo mật của Windows, Android: Keystore, iOS: Keychain).
- Đăng nhập dùng trình duyệt hệ thống theo khuyến nghị bảo mật RFC 8252; Google chặn đăng nhập bên trong
  WebView nhúng nên Kii không làm cách đó.
