@echo off
rem ============================================================
rem  青山数股 一键打包脚本：把整个软件打成单个 exe
rem  依赖：已安装 Python 与 PyInstaller（pip install pyinstaller）
rem  产物：dist\QingshanStock.exe（可改名 青山数股.exe）
rem ============================================================
chcp 65001 >nul
cd /d "%~dp0"
set "ZCODE_PY=C:\Users\Administrator\.zcode\preinstalled-tools\production\bin\zcode-python.exe"
if exist "%ZCODE_PY%" (
  set "PYEXE=%ZCODE_PY%"
) else (
  set "PYEXE=python"
)
echo 正在打包，请耐心等待几分钟...
%PYEXE% -m PyInstaller --noconfirm --clean --onefile --windowed --name QingshanStock --icon "assets\qingshan.ico" --add-data "assets;assets" main.py
if errorlevel 1 (
  echo.
  echo 打包失败。若提示缺少 pyinstaller，请先执行：pip install pyinstaller
  pause
  exit /b 1
)
echo.
echo 打包完成: dist\QingshanStock.exe
pause
