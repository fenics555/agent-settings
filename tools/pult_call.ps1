# pult_call.ps1 - one API call to the stand pult: write JSON to in\, wait, print out\.
# Usage:  & pult_call.ps1 '{"cmd":"runs","limit":5}'   [waitSeconds]
param(
  [Parameter(Mandatory=$true)][string]$Json,
  [int]$Wait = 6
)
$in  = 'D:\AI\tools\agent_settings\pult_api\in'
$out = 'D:\AI\tools\agent_settings\pult_api\out'
if (-not (Test-Path $in)) { throw "no dir: $in" }
$name = '_call_' + [guid]::NewGuid().ToString('N').Substring(0,8) + '.json'
Set-Content -LiteralPath (Join-Path $in $name) -Value $Json -Encoding ASCII -NoNewline
Start-Sleep -Seconds $Wait
$dst = Join-Path $out $name
if (Test-Path $dst) { [IO.File]::ReadAllText($dst, [Text.Encoding]::UTF8) }
else { "NO RESPONSE in $Wait s ($dst)" }
