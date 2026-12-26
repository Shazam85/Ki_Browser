# Hướng dẫn phát hành Kii lên App Store & Google Play và nhận tiền

> Cập nhật 12/2026. Chính sách của Apple/Google và luật thuế thay đổi thường xuyên – luôn đối chiếu
> trang chính thức trước khi nộp. Phần thuế mang tính định hướng, không thay thế tư vấn của cơ quan thuế.

---

## 0. ⚠️ Bản quyền Dragon Ball – đọc trước tiên

Son Goku, Dragon Ball, ngọc rồng 7 sao, kiểu chữ logo, tên "Kamehameha", "Saiyan"… thuộc quyền của
**Bird Studio / Shueisha / Toei Animation**. Nếu dùng chúng trong app bán thương mại mà không có giấy phép:

- Apple từ chối theo **Guideline 5.2.1** (Sở hữu trí tuệ); Google gỡ app theo **chính sách Sở hữu trí tuệ**
  và có thể **khóa vĩnh viễn tài khoản** nhà phát triển (mất luôn tiền chưa thanh toán).
- Chủ bản quyền gửi khiếu nại DMCA; tại Việt Nam có thể bị xử phạt hành chính theo Luật Sở hữu trí tuệ.

Vì vậy mã nguồn dùng biểu tượng quả cầu pha lê và **linh vật gốc "Kai"** theo *phong cách* anime võ thuật (tóc dựng, băng đô, võ phục,
hào quang khí) – phong cách chung thì không ai độc quyền. Cũng không đặt tên app chứa "Chrome", "Edge",
"Dragon Ball", "Goku".

**Muốn dùng Goku thật:** phải xin giấy phép thương mại từ Toei Animation (bộ phận Licensing) hoặc
đại lý được ủy quyền tại châu Á. Thực tế họ thường chỉ cấp cho doanh nghiệp, có phí bản quyền tối thiểu
và % doanh thu. Khi có hợp đồng, chỉ cần thay `lib/widgets/ki_mascot.dart` bằng hình được cấp phép, và
gửi kèm giấy phép trong phần "Notes" khi nộp duyệt Apple / "App content" của Google.

---

## 1. Chuẩn bị chung

| Việc | Ghi chú |
|---|---|
| Tên app | Kiểm tra trùng trên cả 2 store và tra cứu nhãn hiệu tại IP Vietnam (ipvietnam.gov.vn). Nên đăng ký nhãn hiệu "Kii" nếu làm lâu dài. |
| Chính sách quyền riêng tư | **Bắt buộc** ở cả hai store. Dùng mẫu `PRIVACY_POLICY.md`, đăng lên một trang web (GitHub Pages miễn phí). |
| Email & trang hỗ trợ | Cần URL hỗ trợ cho App Store. |
| Ảnh chụp màn hình | iPhone 6.9" (1320×2868), iPad nếu hỗ trợ; Android: tối thiểu 2 ảnh điện thoại + ảnh đồ họa nổi bật 1024×500. |
| Icon | 1024×1024 PNG không trong suốt (Apple), 512×512 (Google). |
| Tài khoản ngân hàng | Tài khoản **đứng tên bạn** tại ngân hàng Việt Nam có mã SWIFT (VCB, BIDV, Techcombank, ACB…). Nên mở thêm tài khoản USD để nhận ngoại tệ. |
| Mã số thuế cá nhân | Cần để kê khai thu nhập (xem mục 5). |

---

## 2. Chọn mô hình kiếm tiền

| Mô hình | Ưu | Nhược |
|---|---|---|
| **Miễn phí + Kii Pro (khuyên dùng)** – mua 1 lần hoặc gói tháng/năm mở khóa skin/linh vật, chặn quảng cáo nâng cao, đồng bộ | Nhiều người tải, dễ chuyển đổi | Phải code thêm mua trong ứng dụng (`in_app_purchase`) |
| Bán trả phí ngay khi tải (vd 25.000đ) | Không cần code thanh toán | Rất ít người trả tiền trước cho trình duyệt |
| Quảng cáo (AdMob) | Thu nhập thụ động | Mâu thuẫn với tính năng "chặn quảng cáo", làm xấu trải nghiệm |

**Quy định bắt buộc:** tính năng số (digital) bán trong app **phải** qua hệ thống thanh toán của store
(Apple In-App Purchase – Guideline 3.1.1; Google Play Billing). Không được tự gắn MoMo/ZaloPay/chuyển khoản
để mở khóa tính năng – sẽ bị từ chối hoặc gỡ app.

**Phí store giữ lại:** Apple 15% nếu tham gia *App Store Small Business Program* (doanh thu < 1 triệu USD/năm,
phải đăng ký), ngược lại 30%. Google Play 15% cho 1 triệu USD đầu mỗi năm, gói thuê bao 15%.
Thuế GTGT trên giao dịch của người mua tại Việt Nam do Apple/Google khấu trừ và nộp trước khi chia tiền cho bạn.

---

## 3. Google Play (Android)

1. **Tạo tài khoản**: play.google.com/console → chọn *Cá nhân* (Personal) → phí **25 USD một lần** (thẻ Visa/Master).
   Xác minh danh tính bằng CCCD/hộ chiếu, xác minh số điện thoại và địa chỉ.
   (Tổ chức/doanh nghiệp cần số D-U-N-S, miễn phí, xin tại dnb.com.)
2. **Tạo khóa ký app** (giữ bí mật, mất là không cập nhật được app) rồi đưa vào GitHub Secrets theo
   `HUONG_DAN_TUNG_BUOC.md` mục D2. Đặt `APP_ID` (vd `com.tenban.kibrowser`) – **không đổi được sau này**.
3. **Build**: GitHub Actions tự tạo `Kii-<phiên bản>-GooglePlay.aab` đã ký (artifact **Kii-Android**).
4. **Tạo app trong Play Console** → điền *App content*: Chính sách quyền riêng tư, Quyền truy cập ứng dụng,
   Quảng cáo (Không), Xếp hạng nội dung (bộ câu hỏi IARC – chọn có trình duyệt web không giới hạn),
   Đối tượng mục tiêu (≥ 18 tuổi cho đơn giản), **Data safety** (khai theo `HUONG_DAN_TUNG_BUOC.md` mục D3 –
   khác nhau tùy bản có bật đăng nhập/đồng bộ hay không).
5. **Kiểm thử kín bắt buộc với tài khoản cá nhân mới**: tạo bản *Closed testing*, mời **ít nhất 12 người thử**
   tham gia liên tục **14 ngày** → sau đó mới được bấm "Apply for production". Dùng thời gian này sửa lỗi.
6. **Bán hàng**:
   - Vào *Setup → Payments profile* tạo **hồ sơ thanh toán (merchant)**: tên, địa chỉ, tài khoản ngân hàng.
   - App trả phí: *Store presence → Pricing*, chọn giá (đặt một lần, Google tự quy đổi cho các nước).
   - Kii Pro: *Monetize → Products → In-app products / Subscriptions* tạo sản phẩm, ví dụ `kibrowser_pro`.
7. **Nhận tiền**: Google tổng kết doanh thu tháng và chuyển khoản quốc tế khoảng **ngày 15 tháng sau**, khi số dư
   đạt ngưỡng tối thiểu. Thêm ngân hàng ở *payments.google.com → Phương thức thanh toán*, Google gửi
   một khoản nhỏ để xác minh – bạn nhập đúng số tiền đó.

---

## 4. Apple App Store (iOS)

1. **Phần cứng**: bắt buộc có máy **Mac** chạy Xcode mới nhất (hoặc thuê Mac đám mây như MacinCloud, hoặc
   build qua dịch vụ CI như Codemagic). Không thể build/nộp iOS từ Windows thuần.
2. **Apple Developer Program**: developer.apple.com/programs → đăng ký *Individual* bằng Apple ID có bật xác thực
   2 lớp → **99 USD/năm**. Xác minh danh tính qua app Apple Developer trên iPhone (chụp CCCD/hộ chiếu).
   Tên người bán trên App Store sẽ là **họ tên thật** của bạn (tài khoản tổ chức thì hiện tên công ty).
3. **Ký hợp đồng & ngân hàng – bắt buộc để bán**: App Store Connect → *Business* (Agreements, Tax, and Banking):
   - Chấp nhận **Paid Apps Agreement**.
   - Thêm **tài khoản ngân hàng** (tên ngân hàng, SWIFT, số tài khoản, đúng tên chủ tài khoản như trên CCCD).
   - Điền **biểu mẫu thuế Mỹ W-8BEN** (cá nhân không phải người Mỹ). Việt Nam chưa có hiệp định tránh đánh thuế
     hai lần với Mỹ, nên Apple chỉ khấu trừ thuế Mỹ trên doanh thu bán *tại Mỹ*.
   - Đăng ký **App Store Small Business Program** để được phí 15%.
4. **Cấu hình Xcode** (`ios/Runner.xcworkspace`): Bundle ID (vd `com.tenban.kibrowser`), Team, Signing tự động,
   Display Name "Kii" (script `tools/patch_ios.py` tự đặt). Nếu muốn người dùng đặt làm *trình duyệt mặc định*: xin entitlement
   `com.apple.developer.web-browser` (gửi email theo trang "Preparing your app to be the default web browser").
5. **Build & tải lên**: `flutter build ipa --release` → mở `build/ios/archive/Runner.xcarchive` bằng Xcode
   → *Distribute App → App Store Connect*, hoặc dùng ứng dụng **Transporter** tải tệp `.ipa`.
6. **App Store Connect → tạo app**: điền mô tả tiếng Việt/Anh, từ khóa, URL hỗ trợ, URL quyền riêng tư,
   **App Privacy** (xem `HUONG_DAN_TUNG_BUOC.md` mục E7 – có/không đồng bộ khai khác nhau), **Age Rating** (chọn *Unrestricted Web Access* → mức
   tuổi cao), giá bán (*Pricing and Availability*) hoặc tạo *In-App Purchases* cho Kii Pro.
   Thử nghiệm trước qua **TestFlight**.
7. **Gửi duyệt**: thường 1–3 ngày. Lỗi hay gặp với trình duyệt: 2.5.6 (phải dùng WebKit – app đã tuân thủ),
   4.2 (tính năng quá ít), 5.2 (bản quyền hình ảnh), thiếu nút *Khôi phục giao dịch* (Restore Purchases) nếu có IAP.
8. **Nhận tiền**: Apple thanh toán theo tháng tài chính của Apple, tiền về **khoảng 33–45 ngày** sau khi tháng
   kết thúc, khi số dư vượt ngưỡng tối thiểu theo quốc gia ngân hàng. Xem *Payments and Financial Reports*.

---

## 5. Từ store về "ví" của bạn & nghĩa vụ thuế tại Việt Nam

**Dòng tiền:** Người mua → Apple/Google (trừ thuế GTGT + phí 15–30%) → **chuyển khoản quốc tế vào tài khoản
ngân hàng đứng tên bạn** → bạn tự chuyển sang ví MoMo/ZaloPay/VNPay nếu muốn.
Apple và Google **không trả trực tiếp vào ví điện tử**; ví điện tử chỉ liên kết được với tài khoản ngân hàng.

**Lưu ý với ngân hàng:**
- Nhận ngoại hối chuyển về cho cá nhân là hợp pháp; ngân hàng có thể yêu cầu giải trình nguồn tiền – lưu sẵn
  báo cáo thanh toán (Payment report của Apple, Earnings report của Google) và email thông báo thanh toán.
- Tên người thụ hưởng trên store phải **trùng khớp** tên tài khoản ngân hàng, nếu không tiền bị trả lại.
- Phí nhận điện quốc tế khoảng vài USD/lần; tài khoản USD tránh bị quy đổi tỷ giá ngay.

**Thuế (định hướng – xác nhận với Chi cục Thuế nơi cư trú):**
- Doanh thu từ bán ứng dụng là **thu nhập từ kinh doanh** của cá nhân. Bạn phải tự kê khai, nộp thuế
  (qua cổng thuedientu.gdt.gov.vn hoặc ứng dụng eTax Mobile); Apple/Google không khấu trừ thuế TNCN Việt Nam cho bạn.
- Từ 1/1/2026, thuế khoán với hộ/cá nhân kinh doanh được bãi bỏ (Nghị quyết 198/2025/QH15), chuyển sang tự
  kê khai theo doanh thu thực tế. Nhiều nguồn nêu ngưỡng doanh thu không phải nộp thuế GTGT và TNCN là
  **500 triệu đồng/năm**, nhưng có nguồn cho biết luật mới giao Chính phủ quy định ngưỡng này – hãy đối chiếu
  Luật Thuế TNCN (sửa đổi) và nghị định hướng dẫn hiện hành trước khi kê khai.
- Khi doanh thu lớn hoặc muốn có đối tác/nhà đầu tư: cân nhắc lập **hộ kinh doanh** hoặc **công ty TNHH**
  (đăng ký ngành lập trình máy vi tính / xuất bản phần mềm); khi đó đăng ký tài khoản tổ chức trên store và
  có thể được hưởng ưu đãi cho doanh nghiệp phần mềm.
- Lưu giữ hóa đơn chi phí (phí Apple 99 USD, Google 25 USD, thuê Mac, thiết kế) để chứng minh chi phí nếu cần.

---

## 6. Checklist trước khi bấm "Gửi duyệt"

- [ ] Không có hình/tên Dragon Ball, Chrome, Edge, logo của hãng khác.
- [ ] Đã thay `com.tenban` bằng định danh của bạn; version tăng mỗi lần nộp (`version: 1.0.1+2`).
- [ ] Chính sách quyền riêng tư đã điền tên + email, đăng công khai, khớp với khai báo Data safety / App Privacy.
- [ ] Nếu bật đăng nhập: app Google đã chuyển sang *In production* (bản *Testing* bắt đăng nhập lại sau 7 ngày).
- [ ] Đã thử trên máy thật: mở trang, tab, InPrivate, đọc to, tìm trong trang, tải tệp, xoay màn hình.
- [ ] Nếu có IAP: có nút *Khôi phục giao dịch*, mô tả rõ quyền lợi, giá, chu kỳ gia hạn, link Điều khoản.
- [ ] Hợp đồng trả phí + ngân hàng + thuế đã ở trạng thái *Active* (Apple) / hồ sơ thanh toán đã xác minh (Google).
