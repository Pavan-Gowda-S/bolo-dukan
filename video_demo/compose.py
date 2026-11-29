"""
Bolo Dukaan — Video Composer
=============================
Takes the 10 WebM clips, converts them to MP4,
adds on-screen text cards between acts, and stitches them into one final video.

Run AFTER record_all.py:
    python video_demo/compose.py

Output: video_demo/BOLO_DUKAAN_DEMO.mp4

Requirements: ffmpeg in PATH
"""
import subprocess
import pathlib
import sys

HERE   = pathlib.Path(__file__).parent
CLIPS  = HERE / "clips"
OUT    = HERE / "BOLO_DUKAAN_DEMO.mp4"
MP4DIR = HERE / "mp4"
MP4DIR.mkdir(exist_ok=True)

# ── Clip metadata: (filename, title_card_text, duration_seconds) ──────────────
CLIPS_META = [
    ("clip_01_landing.webm",     None,                                             None),
    ("clip_02_setup.webm",       "🏪  OWNER PORTAL\nRestaurant Setup",             None),
    ("clip_03_menu_upload.webm", "📷  AI reads your paper menu",                   None),
    ("clip_04_dashboard.webm",   "📊  Dashboard · 3D Floor · Staff · QR Codes",   None),
    ("clip_05_guest.webm",       "📱  GUEST PORTAL\nScan → Browse → Order",        None),
    ("clip_06_waiter.webm",      "🧑  WAITER PORTAL\nApprove · Accept · Serve",    None),
    ("clip_07_kitchen.webm",     "📺  KITCHEN DISPLAY\nKannada voice alerts",      None),
    ("clip_08_games.webm",       "🎮  TABLE GAMES\nBill Roulette · Spin · Quiz",   None),
    ("clip_09_bill_pay.webm",    "💳  PAYMENT\nUPI via Cashfree",                  None),
    ("clip_10_report.webm",      "📄  DAILY REPORT\nOwner downloads CSV",          None),
]


def run(cmd: list[str], label: str = ""):
    print(f"  ffmpeg {label} ...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print("  STDERR:", result.stderr[-400:])
    return result.returncode == 0


def webm_to_mp4(src: pathlib.Path, dst: pathlib.Path) -> bool:
    """Convert a WebM clip to H.264 MP4 at 1280x800, 30fps."""
    if not src.exists():
        print(f"  ⚠  missing: {src.name}")
        return False
    return run([
        "ffmpeg", "-y", "-i", str(src),
        "-vf", "scale=1280:800,fps=30",
        "-c:v", "libx264", "-crf", "20", "-preset", "fast",
        "-pix_fmt", "yuv420p",
        "-an",   # no audio (browser recordings rarely have audio)
        str(dst),
    ], label=f"{src.name} → {dst.name}")


def make_title_card(text: str, dst: pathlib.Path, duration: float = 2.5):
    """Generate a dark title card with white centred text."""
    # escape for ffmpeg drawtext
    safe = text.replace(":", "\\:").replace("'", "\\'").replace("\n", "\n")
    lines = text.split("\n")
    # Build multi-line drawtext
    dt_parts = []
    y_start = 340 if len(lines) == 1 else 300
    for i, line in enumerate(lines):
        safe_line = line.replace(":", "\\:").replace("'", "\\'")
        y = y_start + i * 60
        size = 42 if i == 0 else 32
        dt_parts.append(
            f"drawtext=text='{safe_line}':fontsize={size}:fontcolor=white:"
            f"x=(w-text_w)/2:y={y}:fontfile='C\\:/Windows/Fonts/segoeui.ttf'"
        )
    vf = ",".join(dt_parts)
    return run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"color=c=0x0d0d0d:size=1280x800:rate=30",
        "-t", str(duration),
        "-vf", vf,
        "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
        "-an",
        str(dst),
    ], label=f"title card: {lines[0][:30]}")


def concat_mp4s(parts: list[pathlib.Path], dst: pathlib.Path) -> bool:
    """Write a concat list and stitch all parts."""
    list_file = HERE / "concat_list.txt"
    list_file.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in parts if p.exists()),
        encoding="utf-8",
    )
    return run([
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(list_file),
        "-c", "copy",
        str(dst),
    ], label="final concat")


def main():
    print("=== Bolo Dukaan Video Composer ===\n")

    parts: list[pathlib.Path] = []

    # --- intro title card ---
    intro = MP4DIR / "00_intro.mp4"
    make_title_card("BOLO DUKAAN\nEvery table, talking to you.", intro, duration=3.5)
    if intro.exists():
        parts.append(intro)

    for i, (clip_name, card_text, _) in enumerate(CLIPS_META):
        # title card before each clip (except clip 1 which follows the intro immediately)
        if card_text and i > 0:
            card_path = MP4DIR / f"{i:02d}_card.mp4"
            make_title_card(card_text, card_path)
            if card_path.exists():
                parts.append(card_path)

        # clip itself
        src  = CLIPS / clip_name
        dst  = MP4DIR / clip_name.replace(".webm", ".mp4")
        ok   = webm_to_mp4(src, dst)
        if ok:
            parts.append(dst)

    # --- outro ---
    outro = MP4DIR / "99_outro.mp4"
    make_title_card(
        "BOLO DUKAAN\nbolo-dukaan.onrender.com\nBuilt for every hotel. Every table.",
        outro, duration=4.0,
    )
    if outro.exists():
        parts.append(outro)

    print(f"\nStitching {len(parts)} segments ...")
    ok = concat_mp4s(parts, OUT)
    if ok and OUT.exists():
        size_mb = OUT.stat().st_size / 1_048_576
        print(f"\n✅  Done → {OUT}  ({size_mb:.1f} MB)")
    else:
        print("\n✗  Concat failed — individual MP4s are in", MP4DIR)


if __name__ == "__main__":
    main()
