# Creates "Krishi-Soft.lnk" shortcuts that start the app with a double-click (no console window).
# Run again after moving the project folder:
#   powershell -ExecutionPolicy Bypass -File tools\create_shortcut.ps1            (project folder + Desktop)
#   powershell -ExecutionPolicy Bypass -File tools\create_shortcut.ps1 -NoDesktop (project folder only)
param([switch]$NoDesktop)

$root    = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root ".venv\Scripts\pythonw.exe"
$app     = Join-Path $root "app.py"
$icon    = Join-Path $root "resources\krishi_soft.ico"

if (-not (Test-Path $pythonw)) { throw "Not found: $pythonw  (create the .venv and install requirements.txt first)" }

$targets = @(Join-Path $root "Krishi-Soft.lnk")
if (-not $NoDesktop) { $targets += Join-Path ([Environment]::GetFolderPath("Desktop")) "Krishi-Soft.lnk" }

$shell = New-Object -ComObject WScript.Shell
foreach ($lnk in $targets) {
    $s = $shell.CreateShortcut($lnk)
    $s.TargetPath       = $pythonw
    $s.Arguments        = "`"$app`""
    $s.WorkingDirectory = $root
    $s.IconLocation     = "$icon,0"
    $s.Description      = "Krishi-Soft - Crop Cutting Experiments"
    $s.Save()
    Write-Output "Created $lnk"
}
