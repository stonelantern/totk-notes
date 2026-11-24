@echo off
rem Starts TotK Notes from its scripts (the shared program is TotK Notes.exe) without a console window: with
rem build\venv's Python when it is there (it has every package, requirements.txt), else a pythonw on PATH.
if exist "%~dp0build\venv\Scripts\pythonw.exe" (
  start "" "%~dp0build\venv\Scripts\pythonw.exe" "%~dp0app\totknotes.py" %*
  exit /b
)
where pythonw >nul 2>nul && (
  start "" pythonw "%~dp0app\totknotes.py" %*
  exit /b
)
echo TotK Notes needs Python 3.13 with the packages of requirements.txt: see build.py, or use TotK Notes.exe.
pause
