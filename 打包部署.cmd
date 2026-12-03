@echo off
setlocal
set "ROOT=%~dp0"
set "PATH=%ROOT%.tools\node;%PATH%"
set "NPM=%ROOT%.tools\node\npm.cmd"
set "CACHE=%ROOT%.tools\npm-cache"
cd /d "%ROOT%web"

echo.
echo   Build static site  ^(output: web\dist^)
echo.

if not exist "node_modules" (
  echo   Installing dependencies...
  call "%NPM%" install --no-fund --no-audit --cache "%CACHE%"
  if errorlevel 1 ( pause & exit /b 1 )
)

call "%NPM%" run build
if errorlevel 1 (
  echo.
  echo   [FAILED] build error. Copy the message above.
  pause
  exit /b 1
)

echo.
echo   [DONE] Output: %ROOT%web\dist
echo   Upload the whole dist folder to Vercel / Netlify / GitHub Pages.
echo.
pause
