"""
Steps 7-9: Generate one VEO3 clip per scene using Kie AI.
Uses FIRST_AND_LAST_FRAMES_2_VIDEO with the same reference image for both frames,
creating a seamless talking-head effect. Mirrors n8n 'HTTP Request12/13' + polling.
"""
import json
import requests

from pipeline.scene_generator import Scene
from utils.poller import poll


KIE_BASE = "https://api.kie.ai/api/v1"


def _build_veo_prompt(scene: Scene) -> str:
    return json.dumps({
        "script": scene.script,
        "visual_description": scene.visual_description,
        "movement": scene.movement,
        "audio_description": scene.audio_description,
        "duration_seconds": scene.duration_seconds,
    })


def submit_video_scene(scene: Scene, image_url: str, kie_api_key: str) -> str:
    """Submit one scene to VEO3 for video generation. Returns task_id."""
    payload = {
        "prompt": _build_veo_prompt(scene),
        "imageUrls": [image_url, image_url],
        "model": "veo3_fast",
        "aspect_ratio": "Auto",
        "generationType": "FIRST_AND_LAST_FRAMES_2_VIDEO",
    }
    resp = requests.post(
        f"{KIE_BASE}/veo/generate",
        json=payload,
        headers={"Authorization": f"Bearer {kie_api_key}"},
        timeout=30
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") not in (200, None) and "taskId" not in data.get("data", {}):
        raise RuntimeError(f"VEO3 submit failed: {data}")
    return data["data"]["taskId"]


def check_video_status(task_id: str, kie_api_key: str) -> dict:
    resp = requests.get(
        f"{KIE_BASE}/veo/record-info",
        params={"taskId": task_id},
        headers={"Authorization": f"Bearer {kie_api_key}"},
        timeout=30
    )
    resp.raise_for_status()
    return resp.json()


def _success(data: dict) -> bool:
    d = data.get("data", {})
    return d.get("successFlag") == 1 or d.get("state") == "success"


def _failed(data: dict) -> bool:
    d = data.get("data", {})
    return d.get("successFlag", 0) >= 2 or d.get("state") == "failed"


def poll_video_task(task_id: str, kie_api_key: str, on_tick=None) -> str:
    """Poll until video clip is ready. Returns the clip URL."""
    result = poll(
        fetch_fn=lambda: check_video_status(task_id, kie_api_key),
        success_check=_success,
        fail_check=_failed,
        interval_sec=60,
        timeout_sec=1800,
        on_tick=on_tick,
    )
    d = result["data"]
    response = d.get("response", {})
    urls = response.get("resultUrls", [])
    if not urls:
        raise RuntimeError(f"No video URLs in response: {d}")
    return urls[0]


def download_clip(url: str) -> bytes:
    resp = requests.get(url, timeout=120)
    resp.raise_for_status()
    return resp.content
