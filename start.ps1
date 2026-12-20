$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

function Write-Step([string]$text) {
    Write-Host "==> $text" -ForegroundColor Cyan
}

$python = $null
$candidates = @(
    (Join-Path $root ".venv\Scripts\python.exe"),
    "C:\Users\Maglik\anaconda3\python.exe",
    (Get-Command python -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue)
)
foreach ($candidate in $candidates) {
    if ($candidate -and (Test-Path $candidate)) {
        $python = $candidate
        break
    }
}
if (-not $python) {
    Write-Host "Python не найден. Установите Python 3.12+ или создайте .venv." -ForegroundColor Red
    exit 1
}
Write-Step "Python: $python"

$venv = Join-Path $root ".venv"
if (-not (Test-Path $venv)) {
    Write-Step "Создаём виртуальное окружение .venv"
    & $python -m venv $venv
}
$python = Join-Path $venv "Scripts\python.exe"

Write-Step "Проверяем зависимости (pip install -e . --quiet)"
& $python -m pip install --upgrade pip --quiet
& $python -m pip install -e . --quiet

$urlFile = Join-Path $root "app_data\server_url.txt"
if (Test-Path $urlFile) { Remove-Item $urlFile -Force }

Write-Step "Запускаем сервис (Ctrl+C — остановить)"
& $python -m ahp_service --open --auto-port --url-file $urlFile
