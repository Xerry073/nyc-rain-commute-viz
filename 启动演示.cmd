@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist "web\dist\index.html" (
  echo [x] 没有找到静态产物 web\dist\index.html
  echo     先在 web 目录执行 npm run build，或让我重新打包。
  pause
  exit /b 1
)

start "viz-server" /min "%~dp0.tools\node\node.exe" "%~dp0web\serve.mjs"
timeout /t 2 >nul
start "" http://127.0.0.1:4173/
endlocal
