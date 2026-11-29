"""Microsoft Office from Python without extra packages: Excel is driven through PowerShell COM (Windows only).

excel_to_pdf(xlsx, pdf)   every sheet of the workbook, first to last, into one PDF — each sheet with its own
                          print set-up (paper, orientation, scaling, print area), as Excel's "Save as PDF".
"""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
try { $xl = New-Object -ComObject Excel.Application }
catch { [Console]::Error.WriteLine('NO_EXCEL'); exit 3 }
try {
  $xl.Visible = $false; $xl.DisplayAlerts = $false; $xl.AskToUpdateLinks = $false
  $wb = $xl.Workbooks.Open($env:KS_XLSX, 0, $true)
  try { $wb.ExportAsFixedFormat(0, $env:KS_PDF, 0, $true, $false) }   # xlTypePDF, standard quality, print areas
  finally { $wb.Close($false) }
} finally {
  $xl.Quit()
  [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($xl)
}
"""


def excel_to_pdf(xlsx: Path, pdf: Path, timeout: int = 300) -> Path:
    """Save all sheets of `xlsx` (in workbook order) as one PDF `pdf`; written to a temp file and moved into place."""
    xlsx, pdf = Path(xlsx).resolve(), Path(pdf).resolve()
    if not xlsx.exists():
        raise FileNotFoundError(f"{xlsx.name} not found")
    fd, tmp = tempfile.mkstemp(suffix=".pdf", dir=pdf.parent)
    os.close(fd)
    os.remove(tmp)                                   # Excel creates the file itself
    env = {**os.environ, "KS_XLSX": str(xlsx), "KS_PDF": tmp}
    try:
        run = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                              "-Command", _SCRIPT], env=env, capture_output=True, text=True, timeout=timeout,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if run.returncode == 3 or "NO_EXCEL" in run.stderr:
            raise RuntimeError("Microsoft Excel is needed to make the PDF and could not be started")
        if run.returncode != 0 or not os.path.exists(tmp):
            msg = (run.stderr or run.stdout).strip().splitlines()
            raise RuntimeError("Excel could not save the PDF" + (f": {msg[-1]}" if msg else ""))
        try:
            os.replace(tmp, pdf)
        except PermissionError as e:
            raise PermissionError(f"{pdf.name} is open in another program (PDF viewer?) — close it and try again") from e
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return pdf
