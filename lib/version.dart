/// Phiên bản và kênh phát hành – truyền lúc build (xem .github/workflows/build.yml):
///   --dart-define=KI_VERSION=1.1.0 --dart-define=KI_CHANNEL=github|store
const kiVersion = String.fromEnvironment('KI_VERSION', defaultValue: '1.1.0');

/// Mã lần build (7 ký tự của commit) để biết chính xác đang chạy bản nào.
const kiBuild = String.fromEnvironment('KI_BUILD', defaultValue: 'dev');

/// "github": bản tải từ GitHub (bộ cài Windows, APK) -> Kii tự báo khi có bản mới.
/// "store": bản trên Google Play / App Store / Microsoft Store -> cửa hàng tự cập nhật
/// (chính sách của Google Play cấm ứng dụng tự cập nhật ngoài cửa hàng).
const kiChannel = String.fromEnvironment('KI_CHANNEL', defaultValue: 'github');

/// Kho GitHub chứa các bản phát hành của Kii.
const kiRepo = String.fromEnvironment('KI_REPO', defaultValue: 'Shazam85/ki_browser');
