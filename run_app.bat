@echo off
title LibriQ - Library Management System
echo ========================================================
echo Starting LibriQ - Library Management System (TQM Project)
echo ========================================================
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
)
python main.py
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Application exited with code %ERRORLEVEL%.
    pause
)
