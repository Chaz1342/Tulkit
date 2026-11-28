@echo off
setlocal
title TULKIT
set "PY="
set "CHECK=import sys; sys.exit(sys.version_info[:2] < (3, 9))"
py -3 -c "%CHECK%" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "%CHECK%" >nul 2>nul && set "PY=python"
if not defined PY goto nopython
%PY% "%~dp0core\tulkit.py" %*
set "CODE=%errorlevel%"
if "%~1"=="" if not "%CODE%"=="0" pause
exit /b %CODE%

:nopython
echo TULKIT needs Python 3.9 or newer.
echo Install it from https://www.python.org/downloads/ and try again.
if "%~1"=="" pause
exit /b 1
