@echo off
rem A/B: обычный промпт против правила "нет источника - нет утверждения".
rem Вопросы: 3 ловушки (несуществующие сущности) + контроль (реальный ГОСТ 2.106-96).
rem Пример: RUN_verify_test.bat gemma4:26b
set CHECKS_OUT=D:\AI\tmp\log\ollama_checks
set VP_NUM_CTX=8192
set VP_NUM_PREDICT=1500
start "" /wait pythonw.exe -X utf8 D:\AI\tools\agent_settings\checks\verify_prompt_test.py %* >> "%CHECKS_OUT%\verify_prompt_test.log" 2>&1
exit /b
