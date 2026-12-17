@echo off
REM Builds a single ChurchPresenter.exe in the "dist" folder (needs Python on PATH).
pip install -r requirements.txt pyinstaller
pyinstaller --noconsole --onefile --name ChurchPresenter main.py
echo.
echo Done. Your program is dist\ChurchPresenter.exe
echo Bible files are NOT packed into the program. Put them in a folder named "bibles" next to it.
pause
