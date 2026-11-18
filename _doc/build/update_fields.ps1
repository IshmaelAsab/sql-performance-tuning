$p = "C:\Users\hp\Projects\sql-performance-tuning\_doc\SQL_Performance_Tuning_Solution_Plan.docx"
$pdf = $null
$w = New-Object -ComObject Word.Application
$w.Visible = $false; $w.DisplayAlerts = 0
try {
  $doc = $w.Documents.Open($p, $false, $false)
  foreach ($t in $doc.TablesOfContents) { $t.Update() }
  $doc.Fields.Update() | Out-Null
  $doc.Save()

  "pages: " + $doc.ComputeStatistics(2)
  $doc.Close($false)
} finally { $w.Quit() }
