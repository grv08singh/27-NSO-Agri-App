# Print every visible sheet of a workbook to PDF with Excel (opened read only), then each PDF to PNG pages, to compare
# a workbook the app made with the office's printout page by page. Needs Microsoft Excel.
# usage: powershell -ExecutionPolicy Bypass -File tools/excel_pages.ps1 <workbook.xlsx> <outdir>
#   -> <outdir>\<sheet>.pdf and <outdir>\png_<sheet>\p001.png ...
param([string]$Book, [string]$Out)
$Book = (Resolve-Path $Book).Path
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path
$xl = New-Object -ComObject Excel.Application
$xl.Visible = $false
$xl.DisplayAlerts = $false
try {
    $wb = $xl.Workbooks.Open($Book, 0, $true)
    foreach ($ws in $wb.Worksheets) {
        if ($ws.Visible -ne -1) { continue }
        $pdf = Join-Path $Out ($ws.Name + ".pdf")
        $ws.ExportAsFixedFormat(0, $pdf)
        $pages = & powershell -NoProfile -ExecutionPolicy Bypass -File "$PSScriptRoot\pdf2png.ps1" $pdf (Join-Path $Out ("png_" + $ws.Name)) 1 0 1400
        "$($ws.Name): $($pages[0])"
    }
    $wb.Close($false)
} finally {
    $xl.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($xl) | Out-Null
}
