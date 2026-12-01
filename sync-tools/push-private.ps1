param(
    [ValidatePattern('^[A-Za-z0-9_.-]+$')]
    [string]$RepositoryName = 'book-translation-workspace',
    [string]$GitHubCli = 'C:\Users\96505\AppData\Local\CodexTools\github-cli\2.106.0\bin\gh.exe'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path -LiteralPath $GitHubCli -PathType Leaf)) { throw 'GitHub CLI not found.' }
$proxyUri = [Net.WebRequest]::GetSystemWebProxy().GetProxy([uri]'https://github.com')
if ($proxyUri.Host -ne 'github.com') {
    $env:HTTPS_PROXY = $proxyUri.AbsoluteUri
    $env:HTTP_PROXY = $proxyUri.AbsoluteUri
}
$env:GIT_TERMINAL_PROMPT = '0'
Push-Location -LiteralPath $root
try {
    $accountText = & $GitHubCli api user --jq '{login: .login, id: .id}'
    if ($LASTEXITCODE -ne 0) { throw 'GitHub CLI needs browser authorization before synchronization.' }
    $account = ($accountText -join "`n") | ConvertFrom-Json
    $fullName = "$($account.login)/$RepositoryName"
    $targetUrl = "https://github.com/$fullName.git"
    $origin = git remote get-url origin 2>$null
    if ($LASTEXITCODE -eq 0) {
        if ($origin -ne $targetUrl) { throw "Existing origin differs from intended repository: $origin" }
    } else {
        & $GitHubCli repo create $fullName --private --description 'Private book translation workspace, sources, deliverables and review records' --source $root --remote origin
        if ($LASTEXITCODE -ne 0) { throw 'Private repository creation failed; nothing was pushed.' }
    }
    $remoteText = & $GitHubCli repo view $fullName --json nameWithOwner,isPrivate,visibility,url
    if ($LASTEXITCODE -ne 0) { throw 'Cannot verify repository visibility; push refused.' }
    $remote = ($remoteText -join "`n") | ConvertFrom-Json
    if ($remote.isPrivate -ne $true -or $remote.visibility -ne 'PRIVATE' -or $remote.nameWithOwner -ne $fullName) {
        throw 'Destination is not the expected PRIVATE repository; push refused.'
    }
    $localName = git config --local --get user.name
    if (-not $localName) { git config --local user.name $account.login }
    $localEmail = git config --local --get user.email
    if (-not $localEmail) { git config --local user.email "$($account.id)+$($account.login)@users.noreply.github.com" }
    & (Join-Path $PSScriptRoot 'prepare-inventory.ps1')
    if (-not $?) { throw 'Inventory preparation failed.' }
    git -c core.autocrlf=false -c core.eol=lf add --all
    if ($LASTEXITCODE -ne 0) { throw 'Staging failed.' }
    git diff --cached --quiet
    $diffExit = $LASTEXITCODE
    if ($diffExit -eq 1) {
        git commit --quiet -m 'Back up translation workspace and private synchronization inventory'
        if ($LASTEXITCODE -ne 0) { throw 'Commit failed.' }
    } elseif ($diffExit -ne 0) { throw 'Cannot inspect staged changes.' }
    $helper = '!"' + $GitHubCli.Replace('\','/') + '" auth git-credential'
    git config --local --replace-all credential.https://github.com.helper ''
    git config --local --add credential.https://github.com.helper $helper
    $gitOptions = @('-c', 'credential.helper=', '-c', "credential.helper=$helper", '-c', 'http.version=HTTP/1.1')
    if ($proxyUri.Host -ne 'github.com') { $gitOptions += @('-c', "http.proxy=$($proxyUri.AbsoluteUri)") }
    git @gitOptions push --set-upstream origin main
    if ($LASTEXITCODE -ne 0) { throw 'Push failed; local files and commit are preserved.' }
    $localHead = git rev-parse HEAD
    $remoteHeadLine = git @gitOptions ls-remote --exit-code origin refs/heads/main
    if ($LASTEXITCODE -ne 0) { throw 'Cannot verify remote branch.' }
    $remoteHead = ($remoteHeadLine -split '\s+')[0]
    if ($localHead -ne $remoteHead) { throw 'Local and remote commits do not match.' }
    $verifiedText = & $GitHubCli repo view $fullName --json nameWithOwner,isPrivate,visibility,url
    if ($LASTEXITCODE -ne 0) { throw 'Cannot verify final repository visibility.' }
    $verified = ($verifiedText -join "`n") | ConvertFrom-Json
    if ($verified.isPrivate -ne $true -or $verified.visibility -ne 'PRIVATE') { throw 'Final privacy verification failed.' }
    $result = [ordered]@{ Repository=$fullName; Url=$verified.url; Visibility=$verified.visibility; LocalCommit=$localHead; RemoteCommit=$remoteHead; UploadVerified=$true }
    $localState = Join-Path $root '.github-sync-local'
    New-Item -ItemType Directory -Path $localState -Force | Out-Null
    $result | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $localState 'verified-result.json') -Encoding utf8
    $result | ConvertTo-Json
} finally {
    Pop-Location
}
