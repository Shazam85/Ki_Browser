# Duyệt web như người dùng thật: mở Kii KHÔNG kèm địa chỉ, gõ địa chỉ, bấm chuột vào trang.
# Kii tắt giữa chừng -> in ngăn xếp lỗi (crash dump) và trả mã lỗi 1.
param([Parameter(Mandatory)][string]$Exe, [string]$Out = 'e2e', [string]$Symbols = '', [switch]$Rust)
$ErrorActionPreference = 'Continue'
New-Item -ItemType Directory -Force $Out, "$Out\dumps" | Out-Null
$Out = (Resolve-Path $Out).Path
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type @'
using System; using System.Runtime.InteropServices;
public static class U {
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, int x, int y, int d, UIntPtr e);
  [DllImport("user32.dll")] static extern void keybd_event(byte vk, byte scan, uint f, UIntPtr e);
  [DllImport("user32.dll")] static extern uint MapVirtualKey(uint c, uint t);
  // Gửi phím kèm mã quét như bàn phím thật (SendKeys gửi mã quét 0, Flutter không nhận ra phím).
  public static void Key(byte vk, bool ctrl) {
    byte c = (byte)MapVirtualKey(0x11, 0), k = (byte)MapVirtualKey(vk, 0);
    if (ctrl) { keybd_event(0x11, c, 0, UIntPtr.Zero); System.Threading.Thread.Sleep(60); }
    keybd_event(vk, k, 0, UIntPtr.Zero); System.Threading.Thread.Sleep(60);
    keybd_event(vk, k, 2, UIntPtr.Zero); System.Threading.Thread.Sleep(60);
    if (ctrl) keybd_event(0x11, c, 2, UIntPtr.Zero);
  }
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
}
'@
[U]::SetProcessDPIAware() | Out-Null
# Windows tự ghi crash dump đầy đủ khi Kii sập.
$k = "HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting\LocalDumps\$(Split-Path $Exe -Leaf)"
New-Item -Path $k -Force | Out-Null
Set-ItemProperty $k DumpFolder "$Out\dumps"; Set-ItemProperty $k DumpType 2 -Type DWord

$script:n = 0
function Shot([string]$name) {
  $script:n++
  $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
  $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  try { $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size) } catch { "chụp lỗi: $_" }
  $bmp.Save("$Out\$('{0:d2}' -f $script:n)-$name.png")
  # Ảnh nhỏ in thẳng vào log để xem được mà không cần tải artifact.
  $s = New-Object System.Drawing.Bitmap $bmp, 720, ([int](720 * $b.Height / $b.Width))
  # Đếm số màu trong vùng trang web: trang trắng chỉ có vài màu.
  $colors = @{}
  for ($x = 30; $x -lt 660; $x += 5) { for ($y = 90; $y -lt 490; $y += 5) { $colors[$s.GetPixel($x, $y).ToArgb()] = 1 } }
  $script:mau = $colors.Count
  # Độ sáng trung bình (0 tối – 255 sáng), để biết tiện ích Dark Reader có chạy không.
  $script:sang = [int](($colors.Keys | ForEach-Object { $c = [System.Drawing.Color]::FromArgb($_); ($c.R + $c.G + $c.B) / 3 } | Measure-Object -Average).Average)
  $m = New-Object IO.MemoryStream
  $s.Save($m, [System.Drawing.Imaging.ImageFormat]::Jpeg)
  Write-Host "IMG|$('{0:d2}' -f $script:n)-$name|$([Convert]::ToBase64String($m.ToArray()))"
}
function Click([double]$fx, [double]$fy) {
  $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
  [U]::SetCursorPos([int]($b.Width * $fx), [int]($b.Height * $fy)) | Out-Null
  Start-Sleep -Milliseconds 400
  [U]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 80
  [U]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero)
}
function Alive([string]$step) {
  $script:p.Refresh()
  if ($script:p.HasExited) {
    Write-Host "SAP|$step|exit=0x$('{0:X8}' -f $script:p.ExitCode)"
    Start-Sleep -Seconds 8
    Get-WinEvent -FilterHashtable @{LogName='Application'; Level=1,2; StartTime=$script:t0} -ErrorAction SilentlyContinue |
      Where-Object { $_.Message -match 'Kii|Ki\.exe' } | Select-Object -First 3 | ForEach-Object { Write-Host "EVT|$($_.Message)" }
    $cdb = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\Debuggers\x64\cdb.exe" -ErrorAction SilentlyContinue
    $d = Get-ChildItem "$Out\dumps\*.dmp" -ErrorAction SilentlyContinue | Select-Object -First 1
    Write-Host "DUMP|$($d.Name)|cdb=$([bool]$cdb)"
    if ($cdb -and $d) {
      $sym = "srv*C:\symbols*https://msdl.microsoft.com/download/symbols"
      if ($Symbols) { $sym = "$Symbols;$sym" }
      & $cdb.FullName -z $d.FullName -y $sym -lines -c '.ecxr; kn 60; !analyze -v; q' 2>&1 | Select-Object -First 260 | ForEach-Object { Write-Host "CDB|$_" }
    }
    return $false
  }
  Write-Host "SONG|$step|title=$($script:p.MainWindowTitle)|mau=$script:mau|ram=$([int]($script:p.WorkingSet64/1MB))MB"
  return $true
}
# Trang phải hiện thật: không trắng, và (bản Rust) tên cửa sổ là tiêu đề của trang.
$script:bad = @(); $script:hong = @()
$names = @{ vnexpress='VnExpress'; google='Google'; youtube='YouTube'; wikipedia='Wikipedia'; facebook='Facebook'; tuoitre='Tuổi Trẻ'; github='GitHub'; shopee='Shopee' }
function Shown([string]$what) {
  $n = $names[$what.Split('.')[0]]
  for ($i = 0; $i -lt 5; $i++) {   # trang chậm: chờ thêm tối đa 25 giây
    $script:p.Refresh(); $t = $script:p.MainWindowTitle
    if ($script:mau -ge 12 -and $t -like "*$n*Kii") { return }
    Start-Sleep -Seconds 5; Shot "$what-cho"
  }
  $script:hong += $what; Write-Host "TRANG|$what|mau=$script:mau|title=$t"
}
$script:t0 = Get-Date
$script:p = Start-Process $Exe -PassThru
Start-Sleep -Seconds 15
if (-not (Alive 'khoi-dong')) { exit 1 }
[U]::ShowWindow($p.MainWindowHandle, 3) | Out-Null
[U]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Seconds 3
Shot 'khoi-dong'
[System.Windows.Forms.SendKeys]::SendWait('{ESC}'); Start-Sleep -Seconds 8
Shot 'trang-chu'
# Bấm đúng các ô liên kết ở trang chủ (màn hình 1024x768 của máy build), rồi bấm trong trang vừa mở.
$tiles = [ordered]@{ vnexpress=@(0.325,0.722); google=@(0.175,0.60); youtube=@(0.275,0.60); wikipedia=@(0.425,0.722); facebook=@(0.375,0.60) }
$home_ = 0.14, 0.116
if ($Rust) {
  $tiles = [ordered]@{ vnexpress=@(0.645,0.44); google=@(0.15,0.44); youtube=@(0.25,0.44); facebook=@(0.35,0.44); tuoitre=@(0.745,0.44) }
  $home_ = 0.137, 0.112
}
foreach ($t in $tiles.Keys) {
  Click $tiles[$t][0] $tiles[$t][1]; Start-Sleep -Seconds 9
  Shot "o-$t"; if (-not (Alive "mo o $t")) { exit 1 }
  Shown $t
  Click 0.35 0.5; Start-Sleep -Seconds 6
  Shot "o-$t-bam"; if (-not (Alive "bam trong $t")) { exit 1 }
  [U]::Key(0x1B, $false); Start-Sleep -Milliseconds 600   # đóng hộp thoại xin quyền nếu có
  Click $home_[0] $home_[1]; Start-Sleep -Seconds 3   # nút Trang chủ
  if (-not (Alive "ve trang chu sau $t")) { exit 1 }
}
foreach ($u in 'https://tuoitre.vn','https://github.com','https://shopee.vn') {
  $h = ([uri]$u).Host
  Set-Clipboard $u
  [U]::Key(0x1B, $false); Start-Sleep -Milliseconds 600   # đóng hộp thoại xin quyền nếu có
  # Lần lượt thử cả hai cách: phím tắt Ctrl+L và bấm chuột vào ô địa chỉ.
  if ($h -eq 'github.com') { Click 0.4 0.116 } else { [U]::Key(0x4C, $true) }
  Start-Sleep -Milliseconds 700
  [U]::Key(0x41, $true); Start-Sleep -Milliseconds 200
  [U]::Key(0x56, $true); Start-Sleep -Milliseconds 500
  [U]::Key(0x0D, $false); Start-Sleep -Seconds 9
  Shot $h; if (-not (Alive "mo $h")) { exit 1 }
  Shown $h
  Click 0.35 0.5; Start-Sleep -Seconds 6
  Shot "$h-bam"; if (-not (Alive "bam trong $h")) { exit 1 }
}
# Phím tắt khi con trỏ đang ở TRONG trang web: Ctrl+T mở tab mới, tên cửa sổ về "Kii"; Ctrl+W quay lại.
[U]::Key(0x54, $true); Start-Sleep -Seconds 2; $p.Refresh(); $t1 = $p.MainWindowTitle
[U]::Key(0x57, $true); Start-Sleep -Seconds 2; $p.Refresh(); $t2 = $p.MainWindowTitle
Write-Host "TRANG|phim-tat|tab moi='$t1'|dong tab='$t2'"
if ($t1 -ne 'Kii' -or $t2 -notlike '*Shopee*') { $script:bad += 'phim-tat' }
if ($Rust) {
  function Go([string]$u, [int]$wait) {
    Set-Clipboard $u
    [U]::Key(0x4C, $true); Start-Sleep -Milliseconds 700
    [U]::Key(0x41, $true); Start-Sleep -Milliseconds 200
    [U]::Key(0x56, $true); Start-Sleep -Milliseconds 500
    [U]::Key(0x0D, $false); Start-Sleep -Seconds $wait
  }
  Go 'https://example.com' 5; Shot 'example-sang'; $s1 = $script:sang
  # Cài tiện ích thật từ Chrome Web Store bằng nút của Kii.
  Go 'https://chromewebstore.google.com/detail/dark-reader/eimadpbcbfnmbkopoojfekhnkhdbieeh' 9; Shot 'cua-hang'
  Click 0.938 0.171; Start-Sleep -Seconds 12; Shot 'hoi-cai'
  Click 0.7208 0.398; Start-Sleep -Seconds 8; Shot 'da-cai'
  if (-not (Alive 'cai tien ich')) { exit 1 }
  Go 'https://example.com' 7; Shot 'example-toi'; $s2 = $script:sang
  Write-Host "TRANG|tien-ich|do sang truoc=$s1 sau=$s2"
  if ($s2 -ge $s1 - 60) { $script:bad += 'tien-ich' }
  # Tắt rồi mở lại: tab và tiện ích phải còn.
  $p.CloseMainWindow() | Out-Null
  if (-not $p.WaitForExit(15000)) { $script:bad += 'khong-tat-duoc' }
  $script:p = Start-Process $Exe -PassThru; Start-Sleep -Seconds 14; Shot 'mo-lai'
  if (-not (Alive 'mo lai')) { exit 1 }
  Write-Host "TRANG|mo-lai|title=$($script:p.MainWindowTitle)|do sang=$script:sang"
  if ($script:p.MainWindowTitle -notlike 'Example*' -or $script:sang -ge $s1 - 60) { $script:bad += 'mo-lai' }
}
# Một trang duy nhất không hiện: thường do máy chủ của trang đó đang lỗi -> chỉ cảnh báo. Từ hai trang: lỗi của Kii.
if ($script:hong.Count -gt 1) { $script:bad += $script:hong } elseif ($script:hong.Count) { Write-Host "TRANG|CANH-BAO|khong hien: $script:hong" }
if ($script:bad.Count) { Write-Host "KET-QUA|KHONG-HIEN|$($script:bad -join ', ')" } else { Write-Host 'KET-QUA|DAT' }
Stop-Process -Id $script:p.Id -Force
if ($script:bad.Count) { exit 1 }
exit 0
