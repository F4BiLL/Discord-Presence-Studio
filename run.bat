@echo off
cd /d "%~dp0"

title Presence Studio by F4BiLL

call .venv\Scripts\activate.bat
python run.py
