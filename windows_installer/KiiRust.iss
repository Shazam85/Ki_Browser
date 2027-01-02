; Bộ cài Kii bản Rust: cài cho tài khoản hiện tại, không cần quyền admin.
#define V GetEnv("KII_RUST_VERSION")
#define WV2 AddBackslash(SourcePath) + "redist\MicrosoftEdgeWebview2Setup.exe"

[Setup]
AppId={{B3A1F0D4-7C52-4E6B-8E1A-90D5C2F7A611}
AppName=Kii (Rust)
AppVersion={#V}
AppPublisher=Kii
DefaultDirName={localappdata}\Programs\KiiRust
DisableProgramGroupPage=yes
DisableDirPage=yes
OutputDir=..\dist-rust
OutputBaseFilename=Kii-Rust-Setup-{#V}
SetupIconFile=..\assets\icon\app_icon.ico
UninstallDisplayIcon={app}\Kii-Rust.exe
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
CloseApplications=yes
MinVersion=10.0

[Files]
Source: "..\kii-rust\target\release\Kii-Rust.exe"; DestDir: "{app}"; Flags: ignoreversion
#ifexist WV2
Source: "{#WV2}"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: NeedsWebView2
#endif

[Icons]
Name: "{userprograms}\Kii (Rust)"; Filename: "{app}\Kii-Rust.exe"
Name: "{userdesktop}\Kii (Rust)"; Filename: "{app}\Kii-Rust.exe"

[Registry]
Root: HKCU; Subkey: "Software\Classes\KiiRustHTML"; ValueType: string; ValueData: "Trang web"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\KiiRustHTML\DefaultIcon"; ValueType: string; ValueData: "{app}\Kii-Rust.exe,0"
Root: HKCU; Subkey: "Software\Classes\KiiRustHTML\shell\open\command"; ValueType: string; ValueData: """{app}\Kii-Rust.exe"" ""%1"""
Root: HKCU; Subkey: "Software\Clients\StartMenuInternet\KiiRust"; ValueType: string; ValueData: "Kii (Rust)"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Clients\StartMenuInternet\KiiRust\shell\open\command"; ValueType: string; ValueData: """{app}\Kii-Rust.exe"""
Root: HKCU; Subkey: "Software\Clients\StartMenuInternet\KiiRust\Capabilities"; ValueType: string; ValueName: "ApplicationName"; ValueData: "Kii (Rust)"
Root: HKCU; Subkey: "Software\Clients\StartMenuInternet\KiiRust\Capabilities"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "Trình duyệt Kii"
Root: HKCU; Subkey: "Software\Clients\StartMenuInternet\KiiRust\Capabilities"; ValueType: string; ValueName: "ApplicationIcon"; ValueData: "{app}\Kii-Rust.exe,0"
Root: HKCU; Subkey: "Software\Clients\StartMenuInternet\KiiRust\Capabilities\URLAssociations"; ValueType: string; ValueName: "http"; ValueData: "KiiRustHTML"
Root: HKCU; Subkey: "Software\Clients\StartMenuInternet\KiiRust\Capabilities\URLAssociations"; ValueType: string; ValueName: "https"; ValueData: "KiiRustHTML"
Root: HKCU; Subkey: "Software\Clients\StartMenuInternet\KiiRust\Capabilities\FileAssociations"; ValueType: string; ValueName: ".html"; ValueData: "KiiRustHTML"
Root: HKCU; Subkey: "Software\Clients\StartMenuInternet\KiiRust\Capabilities\FileAssociations"; ValueType: string; ValueName: ".htm"; ValueData: "KiiRustHTML"
Root: HKCU; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "KiiRust"; ValueData: "Software\Clients\StartMenuInternet\KiiRust\Capabilities"; Flags: uninsdeletevalue

[Run]
#ifexist WV2
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "Microsoft Edge WebView2..."; Check: NeedsWebView2; Flags: waituntilterminated
#endif
Filename: "{app}\Kii-Rust.exe"; Description: "{cm:LaunchProgram,Kii}"; Flags: nowait postinstall skipifsilent

[Code]
function Has(Root: Integer; Key: String): Boolean;
var V: String;
begin
  Result := RegQueryStringValue(Root, Key + '\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', V) and (V <> '') and (V <> '0.0.0.0');
end;

function NeedsWebView2: Boolean;
begin
  Result := not (Has(HKLM, 'SOFTWARE\WOW6432Node') or Has(HKLM, 'SOFTWARE') or Has(HKCU, 'Software'));
end;
