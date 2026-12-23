# Saves the API key for this project only. The existing login in ~/.codex is untouched.
$env:CODEX_HOME = "$HOME\.codex-inter"
New-Item -ItemType Directory -Force $env:CODEX_HOME | Out-Null
$codex = Join-Path $env:APPDATA 'npm\codex.cmd'
$OutputEncoding = New-Object System.Text.ASCIIEncoding

$secure = Read-Host 'Paste API key, then press Enter (input is hidden)' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr).Trim()
    if (-not $key) { Write-Host 'No key entered. Run the script again.'; exit 1 }
    $key | & $codex login --with-api-key
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    $key = $null
}
if ($LASTEXITCODE -eq 0) { Write-Host 'KEY SAVED. Go back to Claude and say: xong' }
else { Write-Host 'LOGIN FAILED. Run the script again.' }
