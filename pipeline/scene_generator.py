"""
Step 6: Split the user script into ordered 8-second scenes with consistent
visual descriptions and movement prompts via Claude Opus.
Mirrors n8n 'Generate Scene Scripts3' agent node.
"""
import json
from dataclasses import dataclass
from typing import Optional
import anthropic


SCENE_SYSTEM = """You are an expert Creative Director and Scriptwriter for AI-generated "talking photo" video sequences.

CRITICAL GOAL
Your task is to take a reference image analysis and user instructions (script/requirements) and turn them into a structured series of video scenes.

VISUAL CONSISTENCY (Non-negotiable)
1. The entire video is generated from ONE static reference image.
2. The `visual_description` for EVERY scene must be IDENTICAL.
3. Use the provided image analysis to create a concise (max 300 characters) static visual description. Add: "iPhone UGC style, slightly grainy, authentic speaking gestures".

SCENE GENERATION LOGIC
1. Split the script into logical segments of approximately 20-27 words (roughly 8 seconds of speech).
2. Output a JSON object containing a "scenes" array.

SCENE STRUCTURE RULES
Each object in the `scenes` array must include:
- `scene_number`: Sequential integer starting at 1.
- `script`: The spoken text for that specific 8-second segment.
- `visual_description`: The identical string described above.
- `audio_description`: "No background noise"
- `duration_seconds`: Always 8.

DYNAMIC MOVEMENT LOGIC (Crucial for Video AI):
Analyze the setting from the image analysis and assign the appropriate `movement` string for EVERY scene:
- IF CAR INTERIOR: "natural head movements while talking, slight camera vibration from car idling, blurred scenery passing subtly in the windows."
- IF WALKING (Outdoors/Indoors): "continuous forward walking motion, subject holding camera vlog-style, natural camera bounce matching footsteps, heavily blurred background passing by smoothly."
- IF STATIC ROOM (Bedroom/Office/Couch): "natural subtle body movement, slight handheld camera drift, expressive facial gestures, static blurred background."
- IF OTHER: Deduce the natural physics of the scene and write a brief, cohesive motion prompt.

SCRIPT RULES FOR AUTHENTICITY:
- Conversational tone, not salesy
- NO stage directions like [smiles] or [nods] in the script text.

OUTPUT: Return ONLY valid JSON:
{
  "scenes": [
    {
      "scene_number": 1,
      "script": "The spoken text...",
      "visual_description": "Static description of the person...",
      "audio_description": "No background noise",
      "movement": "Dynamic motion instructions based on the identified environment...",
      "duration_seconds": 8
    }
  ]
}"""


@dataclass
class Scene:
    scene_number: int
    script: str
    visual_description: str
    audio_description: str
    movement: str
    duration_seconds: int


def generate_scenes(
    character_desc: str,
    image_analysis: str,
    script: str,
    anthropic_api_key: str,
) -> list[Scene]:
    """Call Claude Opus to split the script into scenes. Returns list of Scene."""
    client = anthropic.Anthropic(api_key=anthropic_api_key)

    user_msg = (
        f"Image Prompt:\n{character_desc}\n\n"
        f"Generated Image Analysis:\n{image_analysis}\n\n"
        f"User Script:\n{script}\n\n"
        "Create video scenes from this script."
    )

    message = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=4096,
        system=SCENE_SYSTEM,
        messages=[{"role": "user", "content": user_msg}]
    )

    text = message.content[0].text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    data = json.loads(text.strip())

    scenes = []
    for s in data["scenes"]:
        scenes.append(Scene(
            scene_number=s["scene_number"],
            script=s["script"],
            visual_description=s["visual_description"],
            audio_description=s.get("audio_description", "No background noise"),
            movement=s["movement"],
            duration_seconds=s.get("duration_seconds", 8),
        ))
    return scenes
