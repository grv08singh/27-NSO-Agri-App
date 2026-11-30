# Export forms, reports and VBA modules of an Access file (a COPY) as text with SaveAsText. Macros/VBA are not run
# (AutomationSecurity = force disable). usage: powershell -ExecutionPolicy Bypass -File tools/access_export.ps1 <db COPY> <outdir>
param([string]$Db, [string]$Out)
$Db = (Resolve-Path $Db).Path
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path
$acc = New-Object -ComObject Access.Application
try {
    $acc.AutomationSecurity = 3
    $acc.Visible = $false
    $acc.OpenCurrentDatabase($Db, $false)
    $p = $acc.CurrentProject
    foreach ($f in $p.AllForms) { $acc.SaveAsText(2, $f.Name, (Join-Path $Out ("form_" + $f.Name + ".txt"))) }
    foreach ($r in $p.AllReports) { $acc.SaveAsText(3, $r.Name, (Join-Path $Out ("report_" + $r.Name + ".txt"))) }
    foreach ($m in $p.AllModules) { $acc.SaveAsText(5, $m.Name, (Join-Path $Out ("module_" + $m.Name + ".txt"))) }
    foreach ($m in $p.AllMacros) { $acc.SaveAsText(4, $m.Name, (Join-Path $Out ("macro_" + $m.Name + ".txt"))) }
    $acc.CloseCurrentDatabase()
} finally { $acc.Quit() }
Get-ChildItem $Out | Select-Object -ExpandProperty Name
