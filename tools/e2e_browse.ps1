# Duyệt web như người dùng thật: mở Kii KHÔNG kèm địa chỉ, gõ địa chỉ, bấm chuột vào trang.
# Kii tắt giữa chừng -> in ngăn xếp lỗi (crash dump) và trả mã lỗi 1.
param([Parameter(Mandatory)][string]$Exe, [string]$Out = 'e2e', [string]$Symbols = '')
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
  Write-Host "SONG|$step|title=$($script:p.MainWindowTitle)|ram=$([int]($script:p.WorkingSet64/1MB))MB"
  return $true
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
# Bấm vào các ô / tin ở trang chủ, rồi bấm trong trang vừa mở.
$points = @(@(0.35,0.55), @(0.5,0.55), @(0.35,0.8), @(0.5,0.8))
foreach ($q in $points) {
  Click $q[0] $q[1]; Start-Sleep -Seconds 12
  Shot "bam-trang-chu-$($q[0])-$($q[1])"
  if (-not (Alive "bam-trang-chu $($q -join ',')")) { exit 1 }
}
$sites = 'https://vnexpress.net','https://www.google.com','https://www.youtube.com','https://tuoitre.vn','https://www.facebook.com','https://github.com','https://shopee.vn'
foreach ($u in $sites) {
  $h = ([uri]$u).Host
  Set-Clipboard $u
  [System.Windows.Forms.SendKeys]::SendWait('^l'); Start-Sleep -Milliseconds 600
  [System.Windows.Forms.SendKeys]::SendWait('^a^v'); Start-Sleep -Milliseconds 600
  [System.Windows.Forms.SendKeys]::SendWait('{ENTER}'); Start-Sleep -Seconds 14
  Shot $h
  if (-not (Alive "mo $h")) { exit 1 }
  Click 0.4 0.55; Start-Sleep -Seconds 9
  Shot "$h-bam"
  if (-not (Alive "bam trong $h")) { exit 1 }
}
Write-Host 'KET-QUA|DAT'
Stop-Process -Id $p.Id -Force
