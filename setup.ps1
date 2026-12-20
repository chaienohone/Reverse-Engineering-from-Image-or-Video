# Tim (hoac cai) Python 3.12 va cac thu vien trong requirements.txt. In ra duong dan python can dung.
$py = $null
foreach ($c in @("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
                 "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe",
                 "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe")) {
    if (Test-Path $c) { $py = $c; break }
}
if (-not $py) {
    winget install --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements --disable-interactivity | Out-Null
    $py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
}
$req = Join-Path $PSScriptRoot "requirements.txt"
& $py -c "import cadquery, matplotlib, cv2, pillow_heif" 2>$null
if ($LASTEXITCODE -ne 0) { & $py -m pip install -q -r $req }
& $py -c "import cadquery, matplotlib, cv2, pillow_heif; print('ready')"
Set-Content -Path (Join-Path $PSScriptRoot ".python-path") -Value $py -Encoding ascii
Write-Output "PYTHON=$py"
