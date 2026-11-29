"""
Phase 3 Final Video Assembler for Bolo Dukaan
============================================
1. Generates crisp translucent PNG HUD overlays (Portal pill top-left + Feature callout bottom)
   for every screen recording scene.
2. Trims/retimes each WebM clip (e.g., trims idle wait from Kitchen TV clip) to match
   the exact duration of its voiceover narration (+ breathing room).
3. Composites HUD overlays, encodes normalized 1920x1080 30fps H.264 segments with voiceover.
4. Concatenates all 18 segments + mixes warm ambient background music (-22 dB under voice).
5. Outputs: video_demo/BOLO_DUKAAN_FINAL_1080P.mp4

Run: python video_demo/build_final_video.py
"""
import json
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
CLIPS = HERE / "clips_v2"
MOTION = HERE / "motion"
AUDIO = HERE / "audio"
BUILD = HERE / "build"
HUD_DIR = BUILD / "huds"
SEG_DIR = BUILD / "segs"
OUT_FINAL = HERE / "BOLO_DUKAAN_FINAL_1080P.mp4"

for d in (BUILD, HUD_DIR, SEG_DIR):
    d.mkdir(parents=True, exist_ok=True)


def probe_dur(path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        text=True,
    ).strip()
    return float(out)


def load_font(size: int, bold: bool = True):
    candidates = (
        ["C:/Windows/Fonts/seguisb.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def make_hud_png(out_png: Path, portal_tag: str, portal_color: str, caption: str, sub: str):
    """Create a 1920x1080 transparent PNG with a sleek top-left Portal badge & bottom callout pill."""
    img = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    f_tag = load_font(20, True)
    f_cap = load_font(30, True)
    f_sub = load_font(21, False)

    # Top-left Portal Pill
    if portal_tag:
        bbox = draw.textbbox((0, 0), portal_tag, font=f_tag)
        tw = bbox[2] - bbox[0]
        pw, ph = tw + 44, 46
        px, py = 36, 28
        draw.rounded_rectangle([px, py, px + pw, py + ph], radius=23, fill=(14, 8, 26, 220), outline=portal_color, width=2)
        draw.ellipse([px + 14, py + 17, px + 26, py + 29], fill=portal_color)
        draw.text((px + 34, py + 23), portal_tag, fill="#FFFFFF", font=f_tag, anchor="lm")

    # Bottom Callout Banner (centered)
    if caption:
        b1 = draw.textbbox((0, 0), caption, font=f_cap)
        b2 = draw.textbbox((0, 0), sub, font=f_sub) if sub else (0, 0, 0, 0)
        bw = max(b1[2] - b1[0], b2[2] - b2[0]) + 72
        bw = max(bw, 520)
        bh = 94 if sub else 64
        bx = (1920 - bw) // 2
        by = 1080 - bh - 28
        draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=22, fill=(12, 7, 22, 225), outline=(255, 255, 255, 55), width=2)
        if sub:
            draw.text((960, by + 30), caption, fill="#FFD37D", font=f_cap, anchor="mm")
            draw.text((960, by + 66), sub, fill="#E2DAF2", font=f_sub, anchor="mm")
        else:
            draw.text((960, by + 32), caption, fill="#FFD37D", font=f_cap, anchor="mm")

    img.save(out_png, "PNG")


def run_ff(args: list[str], label: str):
    r = subprocess.run(["ffmpeg", "-y", *args], capture_output=True, text=True)
    if r.returncode != 0:
        print(f"✗ FFmpeg error on {label}:\n{r.stderr[-600:]}")
        raise RuntimeError(f"FFmpeg failed on {label}")


def join_audio(a1: Path, a2: Path, out: Path, gap: float = 0.35):
    run_ff(
        [
            "-i", str(a1), "-i", str(a2),
            "-filter_complex", f"[0:a]apad=pad_dur={gap}[a0];[a0][1:a]concat=n=2:v=0:a=1[out]",
            "-map", "[out]", "-ar", "44100", "-ac", "2", str(out),
        ],
        f"join {a1.name}+{a2.name}",
    )


# Scene pipeline specification:
# (seg_id, source_video, trim_start, trim_end_or_None, audio_files, portal_tag, portal_color, caption, sub)
SCENES = [
    ("01_intro", MOTION / "motion_01_intro.webm", 0, None, ["01_intro.mp3"],
     "", "#FF9F1C", "", ""),
    ("02_portals", MOTION / "motion_02_portals.webm", 0, None, ["02_portals.mp3"],
     "", "#2EE6A6", "", ""),
    ("03_signup", CLIPS / "clip_01_owner_signup.webm", 0, None, ["03_signup.mp3"],
     "PORTAL 1 · RESTAURANT OWNER", "#FF9F1C",
     "Step 1: Create Your Restaurant Account",
     "Landing page -> Create my restaurant -> Enter hotel name, email & password"),
    ("04_setup", CLIPS / "clip_02_owner_setup.webm", 0, None, ["04_setup.mp3"],
     "PORTAL 1 · RESTAURANT OWNER", "#FF9F1C",
     "Step 2: Initial Setup — Tables, Chairs & Languages",
     "Choose table count, chairs per table, voice language (Kannada / Hindi / English) & Wi-Fi"),
    ("05_menu", CLIPS / "clip_03_menu_upload_edit.webm", 0, None, ["05_menu.mp3"],
     "PORTAL 1 · RESTAURANT OWNER", "#FF9F1C",
     "Step 3: Snap Paper Menu Card -> Auto-Updated Digital Menu",
     "Upload hotel menu card photo -> AI parses dishes & prices -> Edit anytime"),
    ("06_dashboard_3d", CLIPS / "clip_04_dashboard_3d.webm", 0, None, ["06_dashboard_3d.mp3"],
     "PORTAL 1 · OWNER DASHBOARD", "#FF9F1C",
     "Live Command Center & Interactive 3D Restaurant Floor",
     "Real-time stats, color-coded table status legend, blueprint matching & 3D view"),
    ("07_staff_qr", CLIPS / "clip_05_staff_qr_setup.webm", 0, None, ["07_staff_qr.mp3"],
     "PORTAL 1 · STAFF & QR CODES", "#FF9F1C",
     "Create Waiter PINs & Print Table QR Codes",
     "Assign waiters to tables & generate ready-to-print QR cards with seat & Wi-Fi info"),
    ("08_guest_scan", CLIPS / "clip_06_guest_scan_wait.webm", 0, None, ["08_guest_scan.mp3"],
     "PORTAL 2 · CUSTOMER (DAVID)", "#2EE6A6",
     "David Scans Table 5 QR -> Instant Menu Preview",
     "No app install needed · Copy free Wi-Fi · Tap Start ordering"),
    ("09_waiter_approve", CLIPS / "clip_07_waiter_approve.webm", 0, None, ["09_waiter_approve.mp3"],
     "PORTAL 3 · WAITER (RAJU)", "#C084FC",
     "Waiter Logs In With PIN & Approves Table 5",
     "Stops prank orders from outside · Sound alert + one-tap approval"),
    ("10_guest_order", CLIPS / "clip_08_guest_voice_budget.webm", 0, None, ["10_guest_order.mp3"],
     "PORTAL 2 · CUSTOMER (DAVID)", "#2EE6A6",
     "Nutrition Info, Budget-Friendly Basket & Voice Ordering",
     "Explore calories & protein · Build order by budget · Speak order · Call waiter for water"),
    ("11_waiter_accept", CLIPS / "clip_09a_waiter_accept.webm", 0, None, ["11_waiter_accept.mp3"],
     "PORTAL 3 · WAITER (RAJU)", "#C084FC",
     "Waiter Clears Request & Sends Verified Order to Kitchen",
     "Read-back item checkboxes ensure 100% order accuracy"),
    ("12_kitchen_tv", CLIPS / "clip_09b_kitchen_display.webm", 17.2, None, ["12_kitchen_tv.mp3", "12b_kitchen_explain.mp3"],
     "PORTAL 3 · KITCHEN DISPLAY TV", "#C084FC",
     "No-Touch Kitchen Display + Live Kannada Voice Announcement",
     "Big readable tickets with live timers + automatic spoken kitchen alert"),
    ("13_games", CLIPS / "clip_10_games_explore.webm", 0, None, ["13_games.mp3"],
     "PORTAL 2 · BUILT-IN GAMES", "#2EE6A6",
     "Keep Guests Entertained: Arcade, Roulette, Housie, Spin & Quiz",
     "Private table trivia room, Dosa Flip, Lucky Spin, Housie, Bill Roulette & Table Quiz"),
    ("14_served_dash", CLIPS / "clip_11a_waiter_served.webm", 0, None, ["14_served_dash.mp3"],
     "PORTAL 3 -> PORTAL 1 SYNC", "#C084FC",
     "Raju Serves Food -> Live Status Syncs Everywhere",
     "One-tap Served updates the kitchen, customer & owner dashboard"),
    ("14b_owner_live", CLIPS / "clip_11b_owner_live_dashboard.webm", 0, None, ["14b_owner_live.mp3"],
     "PORTAL 1 · LIVE DASHBOARD", "#FF9F1C",
     "Owner Sees Served Status & Open Bills in Real Time",
     "Live table drawer + 3D floor view updated automatically"),
    ("15_bill_cashfree", CLIPS / "clip_12_bill_cashfree.webm", 0, None, ["15_bill_cashfree.mp3"],
     "PORTAL 2 · BILL & CHECKOUT", "#2EE6A6",
     "Request Bill, Split With Friends & Cashfree UPI Checkout",
     "Share itemized bill on WhatsApp, add tip, or launch Cashfree UPI"),
    ("16_upi_sim", MOTION / "motion_03_upi_sim.webm", 0, None, ["16_upi_sim.mp3"],
     "", "#2EE6A6", "", ""),
    ("17_report", CLIPS / "clip_13_dashboard_report.webm", 0, None, ["17_report.mp3"],
     "PORTAL 1 · SETTLEMENT & REPORT", "#FF9F1C",
     "Instant Paid Update + Daily Report (CSV & PDF)",
     "Settle & free table in one tap · Export complete daily sales & item breakdown"),
    ("18_outro", MOTION / "motion_04_outro.webm", 0, None, ["18_outro.mp3"],
     "", "#FF9F1C", "", ""),
]


def main():
    print("=== Building Bolo Dukaan Final Demo Video ===\n")
    seg_files: list[Path] = []

    for idx, (sid, src_vid, t_start, t_end, auds, tag, col, cap, sub) in enumerate(SCENES):
        if not src_vid.exists():
            raise FileNotFoundError(f"Missing clip: {src_vid}")

        # Prepare audio file for this segment
        seg_audio = None
        if len(auds) == 1:
            seg_audio = AUDIO / auds[0]
        elif len(auds) == 2:
            seg_audio = BUILD / f"{sid}_joined.wav"
            join_audio(AUDIO / auds[0], AUDIO / auds[1], seg_audio, gap=0.3)

        raw_dur = probe_dur(src_vid)
        eff_end = t_end if t_end else raw_dur
        clip_dur = max(1.0, eff_end - t_start)

        if seg_audio and seg_audio.exists():
            aud_dur = probe_dur(seg_audio)
            target_dur = max(aud_dur + 0.7, 3.0)
        else:
            # Visual-only continuation segment (e.g. 14b)
            target_dur = min(clip_dur, 6.0)

        # Compute speed factor so video matches target narration duration smoothly
        speed_factor = target_dur / clip_dur
        # Keep motion cards unstretched or lightly padded instead of weird speed
        is_motion = src_vid.parent == MOTION
        if is_motion:
            speed_factor = target_dur / clip_dur

        vf_parts = []
        if t_start > 0 or t_end is not None:
            # Handled via -ss / -t input flags
            pass
        vf_parts.append(f"setpts=PTS*{speed_factor:.5f}")
        vf_parts.append("scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1")

        hud_png = None
        if tag or cap:
            hud_png = HUD_DIR / f"{sid}.png"
            make_hud_png(hud_png, tag, col, cap, sub)

        out_seg = SEG_DIR / f"{idx:02d}_{sid}.mp4"
        in_args = []
        if t_start > 0:
            in_args += ["-ss", f"{t_start:.2f}"]
        if t_end is not None:
            in_args += ["-t", f"{clip_dur:.2f}"]
        in_args += ["-i", str(src_vid)]

        if hud_png:
            in_args += ["-loop", "1", "-t", f"{target_dur:.2f}", "-i", str(hud_png)]

        if seg_audio:
            in_args += ["-i", str(seg_audio)]
            aud_idx = 2 if hud_png else 1
            filter_v = f"[0:v]{','.join(vf_parts)}[vbase]"
            if hud_png:
                filter_v += ";[vbase][1:v]overlay=0:0:shortest=1[vout]"
            else:
                filter_v += ";[vbase]null[vout]"
            filter_a = f"[{aud_idx}:a]aresample=44100,apad=whole_dur={target_dur:.2f}[aout]"
            cmd = [
                *in_args,
                "-filter_complex", f"{filter_v};{filter_a}",
                "-map", "[vout]", "-map", "[aout]",
                "-t", f"{target_dur:.2f}",
                "-r", "30", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                str(out_seg),
            ]
        else:
            # Silent audio track so concat has uniform audio streams
            filter_v = f"[0:v]{','.join(vf_parts)}[vbase]"
            if hud_png:
                filter_v += ";[vbase][1:v]overlay=0:0:shortest=1[vout]"
            else:
                filter_v += ";[vbase]null[vout]"
            cmd = [
                *in_args,
                "-f", "lavfi", "-t", f"{target_dur:.2f}", "-i", "anullsrc=r=44100:cl=stereo",
                "-filter_complex", filter_v,
                "-map", "[vout]", "-map", f"{2 if hud_png else 1}:a",
                "-t", f"{target_dur:.2f}",
                "-r", "30", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                str(out_seg),
            ]

        run_ff(cmd, sid)
        seg_files.append(out_seg)
        print(f"  ✓ {out_seg.name:30s} ({target_dur:5.2f}s, {speed_factor:.2f}x)")

    # Concatenate all video+voice segments
    concat_txt = BUILD / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files), encoding="utf-8")
    voiced_mp4 = BUILD / "voiced_only.mp4"
    run_ff(["-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(voiced_mp4)], "concat voiced")

    total_dur = probe_dur(voiced_mp4)
    print(f"\nTotal assembled duration: {total_dur:.2f}s — mixing ambient music & mastering audio...")

    # Mix soft ambient music under voice + loudnorm (-14 LUFS) + faststart
    amb_wav = AUDIO / "ambient_bed.wav"
    run_ff(
        [
            "-i", str(voiced_mp4),
            "-stream_loop", "-1", "-i", str(amb_wav),
            "-filter_complex",
            f"[0:a]loudnorm=I=-15:TP=-1.5:LRA=11[vox];"
            f"[1:a]atrim=0:{total_dur:.2f},volume=0.14[mus];"
            f"[vox][mus]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            "-movflags", "+faststart",
            str(OUT_FINAL),
        ],
        "final master mix",
    )
    print(f"\n✅ FINAL VIDEO READY → {OUT_FINAL} ({OUT_FINAL.stat().st_size / 1048576:.2f} MB)")


if __name__ == "__main__":
    main()
