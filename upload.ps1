# Uploadt de lokale woningen naar Supabase. Vraagt om de service_role-sleutel (wordt niet getoond of opgeslagen).
$env:SUPABASE_URL = "https://mvtygleygtfepwrdlfss.supabase.co"
$secure = Read-Host "Plak je service_role / secret sleutel en druk Enter (je ziet niets verschijnen)" -AsSecureString
$env:SUPABASE_SERVICE_KEY = [System.Net.NetworkCredential]::new("", $secure).Password
python "$PSScriptRoot\sync_supabase.py"
Remove-Item Env:SUPABASE_SERVICE_KEY
