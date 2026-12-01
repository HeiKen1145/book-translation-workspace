param([switch]$Json)

$script = Join-Path $env:USERPROFILE '.codex\skills\translate-social-science-books\scripts\check_book_toolchain.ps1'
if (-not (Test-Path -LiteralPath $script -PathType Leaf)) {
    throw "Translation-skill toolchain check not found: $script"
}
& $script -Json:$Json
exit $LASTEXITCODE
