"""Start the whole site (API + frontend) on one port.   python run.py      then open http://localhost:8000
Change the port with PORT=9000 python run.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend"))
import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.main:app", host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")), app_dir="backend")
