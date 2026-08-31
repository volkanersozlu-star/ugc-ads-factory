# UGC Ads Factory

**An end-to-end generative AI pipeline that turns a character brief and a script into a publish-ready UGC-style video ad — no camera, no actor, no manual editing.**

UGC Ads Factory orchestrates five independent AI services (Claude, GPT-4o-mini, VEO3, and Nano Banana image generation via Kie AI, plus fal.ai for assembly) behind a single structured workflow. It's built to demonstrate a core generalist-AI skill: chaining specialized models into one coherent, automated, and reusable creative-production system — not just calling one API, but designing the *pipeline* around it.

---

## What it does

Give it two things — a character/setting description and a full ad script — and it returns a finished, aspect-ratio-correct video ad:

1. **Prompt Engineering** — Claude turns the raw creative brief into a structured, model-ready image-generation prompt.
2. **Generative Image** — Kie AI (Nano Banana) generates a photorealistic reference character image from that prompt.
3. **AI Visual QA** — GPT-4o-mini analyzes the generated image and feeds a structured description back into the pipeline, closing the loop between *generation* and *understanding*.
4. **AI-Assisted Creative Decision-Making** — Claude Opus acts as the "creative director": it segments the full script into ~8-second scenes (the video model's generation window), assigning duration and sub-script per scene.
5. **Generative Video** — VEO3 renders each scene as an individual clip, referencing the same character image so identity stays consistent across scenes.
6. **Automated Assembly** — fal.ai stitches every clip into one final, downloadable video.

Every run is logged with a unique ID, its inputs, status, and outputs — so past generations are browsable in a **History** view instead of disappearing after one use.

---

## Why it's built this way

The interesting engineering problem here isn't "call an API" — it's **structured data flow between models that don't natively talk to each other**. Each stage's output has to become clean, model-ready input for the next:

- A free-text creative brief → a structured JSON image prompt
- A generated image → a structured visual description
- A long-form script → an array of scene objects (`{scene_number, script, duration_seconds}`)
- Independent video clips → one continuous asset

That's the actual skill being demonstrated: **prompt engineering + structured data contracts + workflow automation**, applied to a real generative-media pipeline, not a toy example.

---

## Architecture

```
app.py                     ← Streamlit UI + orchestration (run_pipeline)
├── pipeline/
│   ├── image_gen.py        ← builds prompt (Claude) → submits/polls/downloads (Kie AI)
│   ├── image_analysis.py   ← GPT-4o-mini image → structured description
│   ├── scene_generator.py  ← Claude Opus script → structured scene list (JSON)
│   ├── video_gen.py        ← submits/polls/downloads VEO3 clips per scene
│   └── video_stitch.py     ← uploads clips + merges via fal.ai
└── utils/
    ├── storage.py           ← per-run isolated directory + persisted JSON run metadata
    └── poller.py            ← shared async submit → poll → download job pattern
```

**Design principles:**

- **Provider-agnostic boundaries.** Every external AI service sits behind its own module. Swapping VEO3 for another video model, or Claude for another LLM, means touching one file — not the pipeline.
- **Async job pattern, reused everywhere.** Image and video generation are both long-running jobs (`submit → poll → download`); that pattern is abstracted once in `utils/poller.py` and reused across two completely different providers.
- **Failure isolation per stage.** Each of the 6 steps is wrapped independently — a single failed scene doesn't take down an otherwise-successful run; it's logged, skipped, and the rest of the video still gets stitched.
- **Stateful, auditable runs.** Every run gets a unique ID, an isolated output directory, and a JSON metadata record (status, inputs, final output path) — turning a one-shot script into a system with history and traceability.
- **No hardcoded secrets.** All four API keys (Kie AI, OpenAI, Anthropic, fal.ai) are read from environment variables / a local `.env`, never committed or embedded in code.

```mermaid
flowchart LR
    A[Character Brief + Script] --> B["Claude: Prompt Engineering"]
    B --> C["Kie AI / Nano Banana: Reference Image"]
    C --> D["GPT-4o-mini: Image Analysis"]
    D --> E["Claude Opus: Scene Segmentation"]
    E --> F["VEO3: Per-Scene Video Generation"]
    F --> G["fal.ai: Clip Stitching"]
    G --> H[Final Video + Run History]
```

---

## Tech stack

| Layer | Technology |
|---|---|
| UI / orchestration | Python, Streamlit |
| Prompt engineering & creative reasoning | Anthropic Claude, Claude Opus |
| Image understanding | OpenAI GPT-4o-mini |
| Generative image | Kie AI (Nano Banana) |
| Generative video | VEO3 (via Kie AI) |
| Video assembly | fal.ai |
| Data flow | Structured JSON contracts between every stage |
| Config / secrets | `python-dotenv`, environment variables only |

---

## Setup

```bash
git clone <repo>
cd "UGC ADS FACTORY"
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# fill in KIE_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY, FAL_API_KEY
streamlit run app.py
```

No key ever needs to be typed into code — the sidebar reads/writes them straight to your local `.env`.

---

## Output

- 9:16 (TikTok/Reels), 16:9 (YouTube), or 1:1 — selectable aspect ratio
- Downloadable final video + the generated reference image
- Full run history with status, inputs, and output per run
- Typical end-to-end run time: 15–30 minutes, zero manual editing
