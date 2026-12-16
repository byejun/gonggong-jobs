# 예비용(GitHub 자동 수집이 실패한 날 PC에서 직접 실행): 공고 수집 → 블로그 글 → 검색 페이지 데이터 올리기
# 기록은 logs\run_YYYYMMDD.log 에 남아요.
$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot
$env:PYTHONIOENCODING = 'utf-8'
$env:GCM_INTERACTIVE = 'never'
$py  = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
$git = "C:\Program Files\Git\cmd\git.exe"
New-Item -ItemType Directory -Force logs | Out-Null
$log = "logs\run_$(Get-Date -Format yyyyMMdd).log"
function Write-Log { process { "$_" | Out-File $log -Append -Encoding utf8 } }

"== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') 시작" | Write-Log
& $git pull -q --rebase origin main 2>&1 | Write-Log
& $py -u collect.py 2>&1 | Write-Log
if ($LASTEXITCODE -ne 0) { "수집 실패 — 어제 데이터 그대로 둠" | Write-Log; exit 1 }
& $py build_post.py 2>&1 | Write-Log

& $git add site/data/jobs.json data/detail_cache.json 2>&1 | Write-Log
& $git diff --cached --quiet
if ($LASTEXITCODE -ne 0) {
    & $git commit -q -m "공고 갱신 $(Get-Date -Format yyyy-MM-dd)" 2>&1 | Write-Log
    & $git push -q origin main 2>&1 | Write-Log
}
"== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') 끝" | Write-Log
