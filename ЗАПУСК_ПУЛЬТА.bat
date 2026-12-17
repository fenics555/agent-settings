@echo off
rem ЗАПУСК ПУЛЬТА СТЕНДА (GUI) — двойной клик по этому файлу.
rem Агент/человек: открывает окно-пульт (модели x тесты, очередь, результаты).
cd /d "%~dp0"
start "" pythonw.exe -X utf8 "%~dp0checks\stand_gui.py" %*
exit /b
