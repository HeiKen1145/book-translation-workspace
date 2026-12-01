param([switch]$Json)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'book_toolchain_common.ps1')

$toolchain = Get-BookToolchain
$packages = $null
$pythonError = $null
if ($toolchain.Python) {
    try {
        $probeScript = Join-Path $PSScriptRoot 'check_python_packages.py'
        $packages = (& $toolchain.Python $probeScript | ConvertFrom-Json)
    }
    catch {
        $pythonError = $_.Exception.Message
    }
}

$tempWritable = $false
$tempError = $null
$probe = Join-Path ([IO.Path]::GetTempPath()) ('book-toolchain-' + [guid]::NewGuid().ToString('N'))
try {
    New-Item -ItemType Directory -Path $probe -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $probe 'probe.txt') -Value 'ok' -Encoding ascii
    $tempWritable = $true
}
catch {
    $tempError = $_.Exception.Message
}
finally {
    if (Test-Path -LiteralPath $probe) { Remove-Item -LiteralPath $probe -Recurse -Force }
}

$issues = [System.Collections.Generic.List[string]]::new()
foreach ($issue in $toolchain.Issues) { $issues.Add($issue) }
if ($pythonError) { $issues.Add("Bundled Python package check failed: $pythonError") }
if (-not $tempWritable) { $issues.Add("Temporary directory is not writable: $tempError") }

$loVersion = if ($toolchain.Soffice) { (Get-Item -LiteralPath $toolchain.Soffice).VersionInfo.ProductVersion } else { $null }
$popplerVersion = $null
if ($toolchain.PdfInfo) {
    $priorErrorAction = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $versionLines = @(& $toolchain.PdfInfo -v 2>&1) | ForEach-Object { $_.ToString() }
        $popplerVersion = ($versionLines | Where-Object { $_ -match '^pdfinfo version ' } | Select-Object -First 1)
    }
    finally {
        $ErrorActionPreference = $priorErrorAction
    }
}

$report = [ordered]@{
    passed = ($issues.Count -eq 0)
    bundled_python = [ordered]@{ path = $toolchain.Python; packages = $packages }
    libreoffice = [ordered]@{ path = $toolchain.Soffice; version = $loVersion }
    poppler = [ordered]@{
        bin = $toolchain.PopplerBin
        pdfinfo = $toolchain.PdfInfo
        pdftoppm = $toolchain.PdfToPpm
        version = $popplerVersion
    }
    renderer = $toolchain.Renderer
    fonts = $toolchain.Fonts
    temp_writable = $tempWritable
    issues = @($issues)
}

if ($Json) {
    $report | ConvertTo-Json -Depth 8
}
else {
    $report | Format-List
}
if (-not $report.passed) { exit 1 }
