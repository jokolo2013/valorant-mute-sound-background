@echo off
setlocal
rem ------------------------------------------------------------------
rem  Build Valorant Auto-Mute into dist\ValorantAutoMute\ValorantAutoMute.exe
rem
rem  Uses Nuitka (compiles Python to C) in --standalone mode: a folder,
rem  not a self-extracting --onefile exe, no UPX. Antivirus engines flag
rem  this far less often than PyInstaller --onefile builds.
rem
rem  Needs: Python 3.x and the Visual Studio Build Tools
rem         ("Desktop development with C++").
rem  Use another Python:  set PYTHON=py -3.12  before running this.
rem ------------------------------------------------------------------

set APP=ValorantAutoMute
set VERSION=1.0.0.1
set COMPANY=jokolo2013
set DESCRIPTION=Valorant Auto-Mute - mutes the game audio when you leave the game window
if "%PYTHON%"=="" set PYTHON=python

cd /d "%~dp0"

if not exist .venv-build (
    echo [1/4] Creating build environment .venv-build
    %PYTHON% -m venv .venv-build || goto :fail
)
set VPY=.venv-build\Scripts\python.exe

echo [2/4] Installing requirements and Nuitka
%VPY% -m pip install --upgrade pip >nul
%VPY% -m pip install -r requirements.txt nuitka || goto :fail

echo [3/4] Writing the icon
if not exist build mkdir build
%VPY% valorant_automute.py --write-icon build\app.ico || goto :fail

echo [4/4] Compiling with Nuitka (first run downloads helpers, takes a few minutes)
%VPY% -m nuitka valorant_automute.py ^
    --standalone ^
    --enable-plugin=tk-inter ^
    --windows-console-mode=disable ^
    --windows-icon-from-ico=build\app.ico ^
    --output-filename=%APP%.exe ^
    --output-dir=build ^
    --company-name="%COMPANY%" ^
    --product-name="Valorant Auto-Mute" ^
    --file-version=%VERSION% ^
    --product-version=%VERSION% ^
    --file-description="%DESCRIPTION%" ^
    --copyright="(c) %COMPANY%" ^
    --assume-yes-for-downloads ^
    || goto :fail

if exist dist\%APP% rmdir /s /q dist\%APP%
if not exist dist mkdir dist
move build\valorant_automute.dist dist\%APP% >nul || goto :fail

echo.
echo Done: dist\%APP%\%APP%.exe
echo Share the whole dist\%APP% folder (zip it), not only the .exe.
exit /b 0

:fail
echo.
echo BUILD FAILED - see the messages above.
exit /b 1
