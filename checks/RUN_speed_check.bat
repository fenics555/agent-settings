@echo off
rem Замер скорости модели: load, prompt t/s, gen t/s.
rem Пример: RUN_speed_check.bat gemma4:26b
set CHECKS_OUT=D:\AI\tmp\log\ollama_checks
set SPEED_NUM_CTX=202752
set SPEED_NUM_PREDICT=250
start "" /wait pythonw.exe -X utf8 D:\AI\tools\agent_settings\checks\speed_check.py %* >> "%CHECKS_OUT%\speed_check.log" 2>&1
exit /b
