[CmdletBinding()]
param(
    [string]$PythonPath = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $root ".venv"

if (-not (Test-Path (Join-Path $venv "Scripts\python.exe"))) {
    if ($PythonPath) {
        if (-not (Test-Path -LiteralPath $PythonPath)) {
            throw "The selected Python executable does not exist: $PythonPath"
        }
        & $PythonPath -m venv $venv
    } else {
        $py = Get-Command py -ErrorAction SilentlyContinue
        if ($py) {
        & $py.Source -3 -m venv $venv
        } else {
            $python = Get-Command python -ErrorAction SilentlyContinue
            if (-not $python) {
                throw "Python 3.11 or newer is required to create the development environment. Pass -PythonPath when Python is not on PATH."
            }
            & $python.Source -m venv $venv
        }
    }
}

$venvPython = Join-Path $venv "Scripts\python.exe"
& $venvPython -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if ($LASTEXITCODE -ne 0) { throw "Python 3.11 or newer is required. Recreate the development environment with a supported interpreter before installing dependencies." }
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "Could not update pip in the development environment." }
& $venvPython -m pip install -r (Join-Path $root "requirements-dev.txt")
if ($LASTEXITCODE -ne 0) { throw "Could not install the development dependencies." }
& $venvPython -c "import PIL, PySide6, pytest; print('CollectiGen development environment is ready.')"
if ($LASTEXITCODE -ne 0) { throw "The development environment did not pass validation." }
