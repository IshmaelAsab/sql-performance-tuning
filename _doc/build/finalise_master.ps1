# Opens the master document in Word, updates every field (contents, list of figures, list of tables,
# SEQ caption numbers), saves it, and exports a PDF with heading bookmarks.
#   powershell -ExecutionPolicy Bypass -File finalise_master.ps1 [-Docx <path>]   (default: the master documentation)
param([string]$Docx = (Join-Path $PSScriptRoot "..\SQL_Performance_Tuning_Master_Documentation.docx"))
$docx = (Resolve-Path $Docx).Path
$pdf  = [System.IO.Path]::ChangeExtension($docx, ".pdf")
$w = New-Object -ComObject Word.Application
$w.Visible = $false; $w.DisplayAlerts = 0
try {
  $doc = $w.Documents.Open($docx, $false, $false)
  $doc.Fields.Update() | Out-Null                      # SEQ numbers first
  foreach ($t in $doc.TablesOfContents) { $t.Update() } # contents
  foreach ($t in $doc.TablesOfFigures) { $t.Update() }  # list of figures, list of tables (TOC \c fields)
  $doc.Repaginate()
  foreach ($t in $doc.TablesOfContents) { $t.UpdatePageNumbers() }
  foreach ($t in $doc.TablesOfFigures) { $t.UpdatePageNumbers() }
  "lists: contents " + $doc.TablesOfContents.Count + ", figures/tables " + $doc.TablesOfFigures.Count
  $doc.Save()
  # 17 = wdExportFormatPDF; 0 = optimise for print; 1 = create bookmarks from headings
  $doc.ExportAsFixedFormat($pdf, 17, $false, 0, 0, 1, 1, 0, $true, $true, 1, $true, $true, $false)
  "pages: " + $doc.ComputeStatistics(2)
  "figures: " + ($doc.Fields | Where-Object { $_.Code.Text -match 'SEQ Figure' }).Count
  "tables: " + ($doc.Fields | Where-Object { $_.Code.Text -match 'SEQ Table' }).Count
  $doc.Close($false)
} finally { $w.Quit() }
Get-Item $docx, $pdf | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize
