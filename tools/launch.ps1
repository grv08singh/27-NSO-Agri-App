# Krishi-Soft launcher: makes the app run from any folder on any Windows PC, then starts it.
# Started by Krishi-Soft.cmd (double-click). Steps, only when needed:
#   1. a usable Python (3.11+ with tkinter, a real installation - not a virtual environment): one already on the
#      PC, else Python is downloaded from python.org and installed for this Windows user only (no administrator
#      rights, nothing added to PATH);
#   2. the app's environment, kept OUTSIDE the project folder in a short path:
#         %LOCALAPPDATA%\KrishiSoft\env-<id of the project folder>
#      (short: package files never pass Windows' 260-character path limit, however deep the project folder is;
#      outside: a copied or pulled project never carries a broken environment). Created again when it is
#      missing, broken, made for another folder / PC, or when requirements.txt changed;
#   3. the packages of requirements.txt installed into it;
#   4. the shortcut Krishi-Soft.lnk in the project folder refreshed (icon; it runs Krishi-Soft.cmd);
#   then the app is started without a console window (pythonw app.py).
# A log of every set-up is kept in logs\launcher.log.
param([switch]$SetupOnly)

$ErrorActionPreference = "Stop"
$PythonVersion = "3.13.9"                       # installed when the PC has no usable Python
$MinVersion    = [version]"3.11"
$Root   = Split-Path -Parent $PSScriptRoot
$Req    = Join-Path $Root "requirements.txt"
$Logs   = Join-Path $Root "logs"
$sha    = [Security.Cryptography.SHA256]::Create()
$Id     = (-join ($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($Root.ToLowerInvariant())) |
                   ForEach-Object { $_.ToString("x2") })).Substring(0, 10)
$Home_  = Join-Path $env:LOCALAPPDATA "KrishiSoft"
$EnvDir    = Join-Path $Home_ "env-$Id"
$EnvPy  = Join-Path $EnvDir "Scripts\python.exe"
$EnvPyw = Join-Path $EnvDir "Scripts\pythonw.exe"
$Marker = Join-Path $EnvDir "krishi_setup.txt"
# a real Python installation (not itself a virtual environment) with a working tkinter
$Check  = "import sys, tkinter; tkinter.Tcl(); import venv; print('%d.%d.%d' % sys.version_info[:3]); sys.exit(0 if sys.prefix == sys.base_prefix else 3)"
$AppCheck = "import tkinter; tkinter.Tcl(); import pandas, openpyxl, pyodbc, lxml"

function Say($text) { Write-Host "  $text" }

function Get-SetupKey {
    # what the environment was built for: this folder, this PC, these requirements
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $Req).Hash
    "folder=$Root`npc=$env:COMPUTERNAME`nrequirements=$hash"
}

function Test-Ready {
    if (-not (Test-Path -LiteralPath $EnvPyw) -or -not (Test-Path -LiteralPath $Marker)) { return $false }
    if ((Get-Content -LiteralPath $Marker -Raw).Trim() -ne (Get-SetupKey).Trim()) { return $false }
    & $EnvPy -c $AppCheck 2>$null | Out-Null
    return ($LASTEXITCODE -eq 0)
}

function Test-Python([string]$exe, [string[]]$pre) {
    # version text when $exe (+ $pre arguments) is an installed Python >= $MinVersion with a working tkinter
    # (virtual environments are skipped), else $null
    try {
        $out = & $exe @pre -c $Check 2>$null
        if ($LASTEXITCODE -eq 0 -and $out -and ([version]($out | Select-Object -Last 1)) -ge $MinVersion) {
            return ($out | Select-Object -Last 1)
        }
    } catch { }
    return $null
}

function Find-Python {
    $cands = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($v in "3.13", "3.12", "3.11") { $cands += , @("py", @("-$v")) }
    }
    foreach ($name in "python", "python3") {
        foreach ($c in @(Get-Command $name -All -ErrorAction SilentlyContinue)) {
            $p = $c.Source
            if ($p -and $p -notlike "*\WindowsApps\*") { $cands += , @($p, @()) }
        }
    }
    foreach ($base in "$env:LOCALAPPDATA\Programs\Python", "$env:ProgramFiles\Python", "${env:ProgramFiles(x86)}\Python") {
        $dirs = @(Get-ChildItem -Path "$base*" -Directory -ErrorAction SilentlyContinue) +
                @(Get-ChildItem -Path $base -Directory -ErrorAction SilentlyContinue)
        foreach ($d in ($dirs | Sort-Object Name -Descending)) {
            $p = Join-Path $d.FullName "python.exe"
            if (Test-Path -LiteralPath $p) { $cands += , @($p, @()) }
        }
    }
    foreach ($c in $cands) {
        $v = Test-Python $c[0] $c[1]
        if ($v) { return @{ exe = $c[0]; pre = $c[1]; version = $v } }
    }
    return $null
}

function Install-Python {
    $arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "arm64" } else { "amd64" }
    $file = "python-$PythonVersion-$arch.exe"
    $url  = "https://www.python.org/ftp/python/$PythonVersion/$file"
    $exe  = Join-Path $env:TEMP $file
    $target = Join-Path $env:LOCALAPPDATA ("Programs\Python\Python" + ($PythonVersion -replace '^(\d+)\.(\d+).*', '$1$2'))
    Say "No suitable Python found - downloading Python $PythonVersion from python.org ..."
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $ProgressPreference = "SilentlyContinue"
    Invoke-WebRequest -Uri $url -OutFile $exe -UseBasicParsing
    Say "Installing Python $PythonVersion for this Windows user (no administrator rights needed) ..."
    $instArgs = @("/quiet", "InstallAllUsers=0", "PrependPath=0", "Include_launcher=0", "Include_test=0",
                  "Include_doc=0", "Include_tcltk=1", "Include_pip=1", "Shortcuts=0", "TargetDir=`"$target`"")
    $p = Start-Process -FilePath $exe -ArgumentList $instArgs -Wait -PassThru
    Remove-Item -LiteralPath $exe -ErrorAction SilentlyContinue
    if ($p.ExitCode -ne 0) { throw "The Python installer stopped with code $($p.ExitCode)." }
    $py = Join-Path $target "python.exe"
    $v = Test-Python $py @()
    if (-not $v) { throw "Python was installed in $target but does not start." }
    return @{ exe = $py; pre = @(); version = $v }
}

function Remove-Tree([string]$path) {
    # deep package folders can pass Windows' 260-character limit: rd with the \\?\ long-path prefix copes
    if (Test-Path -LiteralPath $path) { cmd.exe /c "rd /s /q `"\\?\$path`"" 2>$null | Out-Null }
}

function New-Env($py) {
    New-Item -ItemType Directory -Force -Path $Home_ | Out-Null
    $old = "$EnvDir.old"
    Remove-Tree $old
    if (Test-Path -LiteralPath $EnvDir) {
        Say "Removing the old environment ..."
        try { Rename-Item -LiteralPath $EnvDir -NewName (Split-Path -Leaf $old) }    # never left half-deleted
        catch { throw "The old environment is in use - close Krishi-Soft and start again." }
        Remove-Tree $old
    }
    Say "Creating the environment with Python $($py.version): $EnvDir"
    & $py.exe @($py.pre) -m venv $EnvDir
    if ($LASTEXITCODE -ne 0) { throw "Could not create the environment." }
    & $EnvPy -m pip --version 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) {
        & $EnvPy -m ensurepip --upgrade
        if ($LASTEXITCODE -ne 0) { throw "pip is not available in the environment." }
    }
    Say "Installing the packages of requirements.txt (pandas, openpyxl, pyodbc, lxml, pytest) ..."
    & $EnvPy -m pip install --disable-pip-version-check --no-input -r $Req
    if ($LASTEXITCODE -ne 0) { throw "Installing the packages failed (see the lines above; internet connection?)." }
    & $EnvPy -c $AppCheck
    if ($LASTEXITCODE -ne 0) { throw "The packages were installed but the app's libraries do not load." }
    Set-Content -LiteralPath $Marker -Value (Get-SetupKey) -Encoding UTF8
}

function Update-Shortcut {
    try {
        $shell = New-Object -ComObject WScript.Shell
        $s = $shell.CreateShortcut((Join-Path $Root "Krishi-Soft.lnk"))
        $s.TargetPath       = Join-Path $Root "Krishi-Soft.cmd"
        $s.WorkingDirectory = $Root
        $s.IconLocation     = (Join-Path $Root "resources\krishi_soft.ico") + ",0"
        $s.WindowStyle      = 7                         # minimised: the console only shows while setting up
        $s.Description      = "Krishi-Soft - Crop Cutting Experiments"
        $s.Save()
    } catch { }
}

# ---------------------------------------------------------------- main
if (-not (Test-Ready)) {
    New-Item -ItemType Directory -Force -Path $Logs | Out-Null
    Start-Transcript -Path (Join-Path $Logs "launcher.log") -Append | Out-Null
    try {
        Write-Host ""
        Write-Host "  Krishi-Soft - setting up on this PC (first start, moved folder or new requirements)"
        Write-Host "  Folder: $Root"
        Write-Host ""
        $py = Find-Python
        if ($py) { Say "Using Python $($py.version): $($py.exe) $($py.pre -join ' ')" }
        else { $py = Install-Python }
        New-Env $py
        Update-Shortcut
        Say "Set-up complete."
    } catch {
        Write-Host ""
        Write-Host "  Set-up failed: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host "  Details: logs\launcher.log. Check the internet connection and start Krishi-Soft again."
        Stop-Transcript | Out-Null
        Read-Host "  Press Enter to close"
        exit 1
    }
    Stop-Transcript | Out-Null
}
if (-not $SetupOnly) {
    Start-Process -FilePath $EnvPyw -ArgumentList "`"$(Join-Path $Root 'app.py')`"" -WorkingDirectory $Root
}
