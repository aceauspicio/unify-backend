"""
Unify Stream API — yt-dlp backend
Accepts a YouTube video ID, returns a direct playable audio URL.

Run locally:
    pip install -r requirements.txt
    python server.py
Then expose with ngrok:
    ngrok http 8080
    → copy the https URL into youtube_service.dart _backendUrl

Deploy free on Render.com:
    1. Push this folder to a GitHub repo
    2. render.com → New Web Service → connect repo
    3. Build command: pip install -r requirements.txt
    4. Start command: python server.py
    5. Copy your .onrender.com URL into youtube_service.dart _backendUrl
"""

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import yt_dlp
import uvicorn

app = FastAPI(title="Unify Stream API")
app.add_middleware(CORSMiddleware, allow_origins=["*"])


def _extract(video_id: str) -> str | None:
    opts = {
        "format":       "bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio",
        "quiet":        True,
        "no_warnings":  True,
        # Don't download — info only
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(
            f"https://www.youtube.com/watch?v={video_id}",
            download=False,
        )

    # Direct url on the info dict (single-format result)
    url = info.get("url")
    if url:
        return url

    # Multi-format result — pick best audio-only
    formats = info.get("formats", [])
    audio = [
        f for f in formats
        if f.get("vcodec") in (None, "none")
        and f.get("url")
    ]
    if not audio:
        return None

    # Sort by bitrate descending
    audio.sort(
        key=lambda f: f.get("tbr") or f.get("abr") or 0,
        reverse=True,
    )

    # Prefer m4a for best device compatibility
    m4a = [f for f in audio if (f.get("ext") == "m4a" or
                                 "mp4" in (f.get("acodec") or ""))]
    return (m4a or audio)[0]["url"]


@app.get("/stream")
async def get_stream(id: str):
    """Return {url: "..."} for a YouTube video ID."""
    try:
        url = _extract(id)
        if url:
            return {"url": url, "status": "ok"}
        return JSONResponse({"error": "no audio stream found"}, status_code=404)
    except yt_dlp.utils.DownloadError as e:
        return JSONResponse({"error": str(e)}, status_code=403)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)
