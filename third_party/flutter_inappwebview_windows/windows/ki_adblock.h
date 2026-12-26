// [Kii] Bộ chặn quảng cáo / trình theo dõi gốc cho WebView2.
// Danh sách tên miền do Dart gửi xuống qua lệnh "kiSetAdBlock" (webview_environment_channel_delegate.cpp);
// in_app_webview.cpp gọi kiIsBlockedUrl() cho mỗi yêu cầu mạng và trả 403 nếu bị chặn.
#ifndef FLUTTER_INAPPWEBVIEW_PLUGIN_KI_ADBLOCK_H_
#define FLUTTER_INAPPWEBVIEW_PLUGIN_KI_ADBLOCK_H_

#include <algorithm>
#include <cwctype>
#include <string>
#include <unordered_set>

namespace flutter_inappwebview_plugin
{
  // Chỉ đọc/ghi trên luồng giao diện (sự kiện WebView2 và kênh Flutter đều chạy ở đó).
  inline bool kiAdBlockOn = false;
  inline std::unordered_set<std::wstring> kiAdBlockHosts;

  // true nếu tên miền của [uri] (hoặc tên miền cha) nằm trong danh sách chặn.
  inline bool kiIsBlockedUrl(const wchar_t* uri)
  {
    if (!kiAdBlockOn || !uri || kiAdBlockHosts.empty()) return false;
    std::wstring u(uri);
    const auto p = u.find(L"://");
    if (p == std::wstring::npos) return false;
    const auto scheme = u.substr(0, p);
    if (scheme != L"http" && scheme != L"https" && scheme != L"ws" && scheme != L"wss") return false;
    const auto start = p + 3;
    const auto end = u.find_first_of(L"/?#", start);
    std::wstring host = u.substr(start, end == std::wstring::npos ? std::wstring::npos : end - start);
    const auto at = host.rfind(L'@');
    if (at != std::wstring::npos) host = host.substr(at + 1);
    if (host.empty() || host[0] == L'[') return false;  // địa chỉ IPv6 – không chặn
    const auto colon = host.find(L':');
    if (colon != std::wstring::npos) host = host.substr(0, colon);
    std::transform(host.begin(), host.end(), host.begin(),
      [](wchar_t c) { return static_cast<wchar_t>(std::towlower(c)); });
    while (!host.empty()) {
      if (kiAdBlockHosts.count(host)) return true;
      const auto dot = host.find(L'.');
      if (dot == std::wstring::npos) break;
      host = host.substr(dot + 1);
    }
    return false;
  }
}

#endif // FLUTTER_INAPPWEBVIEW_PLUGIN_KI_ADBLOCK_H_
