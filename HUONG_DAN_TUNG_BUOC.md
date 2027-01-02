# Kii – Hướng dẫn TỪNG BƯỚC cho người mới bắt đầu

Bạn không cần biết lập trình. Chỉ cần làm theo đúng thứ tự, mỗi bước có ghi rõ **bấm vào đâu**.

| Phần | Kết quả | Chi phí | Thời gian |
|---|---|---|---|
| A. Đưa mã nguồn lên GitHub | Kho chứa code online, máy chủ tự build giúp bạn | Miễn phí | 15 phút |
| B. Lấy bộ cài Windows `.exe` để demo offline | `Kii-Setup-<phiên bản>.exe` | Miễn phí | 20 phút |
| C. Lấy file `.apk` cài thử trên điện thoại Android | `Kii-demo-<phiên bản>.apk` | Miễn phí | (chạy cùng B) |
| D. Đưa lên Google Play | App trên CH Play | 25 USD một lần | 3–4 tuần (có 14 ngày thử nghiệm bắt buộc) |
| E. Đưa lên Apple App Store (không cần Mac) | App trên App Store | 99 USD/năm | 1–2 tuần |
| F. Lỗi thường gặp | | | |

Chuẩn bị: máy tính Windows có Internet, 1 email Gmail, 1 thẻ Visa/Mastercard (cho phần D, E), CCCD.

---

## PHẦN A – Đưa mã nguồn lên GitHub (làm 1 lần)

GitHub giống "Google Drive cho lập trình viên". Nó có máy chủ Windows/Linux miễn phí để **build giùm bạn**,
nên bạn không phải cài Flutter, Visual Studio hay Android Studio.

1. Tải file **`ki_browser.zip`** tôi gửi về máy, nhấp phải → **Extract All… (Giải nén tất cả)**.
   Bạn sẽ có thư mục `ki_browser` chứa: `lib`, `assets`, `tools`, `windows_installer`, `.github`, `pubspec.yaml`…
2. Vào **https://github.com** → **Sign up** → nhập email, mật khẩu, tên người dùng → xác minh email.
3. Góc trên phải bấm **+** → **New repository**.
   - *Repository name*: `ki_browser`
   - Chọn **Private** (chỉ mình bạn xem được code).
   - Đánh dấu ☑ **Add a README file** → bấm **Create repository**.
4. Trong trang repo vừa tạo, bấm **Add file** → **Upload files**.
5. Mở thư mục `ki_browser` trên máy, **chọn TẤT CẢ** bên trong (Ctrl + A) rồi **kéo thả** vào trang web.
   Đợi thanh tải chạy xong → kéo xuống bấm **Commit changes**.
6. **Kiểm tra thư mục ẩn `.github`** (rất hay bị sót khi kéo thả):
   trên trang repo phải thấy thư mục `.github`. Nếu **không thấy**:
   - Bấm **Add file → Create new file**.
   - Ô tên file gõ đúng: `.github/workflows/build.yml`
   - Mở file `ki_browser\.github\workflows\build.yml` trên máy bằng Notepad → Ctrl+A, Ctrl+C → dán vào ô nội dung.
   - Bấm **Commit changes…** → **Commit changes**.
7. **Đổi định danh app** (làm ngay để sau này không phải đổi): mở file `.github/workflows/build.yml` trên GitHub
   → bấm biểu tượng ✏️ → sửa dòng `APP_ID: com.tenban.kibrowser`, thay `tenban` bằng tên bạn viết liền,
   không dấu, chữ thường. Ví dụ `com.nguyenvana.kibrowser` → **Commit changes**.
   ⚠️ Định danh này **không bao giờ đổi được** sau khi đã lên Google Play/App Store.

---

## PHẦN B – Lấy bộ cài Windows `.exe` (cài offline để demo)

### B1. Cho GitHub build
1. Trong repo, bấm tab **Actions**. Nếu GitHub hỏi, bấm **I understand my workflows, go ahead and enable them**.
2. Bên trái chọn **Build Kii** → bên phải bấm **Run workflow** → **Run workflow** (nút xanh).
3. Đợi khoảng **10–20 phút**. Dấu ⏳ vàng nghĩa là đang chạy, ✅ xanh là xong, ❌ đỏ là lỗi (xem Phần F).
4. Bấm vào lần chạy có dấu ✅ → kéo xuống mục **Artifacts** → tải **Kii-Windows** (file zip).
5. Giải nén file zip này, bên trong có:
   - `Kii-Setup-<phiên bản>.exe` – **bộ cài đặt**, khoảng 15–20 MB.
   - `Kii-Portable-Windows.zip` – bản không cần cài, giải nén rồi chạy `Kii.exe`.
   - `Kii-<phiên bản>-MicrosoftStore-chi-de-kiem-tra.msix` – gói cho Microsoft Store (xem `HUONG_DAN_MICROSOFT_STORE.md`).
   Bản chính thức để chia sẻ nên lấy ở trang **Releases** (README → "Phát hành bản mới").

> Tài khoản miễn phí có 2.000 phút build/tháng cho repo Private (phút trên máy Windows bị tính gấp đôi).
> Mỗi lần build tốn khoảng 40–50 phút quota, đủ cho hàng chục lần build mỗi tháng.

### B2. Cài trên máy demo (không cần Internet)
1. Chép `Kii-Setup-<phiên bản>.exe` qua USB sang máy demo (Windows 10 hoặc 11, bản 64-bit).
2. Nhấp đúp để chạy. Windows sẽ hiện **"Windows protected your PC"** (do bộ cài chưa có chữ ký số):
   bấm **More info → Run anyway**.
3. Bấm **Yes** khi được hỏi quyền quản trị → **Next → Install → Finish**.
   Nếu máy chưa có *Microsoft Edge WebView2*, bộ cài sẽ tự tải từ Microsoft (lúc đó cần có mạng; Windows 10/11 cập nhật đều thường đã có sẵn).
4. Mở **Kii** từ biểu tượng ngoài Desktop hoặc Start Menu.
   Muốn gỡ: *Settings → Apps → Kii → Uninstall*.

> **Lưu ý khi demo offline:** "offline" ở đây là **cài đặt** không cần mạng. Trình duyệt vẫn cần Internet để
> mở trang web. Nếu phòng demo không có mạng, hãy chỉ trình diễn giao diện: Trang tab mới, linh vật Kai,
> lưới tab, InPrivate, Cài đặt, Thư viện.
>
> Cửa sổ rộng (≥ 900 điểm ảnh) dùng giao diện máy tính giống Edge (thanh tab, thanh công cụ, thanh bên);
> thu hẹp cửa sổ sẽ chuyển sang giao diện điện thoại. Trên Windows chưa có ảnh xem trước trong lưới tab.

### B3. Muốn file `.msi` thay vì `.exe`?
Bộ cài `.exe` (Inno Setup) là chuẩn phổ biến cho người dùng cá nhân. `.msi` chỉ cần khi công ty triển khai
hàng loạt qua Group Policy/Intune. Nếu bạn cần, báo tôi để thêm bước đóng gói WiX vào quy trình build.

### B4. (Tùy chọn) Tự build trên máy Windows của bạn
1. Cài **Visual Studio 2022 Community**, đánh dấu workload **Desktop development with C++**.
2. Cài **Flutter**: docs.flutter.dev → Get started → Windows → làm theo hướng dẫn, gồm cả việc thêm Flutter vào PATH.
3. Cài **Inno Setup 6** (jrsoftware.org/isdl.php).
4. Mở *PowerShell* trong thư mục `ki_browser` và chạy lần lượt:
   ```powershell
   flutter create . --org com.tenban --project-name ki_browser --platforms=windows
   flutter pub get
   flutter build windows --release
   & "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" windows_installer\Kii.iss
   ```
   Bộ cài nằm trong thư mục `dist`. Các bước đầy đủ (đổi tên file chạy thành Kii.exe, vá cho Visual Studio
   mới, kèm thư viện Visual C++…) nằm trong `.github/workflows/build.yml`, job `windows` – làm theo y hệt.

---

## PHẦN C – Cài thử trên điện thoại Android (không cần CH Play)

1. Ở cùng lần chạy Actions trong Phần B, tải artifact **Kii-Android** → giải nén → được `Kii-demo-<phiên bản>.apk`.
2. Gửi file `.apk` vào điện thoại (cáp USB, Zalo "Cloud của tôi", Google Drive…).
3. Trên điện thoại, mở file → Android hỏi *"Cho phép cài ứng dụng từ nguồn này?"* → bật **Cho phép** → **Cài đặt**.
4. Nếu Play Protect cảnh báo "ứng dụng không xác định", bấm **Chi tiết khác → Vẫn cài đặt**.

File APK demo được ký bằng khóa thử nghiệm. **Không dùng file này để nộp CH Play** (xem Phần D).

---

## PHẦN D – Đưa lên Google Play, từng bước

### D1. Tạo tài khoản nhà phát triển (khoảng 1–3 ngày chờ duyệt)
1. Vào **play.google.com/console** → đăng nhập Gmail → **Create account**.
2. Chọn loại **Yourself** (tài khoản cá nhân).
3. Điền *Developer name*: đây là tên hiển thị dưới app trên CH Play, ví dụ "Kii Studio".
4. Điền thông tin liên hệ, số điện thoại, xác minh email và số điện thoại bằng mã OTP.
5. Trả **25 USD** bằng thẻ Visa/Master (thanh toán một lần, dùng vĩnh viễn).
6. **Xác minh danh tính**: tải ảnh CCCD hai mặt. Tên khai phải **khớp hoàn toàn** với CCCD.
   Chờ email báo đã duyệt.

### D2. Tạo "khóa ký" thật cho app (cực kỳ quan trọng)
Mỗi app trên CH Play phải được ký bằng một khóa. **Mất khóa = không bao giờ cập nhật được app.**
Ở đây ta để GitHub tạo file `.aab` đã ký bằng khóa của bạn.

1. Trên máy Windows, cài **Java JDK 17**: vào adoptium.net → *Temurin 17* → tải bản `.msi` → Next liên tục.
2. Mở **Command Prompt** và chạy (thay mật khẩu theo ý bạn, **ghi lại mật khẩu**):
   ```
   keytool -genkey -v -keystore %USERPROFILE%\kibrowser-upload.jks -keyalg RSA -keysize 2048 -validity 10000 -alias upload
   ```
   Trả lời các câu hỏi (họ tên, tổ chức, thành phố, mã quốc gia `VN`) → gõ `yes`.
3. **Sao lưu** file `C:\Users\<tên bạn>\kibrowser-upload.jks` cùng mật khẩu vào USB và Google Drive.
   **Không** tải file này lên repo GitHub.
4. Đổi file khóa thành chuỗi chữ để lưu vào GitHub dạng bí mật. Mở PowerShell và chạy:
   ```powershell
   [Convert]::ToBase64String([IO.File]::ReadAllBytes("$env:USERPROFILE\kibrowser-upload.jks")) | Set-Clipboard
   ```
   (chuỗi đã được chép sẵn vào clipboard)
5. Trên GitHub, vào repo → **Settings → Secrets and variables → Actions → New repository secret**.
   Tạo lần lượt 3 secret:
   - `KEYSTORE_BASE64`: dán chuỗi vừa chép.
   - `KEYSTORE_PASSWORD`: mật khẩu khóa.
   - `KEY_ALIAS`: `upload`
   - (Tùy chọn) `KEY_PASSWORD`: chỉ cần nếu mật khẩu của khóa khác mật khẩu kho khóa.
6. Chạy lại **Actions → Build Kii → Run workflow**. Quy trình đã có sẵn bước ký: khi thấy `KEYSTORE_BASE64`,
   artifact **Kii-Android** sẽ có `Kii-<phiên bản>.apk` (đã ký) và **`Kii-<phiên bản>-GooglePlay.aab`** để nộp
   CH Play. Chưa có khóa thì chỉ có bản `Kii-demo-…apk` (khóa thử).

### D3. Tạo app trên Play Console
1. Play Console → **Create app**.
   - App name: `Kii – Trình duyệt` (nếu trùng, thêm chữ)
   - Default language: Tiếng Việt
   - App or game: **App**
   - Free or paid: chọn **Free** (khuyên dùng, sau này bán gói Pro). Nếu chọn Paid thì sau này
     **không đổi về Free được**.
   - Đánh dấu đồng ý các chính sách → **Create app**.
2. Ở **Dashboard**, làm lần lượt mục *Set up your app*. Mỗi mục bấm vào, điền, rồi **Save**:
   - **Privacy policy**: dán link chính sách. Cách tạo link miễn phí: tạo repo **Public** tên `kibrowser-privacy`
     trên GitHub, tải file `PRIVACY_POLICY.md` lên (đã sửa phần [ngoặc vuông]), vào **Settings → Pages →
     Branch: main → Save**. Vài phút sau có link dạng `https://<tên>.github.io/kibrowser-privacy/PRIVACY_POLICY`.
   - **App access**: *All functionality is available without special access*.
   - **Ads**: *No, my app does not contain ads*.
   - **Content rating**: email của bạn → Category: *All Other App Types*. Trả lời câu hỏi; câu "người dùng
     có thể truy cập Internet/trình duyệt không giới hạn" chọn **Yes**.
   - **Target audience**: chọn **18 and over**.
   - **Data safety** – khai **đúng thực tế** (Google kiểm tra và có thể gỡ app nếu khai sai):
     - Nếu **chưa** bật đăng nhập/đồng bộ (bản build không có mã Google/Microsoft): *Does your app collect or
       share user data?* → **No**. Lịch sử, Yêu thích, mật khẩu, địa chỉ chỉ lưu trên máy.
     - Nếu **có** đăng nhập/đồng bộ: chọn **Yes – collects**, **không chia sẻ (not shared)**, *encrypted in
       transit* = Yes, *users can request deletion* = Yes, việc thu thập là **tùy chọn (optional)**. Các loại:
       *Personal info* (Name, Email address, Address, Phone number – nếu dùng tự điền địa chỉ),
       *Web browsing* (Web browsing history – nếu bật đồng bộ lịch sử), *App activity* (Other user-generated
       content: Yêu thích, cài đặt). Mục đích: *App functionality*. Mật khẩu được mã hóa đầu-cuối nên theo
       hướng dẫn của Google không phải khai báo.
     - Đối chiếu lại hướng dẫn mới nhất: support.google.com/googleplay/android-developer/answer/10787469
   - **Government apps**: No. **Financial features**: None. **Health**: None.
   - **App category**: *Communication* hoặc *Tools*. Điền email liên hệ.
   - **Store listing**:
     - Mô tả ngắn (80 ký tự): `Trình duyệt nhanh, chặn theo dõi, InPrivate, đọc to – phong cách võ thuật anime`.
     - Mô tả đầy đủ: liệt kê tính năng có trong README.
     - Icon: dùng `assets/icon/app_icon_store_1024.png`, thu nhỏ về 512×512 bằng Paint
       (*Resize → Pixels → 512*).
     - Feature graphic 1024×500: tự làm trên Canva (miễn phí), dùng icon quả cầu và chữ "Kii".
     - Ảnh chụp màn hình điện thoại: tối thiểu 2 ảnh, chụp từ app demo đã cài ở Phần C.

### D4. Thử nghiệm kín 14 ngày (bắt buộc với tài khoản cá nhân mới)
1. Menu trái **Test and release → Testing → Closed testing** → **Create track** (hoặc dùng track *Alpha* có sẵn).
2. **Testers** → **Create email list** → nhập **ít nhất 12 Gmail** (bạn bè, người thân) → Save.
3. **Create new release** → tải file `.aab` (từ bước D2) lên → Release name `1.0.0` → Release notes
   `Phiên bản đầu tiên` → **Next → Save → Send for review**.
4. Khi được duyệt, copy **link tham gia thử nghiệm** gửi cho 12 người. Mỗi người mở link → **Become a tester**
   → cài app từ CH Play → **giữ app trên máy và mở dùng thỉnh thoảng trong 14 ngày liên tục**.
5. Sau 14 ngày, ở Dashboard bấm **Apply for production** → trả lời vài câu hỏi về đợt thử nghiệm
   (dùng ai thử, sửa những gì).

### D5. Phát hành chính thức
1. **Production → Create new release** → chọn lại file `.aab` (hoặc bản mới hơn) → **Countries/regions**:
   chọn Việt Nam và các nước muốn bán → **Send for review**.
2. Thời gian duyệt từ vài giờ đến 7 ngày. Bạn sẽ nhận email khi app đã lên CH Play.

### D6. Cài đặt nhận tiền
1. Play Console → **Settings → Payments profile** → tạo hồ sơ: tên, địa chỉ đúng như CCCD.
2. Thêm phương thức nhận tiền: vào payments.google.com → **Payment methods → Add bank account** →
   nhập tên ngân hàng, mã **SWIFT** (hỏi ngân hàng, ví dụ Vietcombank là BFTVVNVX), số tài khoản,
   tên chủ tài khoản (viết hoa, không dấu, giống trên thẻ ngân hàng).
3. Google sẽ chuyển một khoản nhỏ để thử. Vài ngày sau xem sao kê, nhập đúng số tiền đó để xác minh.
4. Khi bán gói Pro: **Monetize → Products → In-app products → Create product**, đặt mã `kibrowser_pro` và giá.
   Phần code mua hàng trong app tôi sẽ viết khi bạn sẵn sàng.

---

## PHẦN E – Đưa lên Apple App Store (KHÔNG cần máy Mac)

Bình thường muốn làm app iPhone bắt buộc phải có máy Mac. Ta dùng **Codemagic**: dịch vụ cho thuê máy Mac
trên mạng, có phút build miễn phí hằng tháng, kết nối thẳng với GitHub.

### E1. Đăng ký Apple Developer (99 USD/năm)
1. Dùng iPhone: cài app **Apple Developer** từ App Store.
2. Đăng nhập Apple ID. Apple ID phải bật **xác thực 2 yếu tố**
   (*Cài đặt → [Tên bạn] → Đăng nhập & Bảo mật*).
3. Trong app chọn **Account → Enroll Now** → chọn **Individual** → quét CCCD hoặc hộ chiếu theo hướng dẫn
   → điền tên, địa chỉ bằng **tiếng Anh không dấu**, đúng như giấy tờ → thanh toán **99 USD**.
4. Chờ email "Welcome to the Apple Developer Program" (thường 1–2 ngày).

### E2. Ký hợp đồng bán hàng, thuế, ngân hàng
1. Vào **appstoreconnect.apple.com** → **Business**.
2. **Paid Apps** → **View and Agree to Terms**.
3. **Bank Accounts → Add** → chọn quốc gia Vietnam → nhập SWIFT, số tài khoản, tên chủ tài khoản giống hệt ngân hàng.
4. **Tax Forms → U.S. Form W-8BEN** → điền họ tên, quốc tịch Vietnam, địa chỉ, *Foreign tax identifying number*
   (mã số thuế cá nhân Việt Nam), ký bằng tên của bạn.
5. Chờ trạng thái chuyển sang **Active**.
6. Đăng ký **App Store Small Business Program** (tìm trên developer.apple.com) để Apple chỉ thu phí 15% thay vì 30%.

### E3. Tạo Bundle ID và app
1. Vào **developer.apple.com/account → Certificates, IDs & Profiles → Identifiers → +** → chọn **App IDs → App**.
   - Description: `Kii`
   - Bundle ID: **Explicit** → nhập **đúng** `com.nguyenvana.kibrowser` (giống `APP_ID` ở Phần A, bước 7)
     → **Continue → Register**.
2. **App Store Connect → Apps → + → New App**:
   - Platform: iOS. Name: `Kii – Trình duyệt` (nếu trùng tên, thêm chữ).
   - Primary language: Vietnamese. Bundle ID: chọn cái vừa tạo. SKU: `kibrowser001`.
   - User access: Full Access → **Create**.

### E4. Tạo khóa API cho Codemagic
1. App Store Connect → **Users and Access → Integrations → App Store Connect API → Team Keys → +**.
2. Name: `Codemagic`, Access: **App Manager** → **Generate**.
3. Ghi lại **Issuer ID** và **Key ID**, bấm **Download API Key** để tải file `.p8`.
   File này **chỉ tải được 1 lần**, hãy cất kỹ.

### E5. Cấu hình Codemagic
1. Vào **codemagic.io** → **Sign up with GitHub** → cho phép truy cập repo `ki_browser`.
2. **Team settings → Integrations → Developer Portal → Connect** →
   - App Store Connect API key name: nhập **đúng** `KiBrowser ASC Key`
   - Issuer ID, Key ID: dán vào
   - Tải lên file `.p8` → **Save**.
3. Trên GitHub, mở file `codemagic.yaml` → ✏️ → sửa **2 dòng** `com.tenban.kibrowser` thành Bundle ID của bạn
   → Commit.
4. Codemagic → **Add application** → chọn repo `ki_browser` → loại dự án **Flutter App** →
   Codemagic tự đọc file `codemagic.yaml`.
5. Bấm **Start new build** → chọn workflow **iOS -> TestFlight** → **Start**.
   Chờ khoảng 20–30 phút. Codemagic sẽ tự tạo chứng chỉ, ký app, build file `.ipa` và gửi lên TestFlight.

### E6. Thử trên iPhone bằng TestFlight
1. App Store Connect → app Kii → tab **TestFlight**. Bản build xuất hiện sau khoảng 10–30 phút xử lý.
2. **Internal Testing → +** → thêm chính email Apple ID của bạn.
3. Trên iPhone cài app **TestFlight** → mở lời mời → **Install** → dùng thử Kii.

### E7. Điền thông tin và gửi duyệt
App Store Connect → app → **iOS App 1.0**:
1. **Screenshots**: cần ảnh cho iPhone 6.9 inch (1320×2868). Chụp trên iPhone đời Pro Max, hoặc tải ảnh
   chụp thường lên trang appmockup/Canva để căn đúng kích thước.
2. **Promotional text, Description, Keywords** (ví dụ `trình duyệt,browser,chặn quảng cáo,ẩn danh,đọc to`),
   **Support URL** (dùng link GitHub Pages ở D3), **Copyright**: `2026 Nguyen Van A`.
3. **Build**: bấm **+** → chọn bản build từ Codemagic.
4. **App Review Information**: số điện thoại, email; Notes:
   `Kii is a web browser built on WKWebView. Sign-in (Google/Microsoft) is optional and only used to sync the user's own data to their own Drive/OneDrive.`
5. Menu trái:
   - **App Privacy** → Get Started: nếu bản iOS **có** mã đăng nhập (đồng bộ) thì chọn **Yes** và khai
     *Contact Info* (Name, Email, Phone, Physical Address – nếu dùng tự điền), *Browsing History* (nếu đồng bộ
     lịch sử), *User Content*; mục đích *App Functionality*, **không** dùng để theo dõi (*Not used for tracking*),
     có liên kết với danh tính (*Linked to user*). Không có đăng nhập thì chọn **No** → Publish.
   - **Age Rating** → khi được hỏi *Unrestricted Web Access* chọn **Yes**.
   - **Pricing and Availability** → chọn **Free** (hoặc đặt giá), Availability: các nước muốn bán.
6. Bấm **Add for Review → Submit**. Thường 1–3 ngày sẽ có email báo kết quả.
   Nếu bị từ chối, Apple ghi rõ lý do trong *Resolution Center*. Hãy copy lý do gửi tôi để sửa.

### E8. Nhận tiền từ Apple
Apple tự chuyển tiền vào tài khoản ở bước E2 hằng tháng, khoảng 33–45 ngày sau khi kết thúc tháng bán hàng.
Xem báo cáo ở **App Store Connect → Payments and Financial Reports**. Tiền về ngân hàng rồi bạn chuyển sang
ví MoMo/ZaloPay như bình thường. Phần nghĩa vụ thuế xem `HUONG_DAN_PHAT_HANH.md` mục 5.

---

## PHẦN F – Lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| Tab Actions không thấy "Build Kii" | Thiếu thư mục `.github` → làm lại Phần A bước 6. |
| Build ❌ đỏ | Bấm vào lần chạy → bấm bước có dấu ❌ → copy ~30 dòng cuối gửi tôi. |
| Windows báo "Windows protected your PC" | Bình thường với phần mềm chưa ký số → *More info → Run anyway*. Muốn hết cảnh báo: phát hành qua Microsoft Store (xem `HUONG_DAN_MICROSOFT_STORE.md`) hoặc mua chứng chỉ ký mã (code signing). |
| App Windows mở lên màn hình trắng ở trang web | Máy thiếu WebView2: cài *Evergreen Standalone Installer x64* từ trang Microsoft Edge WebView2. |
| Android báo "Ứng dụng chưa được cài đặt" | Gỡ bản cũ (khác khóa ký) rồi cài lại. |
| CH Play báo "Package name already exists" | `APP_ID` đã có người dùng → đổi tên khác (Phần A bước 7). |
| Apple từ chối 4.2 *Minimum Functionality* | Ghi rõ các tính năng (InPrivate, Bộ sưu tập, Đọc to, Trình đọc) trong Notes và mô tả. |
| Apple/Google từ chối vì bản quyền | Kiểm tra không có hình, tên Dragon Ball/Goku, logo Chrome/Edge trong ảnh chụp và mô tả. |
| Codemagic báo lỗi "No matching profiles" | Bundle ID trong `codemagic.yaml` khác với Bundle ID trên Apple Developer → sửa cho giống nhau. |
