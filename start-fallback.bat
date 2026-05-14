@echo off
REM Safety net: launches the original Gradio app as a parachute for the demo.
setlocal
set ROOT=%~dp0
cd /d %ROOT%
echo [Echo fallback] Starting Gradio UI...
python -u main.py
