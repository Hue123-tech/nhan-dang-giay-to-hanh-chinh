# Saves the API key and (optional) third-party endpoint for this project only.
# The existing login in ~/.codex is untouched.
$env:CODEX_HOME = "$HOME\.codex-inter"
New-Item -ItemType Directory -Force $env:CODEX_HOME | Out-Null
$codex = Join-Path $env:APPDATA 'npm\codex.cmd'
$OutputEncoding = New-Object System.Text.ASCIIEncoding

Write-Host ''
Write-Host '1/3  BASE URL from your key seller, e.g. https://example.com/v1'
Write-Host '     (press Enter to skip if the key is from platform.openai.com)'
while ($true) {
    $url = (Read-Host 'Base URL').Trim().TrimEnd('/')
    if (-not $url -or $url -match '^https://[A-Za-z0-9.-]+(:\d+)?(/[A-Za-z0-9._~/-]*)?$') { break }
    Write-Host 'That is not a valid https:// address. Try again.'
}

if ($url -match '^https://[^/]+$') { $url += '/v1' }
$model = ''
if ($url) {
    Write-Host '2/3  MODEL name from your key seller (press Enter if unknown)'
    while ($true) {
        $model = (Read-Host 'Model').Trim()
        if ($model -match '^sk-') { Write-Host 'That looks like a key, not a model name. Try again.'; continue }
        if ($model -match '^[A-Za-z0-9._:/-]*$') { break }
        Write-Host 'Invalid model name. Try again.'
    }
}

Write-Host '3/3  API KEY (input is hidden)'
$secure = Read-Host 'API key' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr).Trim()
    if (-not $key) { Write-Host 'No key entered. Run the script again.'; exit 1 }
    $key | & $codex login --with-api-key
    $ok = $LASTEXITCODE -eq 0
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    $key = $null
}
if (-not $ok) { Write-Host 'LOGIN FAILED. Run the script again.'; exit 1 }

$config = Join-Path $env:CODEX_HOME 'config.toml'
if ($url) {
    $lines = @()
    if ($model) { $lines += "model = `"$model`"" }
    $lines += 'model_provider = "custom"', '', '[model_providers.custom]', 'name = "custom"',
              "base_url = `"$url`"", 'wire_api = "responses"', 'requires_openai_auth = true', ''
    [IO.File]::WriteAllText($config, ($lines -join "`n"))
} elseif (Test-Path $config) {
    Remove-Item $config
}
Write-Host 'SAVED. Go back to Claude and say: xong'
