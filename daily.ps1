# Dagelijkse update: woningen ophalen en naar Supabase uploaden.
# Gebruik handmatig:   powershell -NoProfile -ExecutionPolicy Bypass -File daily.ps1
# Of laat Windows het elke dag doen (zie SETUP-AUTOMATISCH.md).
# De Supabase-sleutel komt uit de omgevingsvariabele SUPABASE_SERVICE_KEY (nooit uit een bestand in dit project).
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$log = Join-Path $PSScriptRoot "daily.log"
function Log($m) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $m" | Tee-Object -FilePath $log -Append }

if (-not $env:SUPABASE_URL) { $env:SUPABASE_URL = "https://mvtygleygtfepwrdlfss.supabase.co" }
if (-not $env:SUPABASE_SERVICE_KEY) {
    $secure = Read-Host "Plak je secret sleutel (je ziet niets verschijnen)" -AsSecureString
    $env:SUPABASE_SERVICE_KEY = [System.Net.NetworkCredential]::new("", $secure).Password
}

Log "Ophalen gestart"
python app.py --ververs 2>&1 | ForEach-Object { Log $_ }
Log "Uploaden naar Supabase"
python sync_supabase.py 2>&1 | ForEach-Object { Log $_ }
Log "Klaar"
