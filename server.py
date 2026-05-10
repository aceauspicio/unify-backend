from typing import Optional
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import yt_dlp, uvicorn, os, tempfile, atexit

app = FastAPI(title="Unify Stream API")
app.add_middleware(CORSMiddleware, allow_origins=["*"])

# Secret file path (Render Secret Files feature)
_SECRET_FILE = "/etc/secrets/youtube_cookies.txt"
_cookie_file: Optional[str] = None

def _init_cookies():
    global _cookie_file

    # 1. Try Render secret file (recommended — no size limit)
    if os.path.exists(_SECRET_FILE):
        _cookie_file = _SECRET_FILE
        print(f"Cookies loaded from secret file ✓")
        return

    # 2. Fallback: env var (for local testing with small cookie files)
    content = os.environ.get("YOUTUBE_COOKIES", "").strip()
    if content:
        f = tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False)
        f.write(content)
        f.close()
        _cookie_file = f.name
        print(f"Cookies loaded from env var ✓")
        return

    print("WARNING: No cookies found — bot detection may block requests")

_init_cookies()


def _extract(video_id: str) -> Optional[str]:
    opts = {
        "format":      "bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio",
        "quiet":       True,
        "no_warnings": True,
    }
    if _cookie_file:
        opts["cookiefile"] = _cookie_file

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(
            f"https://www.youtube.com/watch?v={video_id}",
            download=False,
        )

    url = info.get("url")
    if url:
        return url

    formats = info.get("formats", [])
    audio = [f for f in formats
             if f.get("vcodec") in (None, "none") and f.get("url")]
    if not audio:
        return None
    audio.sort(key=lambda f: f.get("tbr") or f.get("abr") or 0, reverse=True)
    m4a = [f for f in audio if f.get("ext") == "m4a"]
    return (m4a or audio)[0]["url"]


@app.get("/stream")
async def get_stream(id: str):
    try:
        url = _extract(id)
        if url:
            return {"url": url, "status": "ok"}
        return JSONResponse({"error": "no stream found"}, status_code=404)
    except yt_dlp.utils.DownloadError as e:
        return JSONResponse({"error": str(e)}, status_code=403)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.get("/health")
def health():
    return {"status": "ok", "cookies": _cookie_file is not None}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)
