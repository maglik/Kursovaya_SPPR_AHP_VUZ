@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "VENV_PY=.venv\Scripts\python.exe"

if exist "%VENV_PY%" goto :run

rem Ищем Python 3.12+: проверяем, что кандидат реально запускается
rem (заглушка WindowsApps python.exe не должна попасть в BASE_PY).
set "BASE_PY="
if exist "C:\Users\Maglik\anaconda3\python.exe" call :try_path "C:\Users\Maglik\anaconda3\python.exe"
if not defined BASE_PY if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" call :try_path "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined BASE_PY if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" call :try_path "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not defined BASE_PY if exist "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" call :try_path "%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
if not defined BASE_PY (
    where py >nul 2>nul
    if not errorlevel 1 (
        py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul
        if not errorlevel 1 set "BASE_PY=py -3"
    )
)
if not defined BASE_PY (
    where python >nul 2>nul
    if not errorlevel 1 (
        python -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul
        if not errorlevel 1 set "BASE_PY=python"
    )
)
if not defined BASE_PY (
    echo Python 3.12+ не найден. Установите Python 3.12 или новее и повторите запуск.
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

:run
echo [2/3] Устанавливаем зависимости (первый запуск может занять несколько минут)...
"%VENV_PY%" -m pip install --upgrade pip --quiet --disable-pip-version-check
"%VENV_PY%" -m pip install -e . --disable-pip-version-check
if errorlevel 1 (
    echo Не удалось установить зависимости.
    pause
    exit /b 1
)

echo [3/3] Готовим демо-задачу и запускаем сервис...
set "OPEN_FLAG=--open"
if defined AHP_NO_BROWSER set "OPEN_FLAG="
"%VENV_PY%" -m ahp_service %OPEN_FLAG% --auto-port --demo %*
pause
exit /b 0

:try_path
%1 -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>nul
if not errorlevel 1 set BASE_PY="%~1"
exit /b 0
