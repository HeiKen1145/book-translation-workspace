param()
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath $PSScriptRoot).Path
$manifest=Join-Path $root '00_MANIFEST_SHA256_TRANSLATION2.csv'
if(-not (Test-Path -LiteralPath $manifest)){throw "Missing manifest: $manifest"}
$rows=Import-Csv -LiteralPath $manifest
$errors=New-Object System.Collections.Generic.List[string]
$listed=@{}
foreach($row in $rows){
  $rel=$row.relative_path
  $listed[$rel.ToLowerInvariant()]=$true
  $path=Join-Path $root $rel
  if(-not (Test-Path -LiteralPath $path -PathType Leaf)){$errors.Add("MISSING: $rel");continue}
  $item=Get-Item -LiteralPath $path
  if([int64]$row.bytes -ne $item.Length){$errors.Add("SIZE: $rel")}
  $hash=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
  if($hash -ne $row.sha256.ToLowerInvariant()){$errors.Add("HASH: $rel")}
}
$ignore=@('00_manifest_sha256_translation2.csv')
Get-ChildItem -LiteralPath $root -Recurse -Force -File | ForEach-Object {
  $rel=$_.FullName.Substring($root.Length+1)
  if($ignore -notcontains $rel.ToLowerInvariant() -and -not $listed.ContainsKey($rel.ToLowerInvariant())){$errors.Add("UNLISTED: $rel")}
}
if($errors.Count){$errors|ForEach-Object{Write-Error $_};exit 1}
Write-Output ("PASS: {0} files match the translation2 migration manifest" -f $rows.Count)
