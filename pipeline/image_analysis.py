"""
Step 5: Analyze the reference image with GPT-4o-mini to extract visual details
for consistent video generation. Mirrors n8n 'Analyze UGC Image3' node.
"""
import base64
from pathlib import Path
import openai


def analyze_image(image_path: Path, openai_api_key: str) -> str:
    """Send the reference image to GPT-4o-mini vision and return the description."""
    client = openai.OpenAI(api_key=openai_api_key)

    image_bytes = image_path.read_bytes()
    b64 = base64.standard_b64encode(image_bytes).decode("utf-8")
    ext = image_path.suffix.lstrip(".").lower()
    media_type = f"image/{ext}" if ext in ("png", "jpg", "jpeg", "webp") else "image/png"

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{media_type};base64,{b64}",
                            "detail": "high"
                        }
                    },
                    {
                        "type": "text",
                        "text": (
                            "Analyze this UGC image in detail. Describe the subject's appearance "
                            "(age, ethnicity, hair, clothing), setting, lighting, mood, and composition. "
                            "Focus on details needed for video generation consistency."
                        )
                    }
                ]
            }
        ],
        max_tokens=500,
    )
    return response.choices[0].message.content
