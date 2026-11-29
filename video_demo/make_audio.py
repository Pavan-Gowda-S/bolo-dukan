"""
Generate per-scene narration audio with edge-tts (Indian English + Kannada Kitchen TV voice)
plus a soft synthesized warm ambient background music bed.

Run: python video_demo/make_audio.py
"""
import asyncio
import math
import subprocess
import wave
import struct
from pathlib import Path
import edge_tts

HERE = Path(__file__).resolve().parent
AUDIO_DIR = HERE / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

VOICE_EN = "en-IN-NeerjaNeural"
VOICE_KN = "kn-IN-SapnaNeural"

# (id, voice, text) — matches our exact edited clip sequence!
SCENES = [
    ("01_intro", VOICE_EN,
     "Meet Bolo Dukaan, a voice-powered restaurant platform where every table talks to you. No app downloads, and zero expensive hardware."),
    ("02_portals", VOICE_EN,
     "Bolo Dukaan connects three portals in real time: one for the restaurant owner and cashier, one for the customer at the table, and one for the waiter and kitchen display."),
    ("03_signup", VOICE_EN,
     "Let's start with Portal One, the hotel owner. She opens Bolo Dukaan, clicks Create my restaurant, enters Dosa Corner, her email, and password, and creates her account in seconds."),
    ("04_setup", VOICE_EN,
     "Next is initial setup. She sets the number of tables, four chairs per table, selects her voice language, Kannada, Hindi, or English, adds guest Wi-Fi, and saves."),
    ("05_menu", VOICE_EN,
     "Instead of typing every dish, she simply uploads a photo of her hotel menu card. Bolo Dukaan automatically parses every dish, local name, and price into a live menu that she can edit anytime."),
    ("06_dashboard_3d", VOICE_EN,
     "Now she lands on the live dashboard. Four top cards show busy tables, pending requests, open bills, and today's revenue. Color-coded cards show every table's status, and with one click she switches to an interactive 3D floor view matching her restaurant layout."),
    ("07_staff_qr", VOICE_EN,
     "On the Staff page, she creates an account for Raju the waiter with a secure PIN. Then Bolo Dukaan generates ready-to-print QR cards for every table."),
    ("08_guest_scan", VOICE_EN,
     "Now switch to Portal Two, the customer. David sits at Table 5, scans the QR code, previews the menu with free Wi-Fi, and taps Start ordering. The table waits for quick staff confirmation."),
    ("09_waiter_approve", VOICE_EN,
     "Over on Portal Three, Raju logs in to the waiter portal, gets an instant alert for Table 5, and taps Approve."),
    ("10_guest_order", VOICE_EN,
     "David's ordering screen unlocks. He taps a dish to view nutrition details, tries Order by Budget for smart meal recommendations, or taps the mic to speak his order naturally. He places the order and calls the waiter for water."),
    ("11_waiter_accept", VOICE_EN,
     "Raju sees the water request and the new order, verifies each item with a check, and taps Accept to send it straight to the kitchen."),
    ("12_kitchen_tv", VOICE_KN,
     "ಟೇಬಲ್ 5. 1 ಫಿಲ್ಟರ್ ಕಾಫಿ, 1 ಮಸಾಲಾ ಚಹಾ, 1 ಬಾದಾಮಿ ಹಾಲು, 1 ಮಜ್ಜಿಗೆ."),
    ("12b_kitchen_explain", VOICE_EN,
     "On the no-touch Kitchen Display, the ticket appears immediately with a live timer and speaks the order aloud in Kannada so nothing is ever missed."),
    ("13_games", VOICE_EN,
     "While waiting for his food, David opens the built-in games right from his table, exploring private table trivia, Dosa Flip, Lucky Spin, Housie, Bill Roulette, and Table Quiz."),
    ("14_served_dash", VOICE_EN,
     "Moments later, Raju marks the food served, and the owner sees the live status update immediately on her dashboard and 3D floor."),
    ("15_bill_cashfree", VOICE_EN,
     "Ready to leave, David opens his bill, sees options to split with friends or share on WhatsApp, and taps Pay to launch Cashfree UPI checkout."),
    ("16_upi_sim", VOICE_EN,
     "David scans the UPI QR code from his phone. The payment clears instantly and Cashfree confirms the verified receipt."),
    ("17_report", VOICE_EN,
     "Back on the dashboard, the owner settles and frees Table 5, sees today's collection update, and exports the Daily Report as CSV or PDF."),
    ("18_outro", VOICE_EN,
     "Bolo Dukaan. From a printed menu card to a talking restaurant, in minutes."),
]


async def synth_all():
    for sid, voice, text in SCENES:
        out_mp3 = AUDIO_DIR / f"{sid}.mp3"
        rate = "+6%" if voice == VOICE_EN else "+0%"
        comm = edge_tts.Communicate(text, voice, rate=rate)
        await comm.save(str(out_mp3))
        dur = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(out_mp3)],
            text=True,
        ).strip()
        print(f"✓ {sid:22s} ({float(dur):5.2f}s)")


def make_ambient_wav(out_wav: Path, seconds: float = 260.0, sr: int = 44100):
    """Synthesize a soft, warm, royalty-free ambient pad chord progression."""
    # Warm Fmaj7 -> Dm9 -> Bbmaj7 -> Csus4 progression (16s loop)
    chords = [
        (174.61, 220.00, 261.63, 329.63),
        (146.83, 220.00, 261.63, 329.63),
        (116.54, 174.61, 220.00, 293.66),
        (130.81, 196.00, 233.08, 293.66),
    ]
    total = int(seconds * sr)
    loop_samples = int(16 * sr)
    chord_samples = loop_samples // len(chords)

    # Pre-render 16s seamless loop
    loop_buf = [0.0] * loop_samples
    for i in range(loop_samples):
        t = i / sr
        c_idx = (i // chord_samples) % len(chords)
        pos = (i % chord_samples) / chord_samples
        # smooth crossfade envelope per chord
        env = math.sin(math.pi * pos) ** 0.5
        val = 0.0
        for f in chords[c_idx]:
            val += math.sin(2 * math.pi * f * t) * 0.22 + math.sin(2 * math.pi * (f * 2) * t) * 0.04
        loop_buf[i] = val * env * 0.16

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        chunk = bytearray()
        for i in range(total):
            s = loop_buf[i % loop_samples]
            # gentle fade in / fade out
            if i < sr * 2:
                s *= i / (sr * 2)
            elif i > total - sr * 3:
                s *= max(0.0, (total - i) / (sr * 3))
            v = max(-32767, min(32767, int(s * 32767)))
            chunk += struct.pack("<h", v)
            if len(chunk) >= 65536:
                wf.writeframes(chunk)
                chunk.clear()
        if chunk:
            wf.writeframes(chunk)
    print(f"✓ ambient bed saved: {out_wav.name}")


if __name__ == "__main__":
    asyncio.run(synth_all())
    make_ambient_wav(AUDIO_DIR / "ambient_bed.wav")
