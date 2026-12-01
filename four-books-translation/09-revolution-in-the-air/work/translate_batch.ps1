
param([string]$Source,[string]$Output,[string[]]$Chapters,[int]$BatchSize=4,[switch]$IncludeNotes,[switch]$AllPending)
$rows=@(Get-Content -LiteralPath $Source -Encoding utf8 | ForEach-Object { $_ | ConvertFrom-Json })
$allowedKinds=@('chapter_title','heading','paragraph')
if($IncludeNotes){$allowedKinds+=@('endnote')}
if($AllPending){$allowedKinds=@('chapter_title','heading','paragraph','front_matter','index_entry')}
$pending=@($rows | Where-Object { (($AllPending -and $_.status -eq 'untranslated') -or ((-not $AllPending) -and $Chapters -contains ([string]$_.chapter))) -and $allowedKinds -contains $_.kind -and [string]::IsNullOrEmpty($_.target_text) })
Write-Output "pending $($pending.Count)"
for($start=0;$start -lt $pending.Count;$start+=$BatchSize) {
  $end=[Math]::Min($start+$BatchSize,$pending.Count)
  $batch=@($pending[$start..($end-1)])
  $itemsIn=@($batch | ForEach-Object { @{id=$_.id;kind=$_.kind;source_text=$_.source_text} })
  $payload=$itemsIn | ConvertTo-Json -Compress -Depth 5
  $prompt="你是出版级中英翻译编辑。将下面英文社会科学专著片段翻译为简体中文。忠实保留含义、语气、数字、日期、专名、段落边界、交叉引用及脚注标记[[FN####]]；不增删解释。索引词条须简洁、术语稳定，保留其括号、交叉参见结构与页码占位信息。若为尾注，翻译说明性文字，保留原文书目信息、作者年款、题名及页码；纯书目条目原样保留。只输出JSON数组，每项包含id和target_text，不要Markdown围栏或其他文字。片段：$payload"
  $body=@{input=$prompt;max_output_tokens=5000} | ConvertTo-Json -Compress
  $done=$false
  for($a=0;$a -lt 8 -and -not $done;$a++) {
    try {
      $resp=Invoke-RestMethod -Uri 'http://127.0.0.1:15722/v1/responses' -Method Post -ContentType 'application/json' -Body $body -TimeoutSec 300
      $msg=@($resp.output | Where-Object { $_.type -eq 'message' -and $_.content } | Select-Object -Last 1)
      if($msg.Count -eq 0){ throw 'missing message output' }
      $text=[string]$msg[0].content[0].text
      $text=$text.Trim() -replace '^```json\s*','' -replace '\s*```$',''
      $translated=@($text | ConvertFrom-Json)
      if($translated.Count -ne $batch.Count){ throw "count mismatch $($translated.Count)/$($batch.Count)" }
      $byId=@{}; foreach($x in $translated){ if([string]::IsNullOrWhiteSpace([string]$x.id)){throw 'missing id'}; $byId[[string]$x.id]=$x }
      foreach($r in $batch){
        if(-not $byId.ContainsKey($r.id)){throw "missing $($r.id)"}
        $t=[string]$byId[$r.id].target_text
        if([string]::IsNullOrWhiteSpace($t)){throw "empty $($r.id)"}
        $sm=[regex]::Matches([string]$r.source_text,'\[\[FN\d+\]\]') | ForEach-Object Value
        $tm=[regex]::Matches($t,'\[\[FN\d+\]\]') | ForEach-Object Value
        if(($sm -join '|') -ne ($tm -join '|')){throw "marker mismatch $($r.id)"}
      }
      foreach($r in $batch){$x=$byId[$r.id]; $row=$rows | Where-Object id -eq $r.id; $row.target_text=[string]$x.target_text; $row.status='reviewed'}
      $rows | ForEach-Object { $_ | ConvertTo-Json -Compress -Depth 10 } | Set-Content -LiteralPath $Output -Encoding utf8
      Write-Output "$end/$($pending.Count) $($batch.id -join ',')"; $done=$true
    } catch { if($a -eq 7){throw}; Start-Sleep -Seconds ([Math]::Min(15,2+$a)) }
  }
}
