#include "../utils/flutter.h"
#include "../utils/log.h"
#include "../utils/strconv.h"
#include "../utils/string.h"
#include "webview_environment.h"
#include "webview_environment_channel_delegate.h"

#include "webview_environment_manager.h"
#include "../flutter_inappwebview_windows_plugin.h"
#include "../ki_adblock.h"

#include <cstdio>
#include <functional>
#include <memory>
#include <WebView2.h>
#include <wil/com.h>
#include <wil/wrl.h>

namespace flutter_inappwebview_plugin
{
  using namespace Microsoft::WRL;

  // [Ki] Hồ sơ (profile) của môi trường – nơi cài tiện ích, dùng chung cho mọi tab.
  static wil::com_ptr<ICoreWebView2Profile7> kiProfile7(WebViewEnvironment* env)
  {
    if (!env) return nullptr;
    auto webView = env->getWebView();
    if (!webView) return nullptr;
    wil::com_ptr<ICoreWebView2_13> webView13;
    if (FAILED(webView->QueryInterface(IID_PPV_ARGS(&webView13)))) return nullptr;
    wil::com_ptr<ICoreWebView2Profile> profile;
    if (FAILED(webView13->get_Profile(&profile)) || !profile) return nullptr;
    wil::com_ptr<ICoreWebView2Profile7> profile7;
    if (FAILED(profile->QueryInterface(IID_PPV_ARGS(&profile7)))) return nullptr;
    return profile7;
  }

  static flutter::EncodableValue kiExtensionToMap(ICoreWebView2BrowserExtension* ext)
  {
    wil::unique_cotaskmem_string id, name;
    BOOL enabled = FALSE;
    ext->get_Id(&id);
    ext->get_Name(&name);
    ext->get_IsEnabled(&enabled);
    return flutter::EncodableValue(flutter::EncodableMap{
      {flutter::EncodableValue("id"), flutter::EncodableValue(id ? wide_to_utf8(id.get()) : std::string())},
      {flutter::EncodableValue("name"), flutter::EncodableValue(name ? wide_to_utf8(name.get()) : std::string())},
      {flutter::EncodableValue("enabled"), flutter::EncodableValue(enabled == TRUE)},
    });
  }

  static std::string kiHr(HRESULT hr)
  {
    char buf[32];
    snprintf(buf, sizeof(buf), "0x%08lX", static_cast<unsigned long>(hr));
    return std::string(buf);
  }

  // Tìm tiện ích theo id rồi gọi [action] (hoặc báo lỗi nếu không thấy).
  static void kiWithExtension(WebViewEnvironment* env, const std::string& extId,
    std::shared_ptr<flutter::MethodResult<flutter::EncodableValue>> res,
    std::function<void(wil::com_ptr<ICoreWebView2BrowserExtension>)> action)
  {
    auto profile7 = kiProfile7(env);
    if (!profile7) { res->Error("NO_PROFILE", "WebView2 runtime does not support extensions"); return; }
    auto hr = profile7->GetBrowserExtensions(Callback<ICoreWebView2ProfileGetBrowserExtensionsCompletedHandler>(
      [res, extId, action](HRESULT error, ICoreWebView2BrowserExtensionList* list) -> HRESULT
      {
        if (FAILED(error) || !list) { res->Error("LIST_FAILED", kiHr(error)); return S_OK; }
        UINT count = 0;
        list->get_Count(&count);
        for (UINT i = 0; i < count; i++) {
          wil::com_ptr<ICoreWebView2BrowserExtension> ext;
          if (SUCCEEDED(list->GetValueAtIndex(i, &ext)) && ext) {
            wil::unique_cotaskmem_string id;
            ext->get_Id(&id);
            if (id && wide_to_utf8(id.get()) == extId) { action(ext); return S_OK; }
          }
        }
        res->Error("NOT_FOUND", "Extension not found: " + extId);
        return S_OK;
      }).Get());
    if (FAILED(hr)) res->Error("LIST_FAILED", kiHr(hr));
  }

  WebViewEnvironmentChannelDelegate::WebViewEnvironmentChannelDelegate(WebViewEnvironment* webViewEnv, flutter::BinaryMessenger* messenger)
    : webViewEnvironment(webViewEnv), ChannelDelegate(messenger, WebViewEnvironment::METHOD_CHANNEL_NAME_PREFIX + webViewEnv->id)
  {}

  void WebViewEnvironmentChannelDelegate::HandleMethodCall(const flutter::MethodCall<flutter::EncodableValue>& method_call,
    std::unique_ptr<flutter::MethodResult<flutter::EncodableValue>> result)
  {
    if (!webViewEnvironment) {
      result->Success();
      return;
    }

    // auto& arguments = std::get<flutter::EncodableMap>(*method_call.arguments());
    auto& methodName = method_call.method_name();

    if (string_equals(methodName, "dispose")) {
      if (webViewEnvironment->plugin && webViewEnvironment->plugin->webViewEnvironmentManager) {
        std::map<std::string, std::unique_ptr<WebViewEnvironment>>& webViewEnvironments = webViewEnvironment->plugin->webViewEnvironmentManager->webViewEnvironments;
        auto& id = webViewEnvironment->id;
        if (map_contains(webViewEnvironments, id)) {
          webViewEnvironments.erase(id);
        }
      }
      result->Success();
    }
    // [Kii] Bộ chặn quảng cáo gốc: {enabled: bool, hosts: [String]}.
    else if (string_equals(methodName, "kiSetAdBlock")) {
      auto& arguments = std::get<flutter::EncodableMap>(*method_call.arguments());
      kiAdBlockOn = get_fl_map_value<bool>(arguments, "enabled");
      kiAdBlockHosts.clear();
      auto it = arguments.find(flutter::EncodableValue("hosts"));
      if (it != arguments.end() && std::holds_alternative<flutter::EncodableList>(it->second)) {
        for (const auto& h : std::get<flutter::EncodableList>(it->second)) {
          if (std::holds_alternative<std::string>(h)) kiAdBlockHosts.insert(utf8_to_wide(std::get<std::string>(h)));
        }
      }
      result->Success(flutter::EncodableValue(static_cast<int64_t>(kiAdBlockHosts.size())));
    }
    // [Kii] Trả bàn phím từ trang web về giao diện Flutter.
    else if (string_equals(methodName, "kiFocusFlutter")) {
      auto view = webViewEnvironment->plugin ? webViewEnvironment->plugin->registrar->GetView() : nullptr;
      if (view && GetFocus() != view->GetNativeWindow()) {
        SetFocus(view->GetNativeWindow());
      }
      result->Success();
    }
    else if (string_equals(methodName, "kiSetTitle")) {
      auto view = webViewEnvironment->plugin ? webViewEnvironment->plugin->registrar->GetView() : nullptr;
      auto title = method_call.arguments() ? std::get_if<std::string>(method_call.arguments()) : nullptr;
      if (view && title) {
        SetWindowTextW(GetAncestor(view->GetNativeWindow(), GA_ROOT), utf8_to_wide(*title).c_str());
      }
      result->Success();
    }
    // [Ki] Quản lý tiện ích trình duyệt.
    else if (string_equals(methodName, "kiAddBrowserExtension")) {
      std::shared_ptr<flutter::MethodResult<flutter::EncodableValue>> res(std::move(result));
      auto& arguments = std::get<flutter::EncodableMap>(*method_call.arguments());
      auto path = get_fl_map_value<std::string>(arguments, "path");
      auto profile7 = kiProfile7(webViewEnvironment);
      if (!profile7) { res->Error("NO_PROFILE", "WebView2 runtime does not support extensions"); return; }
      auto hr = profile7->AddBrowserExtension(utf8_to_wide(path).c_str(),
        Callback<ICoreWebView2ProfileAddBrowserExtensionCompletedHandler>(
          [res](HRESULT error, ICoreWebView2BrowserExtension* ext) -> HRESULT
          {
            if (FAILED(error) || !ext) { res->Error("ADD_FAILED", kiHr(error)); }
            else { res->Success(kiExtensionToMap(ext)); }
            return S_OK;
          }).Get());
      if (FAILED(hr)) res->Error("ADD_FAILED", kiHr(hr));
    }
    else if (string_equals(methodName, "kiGetBrowserExtensions")) {
      std::shared_ptr<flutter::MethodResult<flutter::EncodableValue>> res(std::move(result));
      auto profile7 = kiProfile7(webViewEnvironment);
      if (!profile7) { res->Success(flutter::EncodableValue(flutter::EncodableList{})); return; }
      auto hr = profile7->GetBrowserExtensions(Callback<ICoreWebView2ProfileGetBrowserExtensionsCompletedHandler>(
        [res](HRESULT error, ICoreWebView2BrowserExtensionList* list) -> HRESULT
        {
          flutter::EncodableList out;
          if (SUCCEEDED(error) && list) {
            UINT count = 0;
            list->get_Count(&count);
            for (UINT i = 0; i < count; i++) {
              wil::com_ptr<ICoreWebView2BrowserExtension> ext;
              if (SUCCEEDED(list->GetValueAtIndex(i, &ext)) && ext) out.push_back(kiExtensionToMap(ext.get()));
            }
          }
          res->Success(flutter::EncodableValue(out));
          return S_OK;
        }).Get());
      if (FAILED(hr)) res->Error("LIST_FAILED", kiHr(hr));
    }
    else if (string_equals(methodName, "kiRemoveBrowserExtension")) {
      std::shared_ptr<flutter::MethodResult<flutter::EncodableValue>> res(std::move(result));
      auto& arguments = std::get<flutter::EncodableMap>(*method_call.arguments());
      auto extId = get_fl_map_value<std::string>(arguments, "id");
      kiWithExtension(webViewEnvironment, extId, res, [res](wil::com_ptr<ICoreWebView2BrowserExtension> ext)
        {
          auto hr = ext->Remove(Callback<ICoreWebView2BrowserExtensionRemoveCompletedHandler>(
            [res](HRESULT error) -> HRESULT
            {
              if (FAILED(error)) res->Error("REMOVE_FAILED", kiHr(error)); else res->Success(flutter::EncodableValue(true));
              return S_OK;
            }).Get());
          if (FAILED(hr)) res->Error("REMOVE_FAILED", kiHr(hr));
        });
    }
    else if (string_equals(methodName, "kiEnableBrowserExtension")) {
      std::shared_ptr<flutter::MethodResult<flutter::EncodableValue>> res(std::move(result));
      auto& arguments = std::get<flutter::EncodableMap>(*method_call.arguments());
      auto extId = get_fl_map_value<std::string>(arguments, "id");
      auto enable = get_fl_map_value<bool>(arguments, "enabled");
      kiWithExtension(webViewEnvironment, extId, res, [res, enable](wil::com_ptr<ICoreWebView2BrowserExtension> ext)
        {
          auto hr = ext->Enable(enable ? TRUE : FALSE, Callback<ICoreWebView2BrowserExtensionEnableCompletedHandler>(
            [res](HRESULT error) -> HRESULT
            {
              if (FAILED(error)) res->Error("ENABLE_FAILED", kiHr(error)); else res->Success(flutter::EncodableValue(true));
              return S_OK;
            }).Get());
          if (FAILED(hr)) res->Error("ENABLE_FAILED", kiHr(hr));
        });
    }
    else {
      result->NotImplemented();
    }
  }

  WebViewEnvironmentChannelDelegate::~WebViewEnvironmentChannelDelegate()
  {
    debugLog("dealloc WebViewEnvironmentChannelDelegate");
    webViewEnvironment = nullptr;
  }
}
