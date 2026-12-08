@echo off
cd /d "%~dp0backend"
start "" http://127.0.0.1:8000
"C:\Users\alexa\AppData\Local\Programs\Python\Python312\python.exe" -m uvicorn main:app --host 127.0.0.1 --port 8000
pause
