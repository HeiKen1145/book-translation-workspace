Set-StrictMode -Version Latest

function Resolve-ExistingFile {
    param([string[]]$Candidates)
    foreach ($candidate in $Candidates) {
        if ([string]::IsNullOrWhiteSpace($candidate)) { continue }
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
    }
    return $null
}

function Resolve-BookRuntimeRoot {
    $candidates = @()
    if ($env:BOOK_CODEX_RUNTIME_ROOT) {
        $candidates += $env:BOOK_CODEX_RUNTIME_ROOT
    }
    $candidates += Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies'
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate -PathType Container) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
    }
    return $null
}

function Resolve-BookSoffice {
    $candidates = @()
    foreach ($name in @('BOOK_LIBREOFFICE_HOME', 'LIBREOFFICE_HOME')) {
        $value = [Environment]::GetEnvironmentVariable($name)
        if (-not [string]::IsNullOrWhiteSpace($value)) {
            if (Test-Path -LiteralPath $value -PathType Leaf) {
                $candidates += $value
            }
            else {
                $candidates += Join-Path $value 'soffice.exe'
                $candidates += Join-Path $value 'program\soffice.exe'
            }
        }
    }

    $command = Get-Command soffice.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command) { $candidates += $command.Source }
    $candidates += 'C:\Program Files\LibreOffice\program\soffice.exe'
    $candidates += 'C:\Program Files (x86)\LibreOffice\program\soffice.exe'
    $candidates += Join-Path $env:LOCALAPPDATA 'Programs\LibreOffice\program\soffice.exe'

    foreach ($key in @(
        'Registry::HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\soffice.exe',
        'Registry::HKEY_CURRENT_USER\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\soffice.exe'
    )) {
        try {
            $default = (Get-ItemProperty -LiteralPath $key -ErrorAction Stop).'(default)'
            if ($default) { $candidates += $default }
        }
        catch { }
    }

    return Resolve-ExistingFile -Candidates $candidates
}

function Resolve-BookDocxRenderer {
    if ($env:BOOK_DOCX_RENDERER -and (Test-Path -LiteralPath $env:BOOK_DOCX_RENDERER -PathType Leaf)) {
        return (Resolve-Path -LiteralPath $env:BOOK_DOCX_RENDERER).Path
    }
    $root = Join-Path $env:USERPROFILE '.codex\plugins\cache\openai-primary-runtime\documents'
    if (-not (Test-Path -LiteralPath $root -PathType Container)) { return $null }
    $candidates = Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending
    foreach ($candidate in $candidates) {
        $renderer = Join-Path $candidate.FullName 'skills\documents\render_docx.py'
        if (Test-Path -LiteralPath $renderer -PathType Leaf) { return $renderer }
    }
    return $null
}

function Get-BookToolchain {
    $runtime = Resolve-BookRuntimeRoot
    $python = if ($runtime) { Resolve-ExistingFile -Candidates @(Join-Path $runtime 'python\python.exe') } else { $null }
    $poppler = if ($runtime) { Join-Path $runtime 'native\poppler\Library\bin' } else { $null }
    $pdfinfo = if ($poppler) { Resolve-ExistingFile -Candidates @(Join-Path $poppler 'pdfinfo.exe') } else { $null }
    $pdftoppm = if ($poppler) { Resolve-ExistingFile -Candidates @(Join-Path $poppler 'pdftoppm.exe') } else { $null }
    $soffice = Resolve-BookSoffice
    $renderer = Resolve-BookDocxRenderer
    $fonts = [ordered]@{
        noto_serif_sc = [bool](Test-Path -LiteralPath 'C:\Windows\Fonts\NotoSerifSC-VF.ttf')
        noto_sans_sc = [bool](Test-Path -LiteralPath 'C:\Windows\Fonts\NotoSansSC-VF.ttf')
    }
    $issues = [System.Collections.Generic.List[string]]::new()
    if (-not $runtime) { $issues.Add('Codex bundled runtime root not found.') }
    if (-not $python) { $issues.Add('Bundled Python executable not found.') }
    if (-not $pdfinfo) { $issues.Add('Bundled pdfinfo.exe not found in native\poppler\Library\bin.') }
    if (-not $pdftoppm) { $issues.Add('Bundled pdftoppm.exe not found in native\poppler\Library\bin.') }
    if (-not $soffice) { $issues.Add('LibreOffice soffice.exe not found. Install TheDocumentFoundation.LibreOffice with winget.') }
    if (-not $renderer) { $issues.Add('Canonical documents render_docx.py not found.') }
    if (-not $fonts.noto_serif_sc) { $issues.Add('Noto Serif SC variable font not found.') }
    if (-not $fonts.noto_sans_sc) { $issues.Add('Noto Sans SC variable font not found.') }
    [pscustomobject]@{
        RuntimeRoot = $runtime
        Python = $python
        PopplerBin = $poppler
        PdfInfo = $pdfinfo
        PdfToPpm = $pdftoppm
        Soffice = $soffice
        Renderer = $renderer
        Fonts = $fonts
        Issues = @($issues)
        Passed = ($issues.Count -eq 0)
    }
}
