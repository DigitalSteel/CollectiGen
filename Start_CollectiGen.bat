@echo off
if /i "%~1"=="--collectigen-bootstrap" goto collectigen_bootstrap
set "COLLECTIGEN_TEMP_LAUNCHER=%TEMP%\CollectiGen_Start_%RANDOM%_%RANDOM%.bat"
copy /y "%~f0" "%COLLECTIGEN_TEMP_LAUNCHER%" >nul
call "%COLLECTIGEN_TEMP_LAUNCHER%" --collectigen-bootstrap "%~dp0"
set "COLLECTIGEN_LAUNCH_EXIT=%ERRORLEVEL%"
del /q "%COLLECTIGEN_TEMP_LAUNCHER%" >nul 2>nul
exit /b %COLLECTIGEN_LAUNCH_EXIT%

:collectigen_bootstrap
set "COLLECTIGEN_APP_ROOT=%~2"
cd /d "%COLLECTIGEN_APP_ROOT%"
powershell -NoProfile -ExecutionPolicy Bypass -File "%COLLECTIGEN_APP_ROOT%tools\Apply-PendingUpdate.ps1" -ApplicationRoot "%COLLECTIGEN_APP_ROOT%."
if errorlevel 1 (
    echo CollectiGen could not apply or recover the pending update.
    echo The existing application and user data were preserved when possible.
    pause
    exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%COLLECTIGEN_APP_ROOT%tools\Test-WindowsPrerequisites.ps1" -Quiet
if errorlevel 1 (
    echo CollectiGen requires the Microsoft Visual C++ v14 Redistributable ^(x64^) 14.44.35211.0 or newer.
    echo No application or user data was changed.
    set "COLLECTIGEN_LOCAL_VC_REDIST=%COLLECTIGEN_APP_ROOT%Prerequisites\vc_redist.x64.exe"
    if exist "%COLLECTIGEN_LOCAL_VC_REDIST%" (
        choice /M "Verify and run the local Microsoft prerequisite installer now"
        if not errorlevel 2 (
            powershell -NoProfile -ExecutionPolicy Bypass -File "%COLLECTIGEN_APP_ROOT%tools\Install-WindowsPrerequisite.ps1" -InstallerPath "%COLLECTIGEN_LOCAL_VC_REDIST%"
            if not errorlevel 1 (
                call "%COLLECTIGEN_APP_ROOT%Start_CollectiGen.bat"
                exit /b
            )
            echo The prerequisite installation did not complete. CollectiGen was not started.
        )
    )
    echo Setup instructions: %COLLECTIGEN_APP_ROOT%WINDOWS_PREREQUISITES.md
    choice /M "Open Microsoft's official Visual C++ download instructions now"
    if not errorlevel 2 start "" "https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170"
    pause
    exit /b 1
)
rem Source checkouts use the same project environment as development and tests.
rem A distributed package must still pass its bundled-runtime contract.
if not exist "%COLLECTIGEN_APP_ROOT%portable-package.json" (
    if exist "%COLLECTIGEN_APP_ROOT%.venv\Scripts\python.exe" (
        if exist "%COLLECTIGEN_APP_ROOT%.venv\Scripts\pythonw.exe" (
            start "" "%COLLECTIGEN_APP_ROOT%.venv\Scripts\pythonw.exe" "%COLLECTIGEN_APP_ROOT%qt_main.py"
            exit /b
        )
        "%COLLECTIGEN_APP_ROOT%.venv\Scripts\python.exe" "%COLLECTIGEN_APP_ROOT%qt_main.py"
        if errorlevel 1 pause
        exit /b
    )
)
set "BUNDLED_PYTHON=%COLLECTIGEN_APP_ROOT%data\runtime\python\python.exe"
set "BUNDLED_PYTHONW=%COLLECTIGEN_APP_ROOT%data\runtime\python\pythonw.exe"
if exist "%BUNDLED_PYTHON%" (
    "%BUNDLED_PYTHON%" "%COLLECTIGEN_APP_ROOT%qt_main.py" --validate-runtime >nul 2>nul
    if not errorlevel 1 (
        if exist "%BUNDLED_PYTHONW%" (
            start "" "%BUNDLED_PYTHONW%" "%COLLECTIGEN_APP_ROOT%qt_main.py"
            exit /b
        )
        "%BUNDLED_PYTHON%" "%COLLECTIGEN_APP_ROOT%qt_main.py"
        if errorlevel 1 pause
        exit /b
    )
)

if exist "%COLLECTIGEN_APP_ROOT%portable-package.json" (
    echo The bundled CollectiGen runtime is incomplete or damaged.
    choice /M "Download verified core components and repair it now"
    if not errorlevel 2 (
        powershell -NoProfile -ExecutionPolicy Bypass -File "%COLLECTIGEN_APP_ROOT%tools\Repair-PortableRuntime.ps1"
        if not errorlevel 1 (
            call "%COLLECTIGEN_APP_ROOT%Start_CollectiGen.bat"
            exit /b
        )
        echo Runtime repair did not complete. The previous runtime was preserved when possible.
    )
    echo CollectiGen will not install application dependencies into a system Python.
    echo Run Start_CollectiGen.bat again when verified runtime repair is available.
    pause
    exit /b 1
)

echo No portable package manifest was found. Trying a system Python for this source checkout...

where pyw >nul 2>nul
if not errorlevel 1 (
    start "" pyw -3 "%COLLECTIGEN_APP_ROOT%qt_main.py"
    exit /b
)

where pythonw >nul 2>nul
if not errorlevel 1 (
    start "" pythonw "%COLLECTIGEN_APP_ROOT%qt_main.py"
    exit /b
)

where py >nul 2>nul
if not errorlevel 1 (
    py -3 "%COLLECTIGEN_APP_ROOT%qt_main.py"
    if errorlevel 1 pause
    exit /b
)

where python >nul 2>nul
if not errorlevel 1 (
    python "%COLLECTIGEN_APP_ROOT%qt_main.py"
    if errorlevel 1 pause
    exit /b
)

echo Python 3 was not found.
echo Install Python from https://www.python.org/downloads/ and enable "Add Python to PATH".
choice /M "Open the official Python download page now"
if not errorlevel 2 start "" "https://www.python.org/downloads/windows/"
pause
