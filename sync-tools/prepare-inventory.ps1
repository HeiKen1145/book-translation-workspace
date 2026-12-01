param()
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $root
try {
    $paths = @(git -c core.quotepath=false ls-files --cached --others --exclude-standard | Sort-Object -Unique)
    if ($LASTEXITCODE -ne 0) { throw 'Cannot enumerate project files with Git.' }
    $paths = @($paths | Where-Object { $_ -notlike 'sync-audit/*' })
    $records = @(
        foreach ($path in $paths) {
            $file = Get-Item -LiteralPath $path
            if ($file.Length -ge 95MB) { throw "File requires a large-file decision: $path" }
            [pscustomobject]@{
                Path = $path
                Bytes = $file.Length
                SHA256 = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
            }
        }
    )
    $ignored = @(git -c core.quotepath=false ls-files --others --ignored --exclude-standard)
    if ($LASTEXITCODE -ne 0) { throw 'Cannot enumerate exclusions with Git.' }
    $excluded = @(
        foreach ($path in $ignored) {
            if ($path -like '.github-sync-local/*') { continue }
            $file = Get-Item -LiteralPath $path
            [pscustomobject]@{ Path = $path; Bytes = $file.Length }
        }
    )
    $auditDir = Join-Path $root 'sync-audit'
    New-Item -ItemType Directory -Path $auditDir -Force | Out-Null
    $records | Export-Csv -LiteralPath (Join-Path $auditDir 'included-files.csv') -NoTypeInformation -Encoding utf8
    $excluded | Export-Csv -LiteralPath (Join-Path $auditDir 'excluded-files.csv') -NoTypeInformation -Encoding utf8
    $summary = [ordered]@{
        InventoryVersion = 1
        Scope = 'Translation project; private GitHub repository only'
        IncludedFiles = $records.Count
        IncludedBytes = ($records | Measure-Object Bytes -Sum).Sum
        ExcludedFiles = $excluded.Count
        ExcludedBytes = ($excluded | Measure-Object Bytes -Sum).Sum
        LargestIncludedBytes = ($records | Measure-Object Bytes -Maximum).Maximum
        HashAlgorithm = 'SHA-256 of local file bytes before Git text normalization'
        ManifestSelfExclusion = 'sync-audit/* is generated inventory and is omitted from its own hashes; these reports are committed separately'
        PublicationQA = 'Not performed again by this synchronization task'
        RemoteUpload = 'Pre-push inventory snapshot; consult INITIAL-UPLOAD.md and the latest local verified-result.json for completed upload verification'
    }
    $summary | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $auditDir 'summary.json') -Encoding utf8
    $summary | ConvertTo-Json
} finally {
    Pop-Location
}
