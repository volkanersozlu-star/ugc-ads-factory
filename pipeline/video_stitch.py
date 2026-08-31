"""
Step 10-11: Upload local clips to fal.ai storage (to get public URLs),
then call fal.ai FFmpeg merge to stitch them into one final video.
Mirrors n8n 'Generate media using AI model1' node.
"""
import io
import requests
from pathlib import Path


FAL_STORAGE_URL = "https://fal.run/storage"
FAL_MERGE_URL = "https://fal.run/fal-ai/ffmpeg-api/merge-videos"


def upload_clip_to_fal(clip_path: Path, fal_api_key: str) -> str:
    """Upload a local clip file to fal.ai storage and return its public URL."""
    with open(clip_path, "rb") as f:
        data = f.read()

    resp = requests.post(
        FAL_STORAGE_URL,
        headers={
            "Authorization": f"Key {fal_api_key}",
            "Content-Type": "video/mp4",
        },
        data=data,
        timeout=120,
    )
    resp.raise_for_status()
    result = resp.json()
    url = result.get("url") or result.get("file_url")
    if not url:
        raise RuntimeError(f"fal.ai storage upload failed: {result}")
    return url


def stitch_clips(clip_paths: list[Path], fal_api_key: str, on_status=None) -> str:
    """Upload all clips then merge them. Returns URL of final stitched video."""
    public_urls = []
    for i, path in enumerate(clip_paths):
        if on_status:
            on_status(f"Uploading clip {i+1}/{len(clip_paths)} to fal.ai storage...")
        url = upload_clip_to_fal(path, fal_api_key)
        public_urls.append(url)

    if on_status:
        on_status("Stitching clips together with fal.ai FFmpeg...")

    resp = requests.post(
        FAL_MERGE_URL,
        headers={
            "Authorization": f"Key {fal_api_key}",
            "Content-Type": "application/json",
        },
        json={"video_urls": public_urls},
        timeout=600,
    )
    resp.raise_for_status()
    result = resp.json()

    video = result.get("video") or {}
    url = video.get("url") if isinstance(video, dict) else video
    if not url:
        url = result.get("url") or result.get("output", {}).get("url")
    if not url:
        raise RuntimeError(f"fal.ai merge returned no video URL: {result}")
    return url


def download_final_video(url: str) -> bytes:
    resp = requests.get(url, timeout=300)
    resp.raise_for_status()
    return resp.content
