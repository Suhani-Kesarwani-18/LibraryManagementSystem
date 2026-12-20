# Windows Setup Guide (for beginners)

## 1. Check or install Python
Open **Start -> type "PowerShell" -> Enter**. Type:
```powershell
py --version
```
If you see `Python 3.10` or higher (3.11 or 3.12 recommended) you are ready. Otherwise download Python from
python.org, run the installer and **tick "Add python.exe to PATH"**, then reopen PowerShell.

## 2. Put the project in a folder
Unzip `library_management_system.zip` (right-click -> Extract All), e.g. to `C:\Projects\library_management_system`.

## 3. Open it in VS Code
Start VS Code -> **File -> Open Folder** -> choose `library_management_system`. Open the terminal with
**Terminal -> New Terminal** (it opens inside the project folder). Install the "Python" extension if VS Code asks.

## 4. Create a virtual environment (once)
In the VS Code terminal (PowerShell):
```powershell
py -m venv venv
```
## 5. Activate it (every time you open a new terminal)
PowerShell:
```powershell
.\venv\Scripts\Activate.ps1
```
Command Prompt (cmd) instead:
```bat
venv\Scripts\activate.bat
```
You should see `(venv)` at the start of the line. If PowerShell says *running scripts is disabled*, run once:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```
## 6. Install requirements (needs internet once)
```powershell
pip install -r requirements.txt
```
## 7. Initialize the database
```powershell
python scripts/init_db.py
```
This creates `data/library.db`. Data is kept between runs.

## 8. (Optional) Load sample data
```powershell
python scripts/seed_data.py --with-defects --demo-trend
```
* `--reset` deletes the old database first.
* `--with-defects` adds a few intentionally bad legacy records so the Data Quality screen has issues to show.
* `--demo-trend` adds 4 snapshots labelled **DEMO** (sample numbers, not measurements).

## 9. Run the application
```powershell
python main.py
```
## 10. Run the automated tests
```powershell
python -m pytest -v
```
## 11. Generate reports without the GUI
```powershell
python scripts/generate_reports.py
```
Files appear in the `exports` folder. To print the quality result: `python scripts/run_quality_check.py --snapshot`.

## Troubleshooting
| Problem | Fix |
|---|---|
| `'py' is not recognized` | Reinstall Python and tick *Add to PATH*; or try `python` instead of `py`. |
| `ModuleNotFoundError: PySide6` / `sqlalchemy` | The virtual environment is not active or requirements are not installed: activate it, then `pip install -r requirements.txt`. |
| `ModuleNotFoundError: config` (or `services`) | Run commands from the project folder (the one containing `main.py`). |
| PowerShell script-execution error | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then activate again. |
| `database is locked` | Close other programs using `data/library.db` (e.g. DB Browser) and retry. |
| Export fails "Permission denied" | The Excel/PDF file is open - close it or choose another name. |
| Window does not appear | Check `logs/library.log`; reinstall with `pip install --force-reinstall PySide6`. |
| Start fresh | Close the app, delete `data/library.db`, run `python scripts/init_db.py`. |
