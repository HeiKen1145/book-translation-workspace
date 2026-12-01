param()
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$manifestPath = Join-Path $root 'MANIFEST-SHA256.csv'
if (-not (Test-Path -LiteralPath $manifestPath)) { throw "Missing manifest: $manifestPath" }
$rows = Import-Csv -LiteralPath $manifestPath
$errors = New-Object System.Collections.Generic.List[string]
$listed = @{}
foreach ($row in $rows) {
    $rel = $row.relative_path
    $listed[$rel.ToLowerInvariant()] = $true
    $path = Join-Path $root $rel
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        $errors.Add("MISSING: $rel")
        continue
    }
    $item = Get-Item -LiteralPath $path
    if ([int64]$row.bytes -ne $item.Length) { $errors.Add("SIZE: $rel") }
    $hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($hash -ne $row.sha256.ToLowerInvariant()) { $errors.Add("HASH: $rel") }
}
$ignored = @('manifest-sha256.csv','verification-report.txt')
$unexpected = Get-ChildItem -LiteralPath $root -Recurse -Force -File | ForEach-Object {
    $rel = $_.FullName.Substring($root.Length + 1)
    if ($ignored -notcontains $rel.ToLowerInvariant() -and -not $listed.ContainsKey($rel.ToLowerInvariant())) { $rel }
}
foreach ($rel in $unexpected) { $errors.Add("UNLISTED: $rel") }
if ($errors.Count -gt 0) {
    $errors | ForEach-Object { Write-Error $_ }
    exit 1
}
Write-Output ("PASS: {0} files match MANIFEST-SHA256.csv" -f $rows.Count)
