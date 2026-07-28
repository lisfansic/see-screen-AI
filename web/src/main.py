from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from urllib.parse import unquote
import os

from .routers import events, activities, summaries, chat, settings

app = FastAPI(title="see-screen-AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(events.router)
app.include_router(activities.router)
app.include_router(summaries.router)
app.include_router(chat.router)
app.include_router(settings.router)


@app.get("/api/status")
def status():
    return {"status": "ok", "service": "see-screen-AI"}


SCREENSHOTS_DIR = os.path.join(os.getenv("DATA_DIR", "/data"), "screenshots")


@app.get("/screenshots/{filename:path}")
async def serve_screenshot(filename: str):
    os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
    decoded = unquote(filename)
    filepath = os.path.join(SCREENSHOTS_DIR, decoded)
    if os.path.isfile(filepath):
        return FileResponse(filepath)
    return FileResponse(filepath, status_code=404)


STATIC_DIR = os.path.join(os.path.dirname(__file__), "..", "ui", "dist")
if os.path.isdir(STATIC_DIR):
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="ui")
