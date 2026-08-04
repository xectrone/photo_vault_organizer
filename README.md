# Photo Vault Organizer

A Windows desktop application for safely analysing and organizing mixed photo and video dumps.

## Run

```powershell
cd photo_vault_organizer
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

The app never changes files during **Analyze**. Review the plan, then use **Organize**. Every move is recorded and can be undone from the Reports page.
