"""
Run the API and Streamlit UI together for local development.

Usage:
    python scripts/dev.py
"""
import subprocess
import sys

api = subprocess.Popen(
    ["uvicorn", "app.api.main:app", "--reload", "--host", "0.0.0.0", "--port", "8000"]
)

ui = subprocess.Popen(
    ["streamlit", "run", "app/ui/Home.py", "--server.port=8501", "--browser.gatherUsageStats=false"]
)

try:
    api.wait()
    ui.wait()
except KeyboardInterrupt:
    api.terminate()
    ui.terminate()
    sys.exit(0)
