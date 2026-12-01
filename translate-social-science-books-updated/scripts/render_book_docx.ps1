param(
    [Parameter(Mandatory = $true)][string]$InputPath,
    [Parameter(Mandatory = $true)][string]$OutputDir,
    [switch]$EmitPdf,
    [switch]$VerboseRender
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'book_toolchain_common.ps1')

$resolvedInput = (Resolve-Path -LiteralPath $InputPath).Path
$toolchain = Get-BookToolchain
if (-not $toolchain.Passed) {
    throw ('Book rendering toolchain is not ready: ' + ($toolchain.Issues -join ' '))
}

New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
$resolvedOutput = (Resolve-Path -LiteralPath $OutputDir).Path
$oldPath = $env:PATH
$temporaryRoot = $null
try {
    $loBin = Split-Path -Parent $toolchain.Soffice
    $env:PATH = "$loBin;$($toolchain.PopplerBin);$oldPath"

    # Remove only prior artifacts owned by this render target so a failed run
    # cannot be mistaken for a successful one.
    Get-ChildItem -LiteralPath $resolvedOutput -Filter 'page-*.png' -File -ErrorAction SilentlyContinue |
        ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force }
    $emittedPdf = Join-Path $resolvedOutput (([IO.Path]::GetFileNameWithoutExtension($resolvedInput)) + '.pdf')
    if ($EmitPdf -and (Test-Path -LiteralPath $emittedPdf -PathType Leaf)) {
        Remove-Item -LiteralPath $emittedPdf -Force
    }

    if ($env:OS -eq 'Windows_NT') {
        # The canonical renderer currently constructs file://C:\... for the
        # isolated LibreOffice profile. LibreOffice on Windows parses that as
        # a malformed bootstrap location and reports bootstrap.ini as damaged.
        # Build a standards-compliant file:///C:/... URI here instead, while
        # preserving the canonical LibreOffice + Poppler rendering workflow.
        $temporaryRoot = Join-Path ([IO.Path]::GetTempPath()) ('book-docx-render-' + [guid]::NewGuid().ToString('N'))
        $profileDir = Join-Path $temporaryRoot 'lo-profile'
        $conversionDir = Join-Path $temporaryRoot 'pdf'
        New-Item -ItemType Directory -Path $profileDir,$conversionDir -Force | Out-Null
        $profilePath = (Resolve-Path -LiteralPath $profileDir).Path
        $profileUri = ([System.Uri]::new($profilePath)).AbsoluteUri

        $loArguments = @(
            "-env:UserInstallation=$profileUri",
            '--headless', '--invisible', '--nologo', '--nodefault',
            '--nofirststartwizard', '--norestore',
            '--convert-to', 'pdf', '--outdir', $conversionDir, $resolvedInput
        )
        if ($VerboseRender) {
            Write-Host ('LibreOffice profile: ' + $profileUri)
            Write-Host ('LibreOffice input: ' + $resolvedInput)
        }
        $loLauncher = [IO.Path]::ChangeExtension($toolchain.Soffice, '.com')
        if (-not (Test-Path -LiteralPath $loLauncher -PathType Leaf)) {
            $loLauncher = $toolchain.Soffice
        }
        $global:LASTEXITCODE = 0
        $savedErrorActionPreference = $ErrorActionPreference
        try {
            # LibreOffice 26.2 may emit a harmless Python-prefix warning on
            # stderr even when conversion succeeds. Judge native execution by
            # its exit code and output artifact rather than PowerShell's
            # NativeCommandError wrapping.
            $ErrorActionPreference = 'Continue'
            $loOutput = @(& $loLauncher @loArguments 2>&1)
            $loExit = $LASTEXITCODE
        }
        finally {
            $ErrorActionPreference = $savedErrorActionPreference
        }
        if ($VerboseRender -and $loOutput.Count -gt 0) {
            $loOutput | ForEach-Object { Write-Host ([string]$_) }
        }
        if ($loExit -ne 0) {
            throw ('LibreOffice conversion failed with exit code {0}: {1}' -f $loExit, (($loOutput | ForEach-Object { [string]$_ }) -join ' '))
        }

        $convertedPdf = Join-Path $conversionDir (([IO.Path]::GetFileNameWithoutExtension($resolvedInput)) + '.pdf')
        if (-not (Test-Path -LiteralPath $convertedPdf -PathType Leaf) -or (Get-Item -LiteralPath $convertedPdf).Length -eq 0) {
            throw 'LibreOffice exited successfully but did not produce a non-empty PDF.'
        }
        if ($EmitPdf) {
            Copy-Item -LiteralPath $convertedPdf -Destination $emittedPdf -Force
        }

        $pagePrefix = Join-Path $resolvedOutput 'page'
        try {
            $ErrorActionPreference = 'Continue'
            $ppmOutput = @(& $toolchain.PdfToPpm -png -r 180 $convertedPdf $pagePrefix 2>&1)
            $ppmExit = $LASTEXITCODE
        }
        finally {
            $ErrorActionPreference = $savedErrorActionPreference
        }
        if ($VerboseRender -and $ppmOutput.Count -gt 0) {
            $ppmOutput | ForEach-Object { Write-Host ([string]$_) }
        }
        if ($ppmExit -ne 0) {
            throw ('pdftoppm failed with exit code {0}: {1}' -f $ppmExit, (($ppmOutput | ForEach-Object { [string]$_ }) -join ' '))
        }

        $renderedPages = @(Get-ChildItem -LiteralPath $resolvedOutput -Filter 'page-*.png' -File |
            Sort-Object { [int]([regex]::Match($_.BaseName, '(\d+)$').Groups[1].Value) })
        for ($index = 0; $index -lt $renderedPages.Count; $index++) {
            $desired = Join-Path $resolvedOutput ('page-{0}.png' -f ($index + 1))
            if ($renderedPages[$index].FullName -ne $desired) {
                Move-Item -LiteralPath $renderedPages[$index].FullName -Destination $desired -Force
            }
        }
    }
    else {
        $arguments = @($toolchain.Renderer, $resolvedInput, '--output_dir', $resolvedOutput)
        if ($EmitPdf) { $arguments += '--emit_pdf' }
        if ($VerboseRender) { $arguments += '--verbose' }
        & $toolchain.Python @arguments
        if ($LASTEXITCODE -ne 0) { throw "render_docx.py failed with exit code $LASTEXITCODE" }
    }
}
finally {
    $env:PATH = $oldPath
    if ($temporaryRoot -and (Test-Path -LiteralPath $temporaryRoot -PathType Container)) {
        Remove-Item -LiteralPath $temporaryRoot -Recurse -Force
    }
}

$pages = @(Get-ChildItem -LiteralPath $resolvedOutput -Filter 'page-*.png' | Sort-Object Name)
if ($pages.Count -eq 0) { throw 'Renderer completed without producing page PNGs.' }
[pscustomobject]@{
    input = $resolvedInput
    output_dir = $resolvedOutput
    pages = $pages.Count
    emitted_pdf = if ($EmitPdf) { $emittedPdf } else { $null }
}
