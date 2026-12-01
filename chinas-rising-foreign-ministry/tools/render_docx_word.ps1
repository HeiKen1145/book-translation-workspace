param(
    [Parameter(Mandatory = $true)][string]$InputPath,
    [Parameter(Mandatory = $true)][string]$OutputDir,
    [Parameter(Mandatory = $false)][string]$PdfName
)

Write-Warning 'render_docx_word.ps1 is deprecated. Using the LibreOffice renderer instead of Word COM.'
$renderer = Join-Path $PSScriptRoot 'render_book_docx.ps1'
& $renderer -InputPath $InputPath -OutputDir $OutputDir -EmitPdf
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if ($PdfName) {
    $generated = Join-Path (Resolve-Path -LiteralPath $OutputDir).Path (([IO.Path]::GetFileNameWithoutExtension($InputPath)) + '.pdf')
    $requested = Join-Path (Resolve-Path -LiteralPath $OutputDir).Path $PdfName
    if ((Test-Path -LiteralPath $generated) -and ($generated -ne $requested)) {
        Copy-Item -LiteralPath $generated -Destination $requested -Force
    }
}
