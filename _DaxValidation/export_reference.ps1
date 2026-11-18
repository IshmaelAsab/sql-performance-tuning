<#
  Runs every reference\queries\*.dax against the open Power BI Desktop model (read-only DAX queries) and
  writes reference\results\<case>.json plus reference\_manifest.csv (rows, bytes, SHA-256).
  Values are written as invariant-culture strings with their .NET type so that no precision is lost:
  doubles in round-trip format, decimals (fixed decimal) exactly, dates as ISO, BLANK as null.
  Requires Power BI Desktop to be open on PBIReport.pbip and the ADOMD client that ships with DAX Studio.
  Run:  powershell -ExecutionPolicy Bypass -File export_reference.ps1
#>
param(
    [string]$AdomdDir = "C:/Program Files/DAX Studio/bin",
    [int]$Port = 0
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Add-Type -Path "$AdomdDir/Microsoft.AnalysisServices.AdomdClient.dll"
if ($Port -eq 0) {
    $p = Get-Process msmdsrv -ErrorAction Stop | Select-Object -First 1
    $Port = (Get-NetTCPConnection -OwningProcess $p.Id -State Listen | Where-Object { $_.LocalAddress -in '127.0.0.1', '::1', '0.0.0.0' } | Select-Object -First 1).LocalPort
}
$inv = [System.Globalization.CultureInfo]::InvariantCulture
$conn = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$Port")
$conn.Open()
$outDir = Join-Path $here "reference\results"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$manifest = @()
foreach ($q in Get-ChildItem (Join-Path $here "reference\queries") -Filter *.dax | Sort-Object Name) {
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $cmd = $conn.CreateCommand(); $cmd.CommandText = [System.IO.File]::ReadAllText($q.FullName); $cmd.CommandTimeout = 1800
    $r = $cmd.ExecuteReader()
    $cols = @(); for ($i = 0; $i -lt $r.FieldCount; $i++) { $cols += $r.GetName($i) }
    $types = New-Object string[] $r.FieldCount
    $rows = New-Object System.Collections.Generic.List[object]
    while ($r.Read()) {
        $row = New-Object object[] $r.FieldCount
        for ($i = 0; $i -lt $r.FieldCount; $i++) {
            $v = $r.GetValue($i)
            if ($null -eq $v -or $v -is [System.DBNull]) { $row[$i] = $null; continue }
            if ($v -is [double]) { $types[$i] = "double"; $row[$i] = $v.ToString("R", $inv) }
            elseif ($v -is [decimal]) { $types[$i] = "decimal"; $row[$i] = $v.ToString($inv) }
            elseif ($v -is [datetime]) { $types[$i] = "datetime"; $row[$i] = $v.ToString("yyyy-MM-ddTHH:mm:ss", $inv) }
            elseif ($v -is [string]) { $types[$i] = "string"; $row[$i] = $v }
            elseif ($v -is [bool]) { $types[$i] = "boolean"; $row[$i] = $v.ToString().ToLower() }
            else { $types[$i] = "int64"; $row[$i] = ([int64]$v).ToString($inv) }
        }
        $rows.Add($row)
    }
    $r.Close()
    # JSON written by hand so that every row is an array and every value a string or null
    $bs = [string][char]92
    $enc = { param($x) if ($null -eq $x) { "null" } else { '"' + ($x.ToString().Replace($bs, $bs + $bs).Replace('"', $bs + '"').Replace("`n", $bs + 'n').Replace("`r", $bs + 'r').Replace("`t", $bs + 't')) + '"' } }
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.Append('{"case":' + (& $enc $q.BaseName) + ',"columns":[' + (($cols | ForEach-Object { & $enc $_ }) -join ',') + '],"types":[' + (($types | ForEach-Object { & $enc $_ }) -join ',') + '],"rows":[')
    $first = $true
    foreach ($row in $rows) {
        if (-not $first) { [void]$sb.Append(',') }; $first = $false
        [void]$sb.Append('[' + (($row | ForEach-Object { & $enc $_ }) -join ',') + ']')
    }
    [void]$sb.Append(']}')
    $file = Join-Path $outDir ($q.BaseName + ".json")
    [System.IO.File]::WriteAllText($file, $sb.ToString(), (New-Object System.Text.UTF8Encoding($false)))
    $manifest += [pscustomobject]@{ case = $q.BaseName; file = "results/$($q.BaseName).json"; rows = $rows.Count; columns = $cols.Count; bytes = (Get-Item $file).Length; sha256 = (Get-FileHash $file -Algorithm SHA256).Hash; seconds = [math]::Round($sw.Elapsed.TotalSeconds, 1); exported_utc = (Get-Date).ToUniversalTime().ToString("s") }
    Write-Host ("{0}: {1} rows in {2:N1}s" -f $q.BaseName, $rows.Count, $sw.Elapsed.TotalSeconds)
}
$conn.Close()
$manifest | Export-Csv (Join-Path $here "reference\_manifest.csv") -NoTypeInformation -Encoding UTF8
