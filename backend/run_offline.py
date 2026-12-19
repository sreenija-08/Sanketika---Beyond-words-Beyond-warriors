"""Run the SANKETIKA backend on a local SQLite file instead of Supabase (offline / connection-failure backup for demos).

    backend\\.venv312\\Scripts\\python.exe backend\\run_offline.py          (from E:\\sanketika; add --reset to start with an empty offline database)

What still works offline: sign recognition (words, letters/digits), live streaming, Whisper speech-to-text, text-to-speech, quizzes, practice tracking, progress summary,
sign-in with accounts created in the offline database. What does not: the AI assistant's Gemini answers (needs internet) and any account that exists only in Supabase.
The offline database is a separate local file (backend/offline_demo.db); it never reads or writes Supabase, and all other .env values are left as they are.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(HERE, "offline_demo.db")

if "--reset" in sys.argv and os.path.exists(DB_FILE):
    os.remove(DB_FILE)

# Environment variables take precedence over .env in the app's settings, so this overrides only the database for this process.
os.environ["DATABASE_URL"] = "sqlite:///" + DB_FILE.replace("\\", "/")
sys.path.insert(0, HERE)

if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    print(f"SANKETIKA offline mode: database = {DB_FILE} (Supabase is NOT used). http://127.0.0.1:{port}/docs")
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, log_level="info")
