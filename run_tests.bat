@echo off
title LibriQ - Automated Test Suite
echo ========================================================
echo Running LibriQ Automated Test Suite (134 tests)
echo ========================================================
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
)
python -m pytest -v
echo.
pause
