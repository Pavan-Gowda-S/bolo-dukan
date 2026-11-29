"""
Render 3D & animated motion-graphic clips at 1920x1080 for Bolo Dukaan demo:
  1. motion_01_intro.webm   - 3D dark restaurant hero & title reveal
  2. motion_02_portals.webm - Animated 3D Three-Portals architecture card
  3. motion_03_upi_sim.webm - Cashfree UPI QR + phone scan + payment clearance simulation
  4. motion_04_outro.webm   - 3D wrap-up CTA card

Run: python video_demo/make_motion_cards.py
"""
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE / "motion"
OUT.mkdir(parents=True, exist_ok=True)
W, H = 1920, 1080

COMMON_HEAD = """<!doctype html>
<html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,600..700;1,9..144,600&family=Plus+Jakarta+Sans:wght@500;700;800&family=Noto+Sans+Kannada:wght@600;700&display=swap" rel="stylesheet">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1920px; height: 1080px; overflow: hidden;
    background: radial-gradient(circle at 25% 20%, #24103e 0%, #0d0618 55%, #07030f 100%);
    color: #f7f3ff; font-family: 'Plus Jakarta Sans', 'Noto Sans Kannada', sans-serif;
    position: relative;
  }
  .orb { position: absolute; border-radius: 50%; filter: blur(90px); opacity: 0.45; }
  .o1 { width: 520px; height: 520px; background: #ff6b00; left: -120px; top: -100px; animation: drift 6s ease-in-out infinite alternate; }
  .o2 { width: 600px; height: 600px; background: #7c3aed; right: -140px; bottom: -160px; animation: drift 7s ease-in-out infinite alternate-reverse; }
  .o3 { width: 380px; height: 380px; background: #2ee6a6; left: 45%; top: 55%; opacity: 0.22; animation: drift 8s ease-in-out infinite alternate; }
  @keyframes drift { from { transform: translate(0,0) scale(1); } to { transform: translate(40px,-30px) scale(1.08); } }
  .center { position: relative; z-index: 2; width: 100%; height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 80px; }
</style>
"""

HTML_INTRO = COMMON_HEAD + """
<style>
  .badge {
    padding: 10px 24px; border-radius: 999px;
    border: 1px solid rgba(255,193,69,0.45); background: rgba(255,193,69,0.12);
    color: #ffd37d; font-weight: 700; letter-spacing: 0.14em; font-size: 20px;
    text-transform: uppercase; opacity: 0; animation: pop 0.7s 0.2s cubic-bezier(.22,1,.36,1) forwards;
  }
  h1 {
    font-family: 'Fraunces', serif; font-size: 112px; line-height: 1.05;
    margin-top: 28px; text-align: center;
    opacity: 0; animation: pop 0.8s 0.5s cubic-bezier(.22,1,.36,1) forwards;
  }
  h1 span { color: #ff7a59; font-style: italic; }
  .sub {
    font-size: 36px; color: #cfc5e6; margin-top: 26px; text-align: center;
    opacity: 0; animation: pop 0.8s 0.9s cubic-bezier(.22,1,.36,1) forwards;
  }
  .pills {
    display: flex; gap: 22px; margin-top: 44px;
    opacity: 0; animation: pop 0.8s 1.3s cubic-bezier(.22,1,.36,1) forwards;
  }
  .pill {
    padding: 16px 28px; border-radius: 18px;
    background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.16);
    font-size: 24px; font-weight: 700; backdrop-filter: blur(12px);
  }
  .kn { font-family: 'Noto Sans Kannada', sans-serif; color: #2ee6a6; }
  @keyframes pop { from { opacity: 0; transform: translateY(28px) scale(0.96); } to { opacity: 1; transform: translateY(0) scale(1); } }
</style></head>
<body>
  <div class="orb o1"></div><div class="orb o2"></div><div class="orb o3"></div>
  <div class="center">
    <div class="badge">FOR RESTAURANTS &bull; ಹೋಟೆಲ್ಗಳಿಗೆ</div>
    <h1>Bolo <span>Dukaan</span></h1>
    <div class="sub">Every table, talking to you &mdash; in <span class="kn">ಕನ್ನಡ</span>, Hindi &amp; English</div>
    <div class="pills">
      <div class="pill">📱 Scan Table QR</div>
      <div class="pill">🎙️ Voice Ordering</div>
      <div class="pill">📺 Live Kitchen TV</div>
      <div class="pill">💳 Cashfree UPI</div>
    </div>
  </div>
</body></html>
"""

HTML_PORTALS = COMMON_HEAD + """
<style>
  .title { font-family: 'Fraunces', serif; font-size: 68px; margin-bottom: 14px; text-align: center;
    opacity: 0; animation: up 0.6s 0.1s ease-out forwards; }
  .sub { font-size: 28px; color: #bfb5d9; margin-bottom: 54px; text-align: center;
    opacity: 0; animation: up 0.6s 0.3s ease-out forwards; }
  .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 36px; width: 100%; max-width: 1640px; perspective: 1400px; }
  .card {
    background: linear-gradient(155deg, rgba(255,255,255,0.11), rgba(255,255,255,0.03));
    border: 1px solid rgba(255,255,255,0.18); border-radius: 30px; padding: 42px 34px;
    box-shadow: 0 36px 70px rgba(0,0,0,0.55); transform-style: preserve-3d;
    opacity: 0;
  }
  .c1 { animation: cardIn1 0.8s 0.5s cubic-bezier(.22,1,.36,1) forwards; border-top: 5px solid #ff9f1c; }
  .c2 { animation: cardIn2 0.8s 1.0s cubic-bezier(.22,1,.36,1) forwards; border-top: 5px solid #2ee6a6; }
  .c3 { animation: cardIn3 0.8s 1.5s cubic-bezier(.22,1,.36,1) forwards; border-top: 5px solid #a855f7; }
  .num { font-size: 18px; font-weight: 800; letter-spacing: 0.14em; text-transform: uppercase; opacity: 0.75; }
  .ico { font-size: 68px; margin: 18px 0 14px; }
  .h { font-size: 36px; font-weight: 800; margin-bottom: 16px; }
  ul { list-style: none; display: grid; gap: 12px; font-size: 23px; color: #ddd5f0; }
  li::before { content: "✓ "; color: #2ee6a6; font-weight: 800; }
  @keyframes up { from { opacity: 0; transform: translateY(20px); } to { opacity: 1; transform: translateY(0); } }
  @keyframes cardIn1 { from { opacity: 0; transform: rotateY(-18deg) translateY(40px); } to { opacity: 1; transform: rotateY(4deg) translateY(0); } }
  @keyframes cardIn2 { from { opacity: 0; transform: translateY(45px) scale(0.94); } to { opacity: 1; transform: translateY(-10px) scale(1.02); } }
  @keyframes cardIn3 { from { opacity: 0; transform: rotateY(18deg) translateY(40px); } to { opacity: 1; transform: rotateY(-4deg) translateY(0); } }
</style></head>
<body>
  <div class="orb o1"></div><div class="orb o2"></div>
  <div class="center">
    <div class="title">Three Connected Portals</div>
    <div class="sub">Everyone in the restaurant stays synced in real time</div>
    <div class="grid">
      <div class="card c1">
        <div class="num" style="color:#ff9f1c">Portal 1</div>
        <div class="ico">🏪</div>
        <div class="h">Owner &amp; Cashier</div>
        <ul>
          <li>Snap paper menu card</li>
          <li>Tables, chairs &amp; 3D floor</li>
          <li>Staff PINs &amp; QR cards</li>
          <li>Live bills &amp; daily report</li>
        </ul>
      </div>
      <div class="card c2">
        <div class="num" style="color:#2ee6a6">Portal 2</div>
        <div class="ico">📱</div>
        <div class="h">Customer at Table</div>
        <ul>
          <li>Scan QR &mdash; no app needed</li>
          <li>Voice &amp; budget ordering</li>
          <li>Games while waiting</li>
          <li>Split &amp; pay via Cashfree UPI</li>
        </ul>
      </div>
      <div class="card c3">
        <div class="num" style="color:#c084fc">Portal 3</div>
        <div class="ico">🧑‍🍳</div>
        <div class="h">Waiter &amp; Kitchen TV</div>
        <ul>
          <li>Approve seated tables</li>
          <li>Verify &amp; accept orders</li>
          <li>Kitchen TV with timers</li>
          <li>Spoken Kannada voice alerts</li>
        </ul>
      </div>
    </div>
  </div>
</body></html>
"""

HTML_UPI_SIM = COMMON_HEAD + """
<style>
  .stage { display: flex; align-items: center; justify-content: center; gap: 90px; width: 100%; max-width: 1500px; }
  .qr-card {
    width: 480px; background: #ffffff; color: #161026; border-radius: 32px; padding: 36px;
    box-shadow: 0 36px 80px rgba(0,0,0,0.6); text-align: center; position: relative; overflow: hidden;
  }
  .qr-head { background: #5a189a; color: #fff; padding: 16px; border-radius: 16px; margin-bottom: 22px; }
  .qr-head b { font-size: 28px; display: block; }
  .qr-head span { font-size: 18px; opacity: 0.85; }
  .qr-box {
    width: 310px; height: 310px; margin: 0 auto; border: 4px solid #e5dcf7; border-radius: 20px;
    padding: 18px; position: relative; background: #fff;
  }
  .scan-line {
    position: absolute; left: 12px; right: 12px; height: 5px; border-radius: 4px;
    background: linear-gradient(90deg, transparent, #2ee6a6, #00d4ff, transparent);
    box-shadow: 0 0 18px #2ee6a6;
    animation: sweep 1.6s 0.8s ease-in-out 2 forwards;
    top: 20px; opacity: 0;
  }
  @keyframes sweep {
    0% { top: 20px; opacity: 1; }
    50% { top: 280px; opacity: 1; }
    100% { top: 20px; opacity: 0; }
  }
  .amt { font-size: 46px; font-weight: 800; color: #1a0b2e; margin-top: 18px; }
  .upi-lbl { font-size: 18px; color: #665d7a; margin-top: 4px; font-weight: 600; }

  .phone {
    width: 430px; height: 760px; border-radius: 48px; background: #140d24;
    border: 8px solid #3c2e5a; box-shadow: 0 40px 90px rgba(0,0,0,0.75);
    padding: 28px; display: flex; flex-direction: column; justify-content: space-between;
    position: relative; transform: translateY(30px); opacity: 0;
    animation: phoneIn 0.7s 0.4s cubic-bezier(.22,1,.36,1) forwards;
  }
  @keyframes phoneIn { to { transform: translateY(0); opacity: 1; } }
  .notch { width: 140px; height: 22px; background: #07030f; border-radius: 99px; margin: 0 auto 14px; }
  .ph-body { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; position: relative; }
  .step1, .step2 { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; }
  .step1 { animation: hideStep 0.4s 3.6s ease forwards; }
  .step2 { opacity: 0; transform: scale(0.85); animation: showStep 0.6s 3.8s cubic-bezier(.22,1,.36,1) forwards; }
  @keyframes hideStep { to { opacity: 0; transform: scale(0.92); pointer-events: none; } }
  @keyframes showStep { to { opacity: 1; transform: scale(1); } }
  .cam-box {
    width: 240px; height: 240px; border-radius: 24px; border: 3px dashed #2ee6a6;
    display: grid; place-items: center; background: rgba(46,230,166,0.08); margin-bottom: 24px;
    font-size: 22px; font-weight: 700; color: #2ee6a6;
  }
  .tick-circle {
    width: 140px; height: 140px; border-radius: 50%; background: #2ee6a6; color: #05281c;
    display: grid; place-items: center; font-size: 76px; font-weight: 800;
    box-shadow: 0 0 50px rgba(46,230,166,0.7); margin-bottom: 26px;
  }
  .paid-amt { font-size: 54px; font-weight: 800; color: #fff; }
  .paid-sub { font-size: 23px; color: #2ee6a6; font-weight: 700; margin-top: 8px; }
  .paid-ref { font-size: 18px; color: #afa6c7; margin-top: 14px; background: rgba(255,255,255,0.08); padding: 10px 18px; border-radius: 12px; }
  .cap { text-align: center; font-size: 22px; color: #cfc5e6; font-weight: 700; }
</style></head>
<body>
  <div class="orb o1"></div><div class="orb o2"></div>
  <div class="center">
    <div style="font-size:22px;letter-spacing:0.14em;text-transform:uppercase;color:#2ee6a6;font-weight:800;margin-bottom:32px">CASHFREE UPI PAYMENT SIMULATION</div>
    <div class="stage">
      <div class="qr-card">
        <div class="qr-head"><b>Cashfree UPI Checkout</b><span>Dosa Corner &bull; Table 5</span></div>
        <div class="qr-box">
          <svg viewBox="0 0 100 100" width="100%" height="100%">
            <rect width="100" height="100" fill="#fff"/>
            <rect x="6" y="6" width="26" height="26" fill="none" stroke="#140d24" stroke-width="6"/>
            <rect x="14" y="14" width="10" height="10" fill="#140d24"/>
            <rect x="68" y="6" width="26" height="26" fill="none" stroke="#140d24" stroke-width="6"/>
            <rect x="76" y="14" width="10" height="10" fill="#140d24"/>
            <rect x="6" y="68" width="26" height="26" fill="none" stroke="#140d24" stroke-width="6"/>
            <rect x="14" y="76" width="10" height="10" fill="#140d24"/>
            <rect x="42" y="10" width="8" height="8" fill="#140d24"/><rect x="54" y="16" width="8" height="14" fill="#140d24"/>
            <rect x="10" y="42" width="14" height="8" fill="#140d24"/><rect x="30" y="42" width="16" height="10" fill="#140d24"/>
            <rect x="52" y="40" width="12" height="14" fill="#140d24"/><rect x="72" y="42" width="18" height="10" fill="#140d24"/>
            <rect x="40" y="62" width="14" height="10" fill="#140d24"/><rect x="62" y="64" width="14" height="14" fill="#140d24"/>
            <rect x="80" y="62" width="10" height="24" fill="#140d24"/><rect x="44" y="80" width="22" height="10" fill="#140d24"/>
          </svg>
          <div class="scan-line"></div>
        </div>
        <div class="amt">₹160.00</div>
        <div class="upi-lbl">Scan with any UPI app (GPay / PhonePe / Paytm)</div>
      </div>

      <div class="phone">
        <div class="notch"></div>
        <div class="ph-body">
          <div class="step1">
            <div class="cam-box">Scanning UPI QR…</div>
            <div style="font-size:28px;font-weight:800">Dosa Corner</div>
            <div style="font-size:22px;color:#bfb5d9;margin-top:8px">Paying ₹160 via UPI…</div>
          </div>
          <div class="step2">
            <div class="tick-circle">✓</div>
            <div class="paid-amt">Paid ₹160</div>
            <div class="paid-sub">UPI &bull; Verified with Cashfree</div>
            <div class="paid-ref">Table 5 settled automatically</div>
          </div>
        </div>
        <div class="cap">Instant Cashfree Webhook Confirmation</div>
      </div>
    </div>
  </div>
</body></html>
"""

HTML_OUTRO = COMMON_HEAD + """
<style>
  h1 { font-family: 'Fraunces', serif; font-size: 92px; text-align: center; opacity: 0; animation: pop 0.7s 0.2s ease-out forwards; }
  h1 span { color: #2ee6a6; font-style: italic; }
  .sub { font-size: 34px; color: #d8cff0; margin-top: 22px; text-align: center; opacity: 0; animation: pop 0.7s 0.6s ease-out forwards; }
  .url {
    margin-top: 44px; padding: 22px 46px; border-radius: 999px;
    background: linear-gradient(90deg, #ff7a59, #ff9f1c); color: #160a05;
    font-size: 34px; font-weight: 800; box-shadow: 0 20px 50px rgba(255,122,89,0.45);
    opacity: 0; animation: pop 0.7s 1.0s ease-out forwards;
  }
  @keyframes pop { from { opacity: 0; transform: translateY(24px); } to { opacity: 1; transform: translateY(0); } }
</style></head>
<body>
  <div class="orb o1"></div><div class="orb o2"></div><div class="orb o3"></div>
  <div class="center">
    <h1>Bolo <span>Dukaan</span></h1>
    <div class="sub">From a printed menu card to a talking restaurant &mdash; in minutes.</div>
    <div class="url">bolo-dukaan.onrender.com</div>
  </div>
</body></html>
"""


def record_card(pw, html: str, filename: str, duration_ms: int):
    b = pw.chromium.launch(headless=True)
    ctx = b.new_context(
        viewport={"width": W, "height": H},
        record_video_dir=str(OUT),
        record_video_size={"width": W, "height": H},
    )
    p = ctx.new_page()
    p.set_content(html, wait_until="networkidle")
    p.evaluate("document.fonts.ready")
    p.wait_for_timeout(duration_ms)
    p.close()
    ctx.close()
    b.close()
    webms = sorted([f for f in OUT.glob("*.webm") if not f.name.startswith("motion_")], key=lambda f: f.stat().st_mtime, reverse=True)
    if webms:
        t = OUT / filename
        if t.exists():
            t.unlink()
        webms[0].rename(t)
        print(f"✓ rendered {filename}")


def main():
    with sync_playwright() as pw:
        record_card(pw, HTML_INTRO, "motion_01_intro.webm", 4800)
        record_card(pw, HTML_PORTALS, "motion_02_portals.webm", 6800)
        record_card(pw, HTML_UPI_SIM, "motion_03_upi_sim.webm", 7200)
        record_card(pw, HTML_OUTRO, "motion_04_outro.webm", 5500)


if __name__ == "__main__":
    main()
