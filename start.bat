@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "VENV_PY=.venv\Scripts\python.exe"
set "PYTHON=%VENV_PY%"

if not exist "%VENV_PY%" (
    set "BASE_PY="
    if exist "C:\Users\Maglik\anaconda3\python.exe" set "BASE_PY=C:\Users\Maglik\anaconda3\python.exe"
    if not defined BASE_PY if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "BASE_PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    if not defined BASE_PY (
        where py >nul 2>nul
        if not errorlevel 1 set "BASE_PY=py -3"
    )
    if not defined BASE_PY (
        where python >nul 2>nul
        if not errorlevel 1 set "BASE_PY=python"
    )
    if not defined BASE_PY (
        echo Python не найден. Установите Python 3.12+ и повторите запуск.
        pause
        exit /b 1
    )
    echo [1/3] Создаём виртуальное окружение .venv...
    %BASE_PY% -m venv .venv
    if errorlevel 1 (
        echo Не удалось создать .venv.
        pause
        exit /b 1
    )
)

echo [2/3] Устанавливаем зависимости...
"%PYTHON%" -m pip install --upgrade pip --quiet
"%PYTHON%" -m pip install -e . --quiet
if errorlevel 1 (
    echo Не удалось установить зависимости.
    pause
    exit /b 1
)

echo [3/3] Готовим демо-задачу и запускаем сервис (браузер откроется автоматически)...
"%PYTHON%" -m ahp_service --open --auto-port --demo
pause
