param(
    [Parameter(Mandatory = $true)][string]$InputPath,
    [Parameter(Mandatory = $true)][string]$OutputDir,
    [switch]$EmitPdf,
    [switch]$VerboseRender
)

$script = Join-Path $env:USERPROFILE '.codex\skills\translate-social-science-books\scripts\render_book_docx.ps1'
if (-not (Test-Path -LiteralPath $script -PathType Leaf)) {
    throw "Translation-skill DOCX renderer not found: $script"
}
try {
    & $script -InputPath $InputPath -OutputDir $OutputDir -EmitPdf:$EmitPdf -VerboseRender:$VerboseRender
}
catch {
    Write-Error $_
    exit 1
}
