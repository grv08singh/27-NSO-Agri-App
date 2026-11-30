# Creates "Krishi-Soft.lnk" shortcuts (leaf icon) that run Krishi-Soft.cmd: on a new PC or after the folder moved
# it first sets everything up (Python, environment, packages - tools\launch.ps1), otherwise it just starts the app.
# The project-folder shortcut is refreshed by the launcher itself; use this for a Desktop shortcut:
#   powershell -ExecutionPolicy Bypass -File tools\create_shortcut.ps1            (project folder + Desktop)
#   powershell -ExecutionPolicy Bypass -File tools\create_shortcut.ps1 -NoDesktop (project folder only)
param([switch]$NoDesktop)

$root = Split-Path -Parent $PSScriptRoot
$cmd  = Join-Path $root "Krishi-Soft.cmd"
$icon = Join-Path $root "resources\krishi_soft.ico"

$targets = @(Join-Path $root "Krishi-Soft.lnk")
if (-not $NoDesktop) { $targets += Join-Path ([Environment]::GetFolderPath("Desktop")) "Krishi-Soft.lnk" }

$shell = New-Object -ComObject WScript.Shell
foreach ($lnk in $targets) {
    $s = $shell.CreateShortcut($lnk)
    $s.TargetPath       = $cmd
    $s.WorkingDirectory = $root
    $s.IconLocation     = "$icon,0"
    $s.WindowStyle      = 7                     # minimised console (it only has text while setting up)
    $s.Description      = "Krishi-Soft - Crop Cutting Experiments"
    $s.Save()
    Write-Output "Created $lnk"
}
