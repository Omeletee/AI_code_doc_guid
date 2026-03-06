@echo off
setlocal
cd /d "%~dp0"

echo [1/3] Checking dependencies...
pip install -r requirements.txt
if %ERRORLEVEL% NEQ 0 (
    echo Error: Failed to install Python dependencies.
    exit /b %ERRORLEVEL%
)

echo [2/3] Checking Node sidecar...
cd src/sidecar
if not exist "node_modules" (
    echo Installing Node dependencies...
    call npm install
) else (
    echo Updating Node dependencies...
    call npm install --prefer-offline --no-audit
)

if %ERRORLEVEL% NEQ 0 (
    echo Error: Failed to install Node dependencies.
    exit /b %ERRORLEVEL%
)
cd ../..

echo [3/3] Starting Code Graph MCP Server...
python src/main.py

endlocal
