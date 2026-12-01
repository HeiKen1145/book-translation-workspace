$rows=@(Get-Content -LiteralPath 'F:\学习资料\待翻译文件\four-books-translation\09-revolution-in-the-air\work\segments.progress-v76.jsonl' -Encoding utf8 | ForEach-Object { $_ | ConvertFrom-Json })
$Chapters=@('14','15','16')
$pending=@($rows | Where-Object { $Chapters -contains ([string]$_.chapter) -and @('chapter_title','heading','paragraph') -contains $_.kind -and [string]::IsNullOrEmpty($_.target_text) })
$pending.Count
$pending[0].id
