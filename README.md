# Railway Journey Hub (demo data only)
Windows PowerShell, inside the project folder in VS Code:
```
python -m venv venv
venv\Scripts\Activate.ps1      # if blocked: Set-ExecutionPolicy -Scope Process Bypass
pip install -r requirements.txt
python -m database.db          # optional: app also creates railway.db automatically
streamlit run app.py           # opens http://localhost:8501
python -m pytest tests         # optional (pip install pytest)
```
Admin login: admin@rjh.com / admin123. Register a normal user to book tickets.
Tip: each class has few seats (SL 12, 3A 8, 2A 6) so you can quickly fill a train, join the waiting list, cancel, and watch FIFO promotion.
