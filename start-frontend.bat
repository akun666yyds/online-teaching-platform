@echo off
chcp 65001 >nul
cd /d "%~dp0frontend"

set "NPM=C:\Users\akun6\.workbuddy\binaries\node\versions\22.22.2-3\npm.cmd"
if not exist "%NPM%" set "NPM=npm"

echo [星河课堂] 使用 npm: %NPM%
if not exist "node_modules" call "%NPM%" install --registry=https://registry.npmmirror.com
call "%NPM%" run dev
pause
