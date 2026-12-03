@echo off
setlocal
set "ROOT=%~dp0"
set "PATH=%ROOT%.tools\node;%PATH%"
set "NPM=%ROOT%.tools\node\npm.cmd"
set "CACHE=%ROOT%.tools\npm-cache"
cd /d "%ROOT%web"

echo.
echo   ============================================================
echo    NYC Subway Commuting Visual Analytics -- local preview
echo   ============================================================
echo.

if /I "%~1"=="--check" (
  "%ROOT%.tools\node\node.exe" -v
  call "%NPM%" -v
  echo   [check] node_modules present: 
  if exist "node_modules" (echo     yes) else (echo     no)
  echo   [check] data files:
  dir /b "public\data\*.json" 2>nul | find /c ".json"
  exit /b 0
)

echo   Node:
"%ROOT%.tools\node\node.exe" -v
echo.

if not exist "node_modules" (
  echo   [1/2] Installing dependencies ^(first run, 1-2 min^)...
  echo.
  call "%NPM%" install --no-fund --no-audit --cache "%CACHE%"
  if errorlevel 1 (
    echo.
    echo   [FAILED] npm install error. Copy the message above.
    echo.
    pause
    exit /b 1
  )
) else (
  echo   [1/2] node_modules found, skip install
)

echo.
echo   [2/2] Starting dev server...
echo   Open in browser:  http://localhost:5173/
echo   Close this window to stop.
echo.
call "%NPM%" run dev
pause
