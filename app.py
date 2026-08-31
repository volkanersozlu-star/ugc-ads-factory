"""
UGC Ads Factory — Local Streamlit App
Replicates the n8n pipeline: image gen → analysis → scenes → VEO3 clips → stitch
"""
import os
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv, set_key

load_dotenv(override=False)

ENV_PATH = Path(__file__).parent / ".env"

st.set_page_config(
    page_title="UGC Ads Factory",
    page_icon="🎬",
    layout="wide",
)


def run_pipeline(
    character_desc, script, aspect_ratio,
    kie_key, openai_key, anthropic_key, fal_key,
):
    from utils.storage import generate_run_id, make_run_dir, save_bytes, save_run_meta
    from pipeline.image_gen import build_image_prompt, submit_image_task, poll_image_task, download_image
    from pipeline.image_analysis import analyze_image
    from pipeline.scene_generator import generate_scenes
    from pipeline.video_gen import submit_video_scene, poll_video_task, download_clip
    from pipeline.video_stitch import stitch_clips, download_final_video

    run_id = generate_run_id()
    run_dir = make_run_dir(run_id)

    meta = {
        "run_id": run_id,
        "created_at": time.time(),
        "character_desc": character_desc[:120],
        "script_preview": script[:120],
        "aspect_ratio": aspect_ratio,
        "status": "running",
        "final_video": None,
    }
    save_run_meta(run_id, meta)
    st.markdown(f"**Run ID:** `{run_id}`")

    # Step 1 ── Build Nano Banana prompt with Claude
    with st.status("Step 1/6 — Building image prompt with Claude...", expanded=True) as s1:
        try:
            prompt_data = build_image_prompt(character_desc, script, aspect_ratio, anthropic_key)
            s1.update(label="Step 1/6 — Image prompt ready ✓", state="complete")
        except Exception as e:
            s1.update(label=f"Step 1 failed: {e}", state="error")
            meta["status"] = "failed"; save_run_meta(run_id, meta); return

    # Step 2 ── Submit image task to Kie AI
    with st.status("Step 2/6 — Submitting image generation to Kie AI...", expanded=True) as s2:
        try:
            img_task_id = submit_image_task(prompt_data, aspect_ratio, kie_key)
            st.write(f"Task ID: `{img_task_id}`")
            s2.update(label="Step 2/6 — Image task submitted ✓", state="complete")
        except Exception as e:
            s2.update(label=f"Step 2 failed: {e}", state="error")
            meta["status"] = "failed"; save_run_meta(run_id, meta); return

    # Step 3 ── Poll image + download
    with st.status("Step 3/6 — Generating reference image (polls every 30s)...", expanded=True) as s3:
        tick_ph = st.empty()
        def on_img_tick(data, elapsed):
            state = data.get("data", {}).get("state", "...")
            tick_ph.write(f"Status: `{state}` — {elapsed:.0f}s elapsed")
        try:
            image_url = poll_image_task(img_task_id, kie_key, on_tick=on_img_tick)
            img_bytes = download_image(image_url)
            img_path = run_dir / "reference.png"
            save_bytes(img_path, img_bytes)
            st.image(str(img_path), caption="Reference image", width=250)
            s3.update(label="Step 3/6 — Reference image ready ✓", state="complete")
        except Exception as e:
            s3.update(label=f"Step 3 failed: {e}", state="error")
            meta["status"] = "failed"; save_run_meta(run_id, meta); return

    # Step 4 ── Analyze image with GPT-4o-mini
    with st.status("Step 4/6 — Analyzing image with GPT-4o-mini...", expanded=True) as s4:
        try:
            image_analysis = analyze_image(img_path, openai_key)
            with st.expander("Image analysis"):
                st.write(image_analysis)
            s4.update(label="Step 4/6 — Image analyzed ✓", state="complete")
        except Exception as e:
            s4.update(label=f"Step 4 failed: {e}", state="error")
            meta["status"] = "failed"; save_run_meta(run_id, meta); return

    # Step 5 ── Generate scene scripts with Claude Opus
    with st.status("Step 5/6 — Splitting script into scenes with Claude Opus...", expanded=True) as s5:
        try:
            scenes = generate_scenes(character_desc, image_analysis, script, anthropic_key)
            st.write(f"Generated **{len(scenes)} scenes**")
            for sc in scenes:
                preview = sc.script if len(sc.script) <= 80 else sc.script[:80] + "..."
                st.markdown(f"**Scene {sc.scene_number}** ({sc.duration_seconds}s): {preview}")
            s5.update(label=f"Step 5/6 — {len(scenes)} scenes created ✓", state="complete")
        except Exception as e:
            s5.update(label=f"Step 5 failed: {e}", state="error")
            meta["status"] = "failed"; save_run_meta(run_id, meta); return

    # Step 6 ── Generate VEO3 clips (sequential to avoid rate limits)
    with st.status(
        f"Step 6/6 — Generating {len(scenes)} clips with VEO3 (polls every 60s)...",
        expanded=True,
    ) as s6:
        clip_paths = []
        failed_scenes = []

        for sc in scenes:
            st.write(f"Submitting scene {sc.scene_number}/{len(scenes)}...")
            try:
                vid_task_id = submit_video_scene(sc, image_url, kie_key)
                st.write(f"  Task: `{vid_task_id}`")
            except Exception as e:
                st.error(f"  Scene {sc.scene_number} submit error: {e}")
                failed_scenes.append(sc.scene_number)
                continue

            scene_tick = st.empty()
            scene_no = sc.scene_number
            def make_tick(ph, n):
                def _tick(data, elapsed):
                    state = data.get("data", {}).get("state", "...")
                    ph.write(f"  Scene {n}: `{state}` — {elapsed:.0f}s")
                return _tick

            try:
                clip_url = poll_video_task(vid_task_id, kie_key, on_tick=make_tick(scene_tick, scene_no))
                clip_bytes = download_clip(clip_url)
                clip_path = run_dir / f"scene_{sc.scene_number:02d}.mp4"
                save_bytes(clip_path, clip_bytes)
                clip_paths.append(clip_path)
                scene_tick.empty()
                st.video(str(clip_path))
                st.success(f"  Scene {sc.scene_number} complete")
            except Exception as e:
                st.error(f"  Scene {sc.scene_number} failed: {e}")
                failed_scenes.append(sc.scene_number)

        if not clip_paths:
            s6.update(label="Step 6 failed — no clips generated", state="error")
            meta["status"] = "failed"; save_run_meta(run_id, meta); return

        if failed_scenes:
            st.warning(f"Scenes {failed_scenes} failed — stitching {len(clip_paths)} clips")

        s6.update(
            label=f"Step 6/6 — {len(clip_paths)}/{len(scenes)} clips ready ✓",
            state="complete",
        )

    # Stitch ── Upload clips to fal.ai and merge
    with st.status("Stitching clips into final video via fal.ai...", expanded=True) as s_stitch:
        stitch_ph = st.empty()
        try:
            final_url = stitch_clips(
                clip_paths, fal_key,
                on_status=lambda msg: stitch_ph.write(msg),
            )
            final_bytes = download_final_video(final_url)
            final_path = run_dir / "final.mp4"
            save_bytes(final_path, final_bytes)
            s_stitch.update(label="Stitching complete ✓", state="complete")
        except Exception as e:
            s_stitch.update(label=f"Stitch failed: {e}", state="error")
            meta["status"] = "failed"; save_run_meta(run_id, meta); return

    # ── Final output
    st.balloons()
    st.success("Video generated successfully!")
    st.subheader("Final Video")
    st.video(str(final_path))

    col1, col2 = st.columns(2)
    with col1:
        st.download_button(
            "⬇ Download final.mp4",
            data=final_path.read_bytes(),
            file_name=f"ugc_ad_{run_id}.mp4",
            mime="video/mp4",
        )
    with col2:
        st.download_button(
            "⬇ Download reference.png",
            data=img_path.read_bytes(),
            file_name=f"reference_{run_id}.png",
            mime="image/png",
        )

    meta["status"] = "completed"
    meta["final_video"] = str(final_path)
    save_run_meta(run_id, meta)


# ── Sidebar — API keys ────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🎬 UGC Ads Factory")
    st.caption("AI-powered UGC video ad generator")
    st.divider()
    st.subheader("API Keys")

    kie_key = st.text_input("Kie AI Key", value=os.getenv("KIE_API_KEY", ""), type="password")
    openai_key = st.text_input("OpenAI Key", value=os.getenv("OPENAI_API_KEY", ""), type="password")
    anthropic_key = st.text_input("Anthropic Key", value=os.getenv("ANTHROPIC_API_KEY", ""), type="password")
    fal_key = st.text_input("fal.ai Key", value=os.getenv("FAL_API_KEY", ""), type="password")

    if st.button("Save Keys to .env"):
        ENV_PATH.touch(exist_ok=True)
        set_key(str(ENV_PATH), "KIE_API_KEY", kie_key)
        set_key(str(ENV_PATH), "OPENAI_API_KEY", openai_key)
        set_key(str(ENV_PATH), "ANTHROPIC_API_KEY", anthropic_key)
        set_key(str(ENV_PATH), "FAL_API_KEY", fal_key)
        st.success("Keys saved!")

    st.divider()
    keys_ok = all([kie_key, openai_key, anthropic_key, fal_key])
    if keys_ok:
        st.success("All keys configured")
    else:
        missing = [k for k, v in {"Kie AI": kie_key, "OpenAI": openai_key,
                                   "Anthropic": anthropic_key, "fal.ai": fal_key}.items() if not v]
        st.warning(f"Missing: {', '.join(missing)}")


# ── Main tabs ─────────────────────────────────────────────────────────────────
tab_create, tab_history = st.tabs(["Create Video", "History"])

with tab_create:
    st.header("Create UGC Video Ad")

    col_left, col_right = st.columns([3, 2])
    with col_left:
        character_desc = st.text_area(
            "Character / Setting Description",
            placeholder=(
                "Example: A 28-year-old Latina woman with long dark curly hair, "
                "wearing a casual white t-shirt, sitting in a bright home office "
                "with a bookshelf behind her, natural window light from the left."
            ),
            height=160,
        )
        script = st.text_area(
            "Script",
            placeholder=(
                "Write the full script the person should say.\n"
                "It will be automatically split into 8-second scenes (~20-27 words each).\n\n"
                "Example:\n"
                "I had been struggling with tax debt for years and I didn't know where to turn. "
                "Every time I moved, the IRS found me. Then a friend told me about this tax relief "
                "program and I couldn't believe how easy it was to get started..."
            ),
            height=220,
        )

    with col_right:
        aspect_ratio = st.selectbox(
            "Aspect Ratio",
            options=["9:16", "16:9", "1:1"],
            index=0,
            help="9:16 = TikTok/Reels (recommended), 16:9 = YouTube, 1:1 = Square",
        )
        st.info(
            "**Pipeline steps:**\n"
            "1. Claude builds image prompt\n"
            "2. Kie AI generates photo (Nano Banana)\n"
            "3. GPT-4o-mini analyzes photo\n"
            "4. Claude Opus splits script into scenes\n"
            "5. VEO3 generates one clip per scene\n"
            "6. fal.ai stitches clips into final video\n\n"
            "**Typical run time:** 15–30 minutes"
        )

    st.divider()
    btn_disabled = not keys_ok or not character_desc.strip() or not script.strip()
    if st.button("▶  Generate Video", type="primary", disabled=btn_disabled, use_container_width=True):
        run_pipeline(
            character_desc=character_desc,
            script=script,
            aspect_ratio=aspect_ratio,
            kie_key=kie_key,
            openai_key=openai_key,
            anthropic_key=anthropic_key,
            fal_key=fal_key,
        )

with tab_history:
    st.header("Past Runs")
    from utils.storage import list_runs
    runs = list_runs()
    if not runs:
        st.info("No runs yet. Create your first video in the Create tab.")
    else:
        for run in runs:
            label = f"{run.run_id}  |  {run.status.upper()}  |  {run.aspect_ratio}"
            with st.expander(label, expanded=False):
                st.write(f"**Created:** {time.strftime('%Y-%m-%d %H:%M', time.localtime(run.created_at))}")
                st.write(f"**Character:** {run.character_desc}")
                st.write(f"**Script preview:** {run.script_preview}...")

                if run.final_video:
                    fp = Path(run.final_video)
                    if fp.exists():
                        st.video(str(fp))
                        st.download_button(
                            "⬇ Download",
                            data=fp.read_bytes(),
                            file_name=f"ugc_ad_{run.run_id}.mp4",
                            mime="video/mp4",
                            key=f"dl_{run.run_id}",
                        )
                    else:
                        st.warning("Video file not found locally.")
                elif run.status != "completed":
                    st.write(f"Status: {run.status}")
