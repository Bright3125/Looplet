@echo off
cd /d "%~dp0"
if "%~1"=="" (
 python bridge.py --share --qr
) else (
 python bridge.py "%~1" --share --qr
)
pause
