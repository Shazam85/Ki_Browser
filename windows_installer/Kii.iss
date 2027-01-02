; Inno Setup 6 – tạo bộ cài Kii-Setup-x.y.z.exe
; Biên dịch: ISCC.exe windows_installer\Kii.iss  (sau khi chạy: flutter build windows --release)

#define MyAppName "Kii"
#define MyAppExe "Kii.exe"
#define MyAppVersion GetEnv("KI_VERSION")
#if MyAppVersion == ""
  #undef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif
#define BuildDir "..\build\windows\x64\runner\Release"
#define WV2 AddBackslash(SourcePath) + "redist\MicrosoftEdgeWebview2Setup.exe"

[Setup]
AppId={{6F1B7C2A-4E8D-4B6A-9C3F-2D7E8A1B5C90}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher=Kii
VersionInfoVersion={#MyAppVersion}
VersionInfoProductName={#MyAppName}
VersionInfoDescription=Kii – trình duyệt
CloseApplications=yes
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=Kii-Setup-{#MyAppVersion}
SetupIconFile=..\assets\icon\app_icon.ico
UninstallDisplayIcon={app}\{#MyAppExe}
UninstallDisplayName={#MyAppName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
MinVersion=10.0

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#BuildDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
#ifexist WV2
; Trình tải WebView2 của Microsoft (~2 MB, tải từ mạng) – chỉ chạy khi máy chưa có.
; Trước đây kèm trọn bản offline làm bộ cài nặng ~300 MB dù Windows 10/11 hầu hết đã có sẵn.
Source: "{#WV2}"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: NeedsWebView2
#endif

; Bản 1.1.0 trở về trước tên là "Ki": xóa file chạy và lối tắt cũ khi cập nhật lên Kii.
; (Giữ nguyên dữ liệu người dùng: Yêu thích, mật khẩu, cookie… nằm trong AppData, không bị xóa.)
[InstallDelete]
Type: files; Name: "{app}\Ki.exe"
Type: files; Name: "{group}\Ki.lnk"
Type: files; Name: "{autodesktop}\Ki.lnk"

[Registry]
; Đăng ký Kii là một trình duyệt để Windows liệt kê trong "Ứng dụng mặc định".
; Người dùng vẫn phải tự chọn Kii ở Cài đặt Windows (Windows 10/11 không cho app tự đặt).
Root: HKLM; Subkey: "Software\Classes\KiiHTML"; ValueType: string; ValueData: "Tài liệu web Kii"; Flags: uninsdeletekey
Root: HKLM; Subkey: "Software\Classes\KiiHTML\DefaultIcon"; ValueType: string; ValueData: "{app}\{#MyAppExe},0"
Root: HKLM; Subkey: "Software\Classes\KiiHTML\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExe}"" ""%1"""
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\Kii"; ValueType: string; ValueData: "{#MyAppName}"; Flags: uninsdeletekey
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\Kii\DefaultIcon"; ValueType: string; ValueData: "{app}\{#MyAppExe},0"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\Kii\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExe}"""
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\Kii\Capabilities"; ValueType: string; ValueName: "ApplicationName"; ValueData: "{#MyAppName}"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\Kii\Capabilities"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "Trình duyệt Kii"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\Kii\Capabilities"; ValueType: string; ValueName: "ApplicationIcon"; ValueData: "{app}\{#MyAppExe},0"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\Kii\Capabilities\URLAssociations"; ValueType: string; ValueName: "http"; ValueData: "KiiHTML"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\Kii\Capabilities\URLAssociations"; ValueType: string; ValueName: "https"; ValueData: "KiiHTML"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\Kii\Capabilities\FileAssociations"; ValueType: string; ValueName: ".htm"; ValueData: "KiiHTML"
Root: HKLM; Subkey: "Software\Clients\StartMenuInternet\Kii\Capabilities\FileAssociations"; ValueType: string; ValueName: ".html"; ValueData: "KiiHTML"
Root: HKLM; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "Kii"; ValueData: "Software\Clients\StartMenuInternet\Kii\Capabilities"; Flags: uninsdeletevalue
; "Mở bằng…" cũng thấy Kii
Root: HKLM; Subkey: "Software\Classes\Applications\{#MyAppExe}\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Flags: uninsdeletekey

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Run]
#ifexist WV2
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "Installing Microsoft Edge WebView2 Runtime..."; Check: NeedsWebView2; Flags: waituntilterminated
#endif
Filename: "{app}\{#MyAppExe}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent
; Cập nhật từ bên trong Ki (cài im lặng): mở lại Ki bằng tài khoản người dùng, không phải quyền admin.
Filename: "{app}\{#MyAppExe}"; Flags: nowait runasoriginaluser; Check: IsAutoUpdate

[Code]
const
  WV2Key = '\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';

function HasVersion(Root: Integer; Key: String): Boolean;
var
  V: String;
begin
  Result := RegQueryStringValue(Root, Key, 'pv', V) and (V <> '') and (V <> '0.0.0.0');
end;

function IsAutoUpdate: Boolean;
begin
  Result := WizardSilent and (Pos('/KIUPDATE', Uppercase(GetCmdTail)) > 0);
end;

{ WebView2 có sẵn trên Windows 11 và hầu hết Windows 10 đã cập nhật }
function NeedsWebView2: Boolean;
begin
  Result := not (HasVersion(HKLM, 'SOFTWARE\WOW6432Node' + WV2Key) or
                 HasVersion(HKLM, 'SOFTWARE' + WV2Key) or
                 HasVersion(HKCU, 'Software' + WV2Key));
end;
