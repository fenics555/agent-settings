@echo off
REM ============================================================
REM LLM ROUTER launcher (было: start_stand_gateway.bat): ONE managed port for all inputs.
REM   Listens on 127.0.0.1:11510 -> D:\AI\tools\llm_router\llm_router.py (класс Г).
REM   Routing: prefix provider:model or model_routing table in settings\settings.json.
REM   Control API: GET /gateway/status; файловый API: llm_router_api.bat (api\in|out).
REM   Stop: create file ROUTER_STOP next to llm_router.py, or close the window.
REM   Старый stand_gateway.py — бэкап: D:\AI\tools\llm_router\_pre\stand_gateway.py.
REM ============================================================
start "" "C:\Users\User\AppData\Local\Programs\Python\Python314\pythonw.exe" -X utf8 "D:\AI\tools\llm_router\llm_router.py" >> "D:\AI\tmp\log\urn\cline\llm_router_console.log" 2>&1
exit /b
