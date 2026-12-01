param([string]$Source,[string]$Output,[string[]]$Chapters)
$rows=@(Get-Content -LiteralPath $Source -Encoding utf8 | ForEach-Object { $_ | ConvertFrom-Json })
$pending=@($rows | Where-Object { $Chapters -contains ([string]$_.chapter) -and @('chapter_title','heading','paragraph') -contains $_.kind -and [string]::IsNullOrEmpty($_.target_text) })
Write-Output "pending $($pending.Count)"
for($i=0;$i -lt $pending.Count;$i++) {
  $r=$pending[$i]
  $payload=@(@{id=$r.id;kind=$r.kind;source_text=$r.source_text}) | ConvertTo-Json -Compress -Depth 5
  $prompt="你是出版级中英翻译编辑。将下面英文社会科学专著片段翻译为简体中文。要求：忠实保留论证、语气、数字、日期、专名和段落边界；使用中国大陆学术出版惯用译法；组织简称和术语保持上下文一致；不增删解释。必须保留原文中的脚注标记，形如 [[FN0788]]，并且每个标记在译文中出现一次、顺序不变。标题只翻译标题。只输出一个JSON数组，每项包含 id 和 target_text，不要Markdown围栏，不要其他文字。片段：$payload"
  $body=@{input=$prompt;max_output_tokens=500} | ConvertTo-Json -Compress
  $done=$false
  for($a=0;$a -lt 20 -and -not $done;$a++) {
    try {
      $resp=Invoke-RestMethod -Uri 'http://127.0.0.1:15722/v1/responses' -Method Post -ContentType 'application/json' -Body $body -TimeoutSec 180
      $text=[string]$resp.output[0].content[0].text
      $text=$text.Trim() -replace '^```json\s*','' -replace '\s*```$',''
      $items=@($text | ConvertFrom-Json)
      if($items.Count -ne 1 -or $items[0].id -ne $r.id){ throw 'id mismatch' }
      $t=[string]$items[0].target_text
      $sm=[regex]::Matches([string]$r.source_text,'\[\[FN\d+\]\]') | ForEach-Object Value
      $tm=[regex]::Matches($t,'\[\[FN\d+\]\]') | ForEach-Object Value
      if((($sm -join '|') -ne ($tm -join '|'))){ throw "marker mismatch" }
      $r.target_text=$t; $r.status='reviewed'; $rows | Where-Object id -eq $r.id | ForEach-Object { $_.target_text=$t; $_.status='reviewed' }
      $rows | ForEach-Object { $_ | ConvertTo-Json -Compress -Depth 10 } | Set-Content -LiteralPath $Output -Encoding utf8
      Write-Output "$($i+1)/$($pending.Count) $($r.id)"; $done=$true; Start-Sleep -Milliseconds 800
    } catch { Start-Sleep -Seconds ([Math]::Min(15,2+$a)); if($a -eq 19){ throw } }
  }
}

