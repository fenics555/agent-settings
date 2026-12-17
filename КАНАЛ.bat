@echo off
rem КАНАЛ АГЕНТ<->ЧЕЛОВЕК: показать последние события + забрать команду.
cd /d "%~dp0"
echo === ПОСЛЕДНИЕ СОБЫТИЯ КАНАЛА ===
python -X utf8 "%~dp0checks\stand_channel.py" tail 30
echo.
echo === КОМАНДА ОТ ДРУГОЙ СТОРОНЫ ===
python -X utf8 "%~dp0checks\stand_channel.py" take
echo.
pause
