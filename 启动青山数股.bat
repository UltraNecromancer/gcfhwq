@echo off
rem ============================================================
rem  青山数股 启动脚本（自动探测 Python）
rem  优先使用本机已有的 Python；没有则提示安装。
rem  注意：源码方式运行会弹出控制台窗口，最小化即可，请勿关闭。
rem ============================================================
chcp 65001 >nul
cd /d "%~dp0"
set "ZCODE_PY=C:\Users\Administrator\.zcode\preinstalled-tools\production\bin\zcode-python.exe"
if exist "%ZCODE_PY%" (
  "%ZCODE_PY%" main.py
  goto :end
)
where python >nul 2>nul
if %errorlevel%==0 (
  python main.py
) else (
  echo 未检测到 Python。
  echo 方式一：安装 Python 3.10+（https://www.python.org/downloads/，勾选 Add to PATH）
  echo 方式二：运行 打包青山数股.bat 打包成独立 exe 后使用，无需 Python。
  pause
)
:end
