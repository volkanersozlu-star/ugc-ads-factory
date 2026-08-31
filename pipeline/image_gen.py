"""
Step 1-4: Generate a realistic UGC reference image via Kie AI Nano Banana.
Mirrors the n8n 'Nano Banana Prompt Agent' + 'Generate UGC Image' + polling nodes.
"""
import os
import json
import requests
import anthropic

from utils.poller import poll, PollFailed, PollTimeout


KIE_BASE = "https://api.kie.ai/api/v1"

NANO_BANANA_SYSTEM = """You are an expert at crafting photorealistic AI image prompts for authentic UGC (User Generated Content) videos.

TASK: Convert the user's character description and setting into a complete Nano Banana Pro API JSON body that generates an ultra-realistic raw mobile selfie photo.

STRUCTURED PROMPT ELEMENTS (include ALL in your prompt string):

1. CAMERA & COMPOSITION:
   - "iPhone 15 Pro front camera selfie"
   - "9:16 vertical portrait orientation"
   - "close-up/Medium close up head and shoulders shot"
   - "35mm lens look, f/2.0 aperture"
   - "EXTREME shallow depth of field, heavy soft bokeh background"

2. SETTING & POSTURE (Analyze user input and adapt dynamically):
   - IF CAR: "Subject sitting in driver's seat of a car, phone positioned like a dash-mount or held casually, car interior and window, character looking toward camera."
   - IF WALKING (Indoors/Outdoors): "Subject walking, holding camera at arm's length (vlog style), dynamic posture, background elements completely blurred."
   - IF ROOM (Bedroom, Office, Bathroom): "Casual indoor environment, relaxed posture (sitting or standing), character looking toward camera."
   - IF OTHER: Apply natural UGC-style framing appropriate for the requested environment.

3. LIGHTING (critical for realism):
   - "Natural soft window light" OR "soft diffused daylight"
   - "Subtle rim light, no harsh shadows"
   - AVOID: "studio lighting", "flash", "ring light"

4. SUBJECT REALISM (anti-AI detection):
   - "Realistic skin texture with visible pores, subtle skin imperfections"
   - "Authentic facial expression, mid-conversation, natural hair"

5. IMPORTANT:
   - No iphone or mobile should be visible in the video.

OUTPUT: Return ONLY valid JSON (no markdown, no explanation):
{
  "prompt": "[Comprehensive prompt combining all elements above with the user's character description]",
  "model": "nano_banana_pro",
  "aspectRatio": "9:16",
  "resolution": "2k"
}"""


def build_image_prompt(character_desc: str, script: str, aspect_ratio: str, anthropic_api_key: str) -> dict:
    """Use Claude to construct the Nano Banana image generation prompt."""
    client = anthropic.Anthropic(api_key=anthropic_api_key)
    message = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=1024,
        system=NANO_BANANA_SYSTEM,
        messages=[
            {
                "role": "user",
                "content": f"Character Description:\n{character_desc}\n\nVideo Script image reference:\n{script}\n\nAspect_ratio:\n{aspect_ratio}\n\nGenerate the complete JSON for Nano Banana Pro API."
            }
        ]
    )
    text = message.content[0].text.strip()
    # Strip markdown code block if present
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text.strip())


def submit_image_task(prompt_data: dict, aspect_ratio: str, kie_api_key: str) -> str:
    """Submit image generation task to Kie AI. Returns task_id."""
    payload = {
        "model": "nano-banana-2",
        "callBackUrl": "https://your-domain.com/api/callback",
        "input": {
            "prompt": prompt_data["prompt"],
            "aspect_ratio": aspect_ratio,
            "resolution": "2K",
            "output_format": "png"
        }
    }
    resp = requests.post(
        f"{KIE_BASE}/jobs/createTask",
        json=payload,
        headers={"Authorization": f"Bearer {kie_api_key}"},
        timeout=30
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != 200:
        raise RuntimeError(f"Kie image submit failed: {data}")
    return data["data"]["taskId"]


def check_image_status(task_id: str, kie_api_key: str) -> dict:
    """Fetch current status of an image generation task."""
    resp = requests.get(
        f"{KIE_BASE}/jobs/recordInfo",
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


def poll_image_task(task_id: str, kie_api_key: str, on_tick=None) -> str:
    """Poll until image is ready. Returns the result image URL."""
    result = poll(
        fetch_fn=lambda: check_image_status(task_id, kie_api_key),
        success_check=_success,
        fail_check=_failed,
        interval_sec=30,
        timeout_sec=900,
        on_tick=on_tick,
    )
    data = result["data"]
    result_json = data.get("resultJson", "{}")
    if isinstance(result_json, str):
        result_json = json.loads(result_json)
    urls = result_json.get("resultUrls", [])
    if not urls:
        raise RuntimeError(f"No result URLs in image response: {data}")
    return urls[0]


def download_image(url: str) -> bytes:
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()
    return resp.content
