import string
import secrets
import sqlite3
from fastapi import FastAPI, HTTPException, status, Request
from fastapi.responses import RedirectResponse, HTMLResponse, FileResponse
import uvicorn
from pydantic import BaseModel
import os

app = FastAPI(title="Сокращатель ссылок")

DB_NAME = "urls.db"

class URLRequest(BaseModel):
    url: str

# Создаём папки
os.makedirs("static", exist_ok=True)

def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS url_mapping (
                short_code TEXT PRIMARY KEY,
                original_url TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

init_db()

def generate_short_code() -> str:
    chars = string.ascii_letters + string.digits
    while True:
        code = "".join(secrets.choice(chars) for _ in range(6))
        with sqlite3.connect(DB_NAME) as conn:
            if not conn.execute("SELECT 1 FROM url_mapping WHERE short_code = ?", (code,)).fetchone():
                return code

@app.get("/", response_class=HTMLResponse)
async def home_page():
    return FileResponse("static/index.html")

@app.post("/shorten")
async def shorten_url_api(request: Request, data: URLRequest):
    original_url = data.url.strip()
    if not original_url:
        raise HTTPException(status_code=400, detail="URL обязателен")
    
    if not original_url.startswith(('http://', 'https://')):
        original_url = 'https://' + original_url

    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT short_code FROM url_mapping WHERE original_url = ?", (original_url,))
        result = cursor.fetchone()

        if result:
            short_code = result[0]
        else:
            short_code = generate_short_code()
            cursor.execute(
                "INSERT INTO url_mapping (short_code, original_url) VALUES (?, ?)", 
                (short_code, original_url)
            )
            conn.commit()

    base_url = str(request.base_url).rstrip('/')
    return {"short_url": f"{base_url}/{short_code}"}

@app.get("/{short_code}")
def redirect_to_url(short_code: str):
    with sqlite3.connect(DB_NAME) as conn:
        result = conn.execute("SELECT original_url FROM url_mapping WHERE short_code = ?", (short_code,)).fetchone()
    if result is None:
        raise HTTPException(status_code=404, detail="Ссылка не найдена")
    return RedirectResponse(url=result[0], status_code=status.HTTP_307_TEMPORARY_REDIRECT)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000, reload=True)