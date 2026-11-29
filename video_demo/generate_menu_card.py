"""
Generate a realistic printed hotel menu card image (dosa_corner_menu.png)
from static/dosa_corner_menu.csv using Playwright + HTML/CSS so Kannada script
and ₹ symbols render crisply for Sarvam/Gemini OCR upload.
"""
import csv
import html
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "static" / "dosa_corner_menu.csv"
OUT_PATH = ROOT / "video_demo" / "assets" / "dosa_corner_menu.png"


def main():
    cats: dict[str, list[dict]] = {}
    with CSV_PATH.open("r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cats.setdefault(r["category"].strip(), []).append(r)

    # Select clean items across all categories so everything fits nicely on 1 card
    selected = [(cat, items[:6]) for cat, items in cats.items()]

    left_html, right_html = [], []
    lh, rh = 0, 0
    for cat, items in selected:
        block = f"""
        <div class="cat">
          <div class="cat-head">{html.escape(cat.upper())}</div>
          {''.join(f'''
          <div class="row">
            <div class="dish">
              <div class="en">{html.escape(it['name'].strip())}</div>
              <div class="kn">{html.escape(it.get('name_local', '').strip())}</div>
            </div>
            <div class="price">₹{html.escape(it['price'].strip())}</div>
          </div>''' for it in items)}
        </div>"""
        h = 50 + len(items) * 56
        if lh <= rh:
            left_html.append(block)
            lh += h
        else:
            right_html.append(block)
            rh += h

    doc = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Fraunces:wght@700&family=Plus+Jakarta+Sans:wght@500;700&family=Noto+Sans+Kannada:wght@500;700&display=swap" rel="stylesheet">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1240px; height: 1754px;
    background: #f8f0df;
    font-family: 'Plus Jakarta Sans', 'Noto Sans Kannada', sans-serif;
    color: #241409;
    padding: 36px;
  }}
  .frame {{
    height: 100%;
    border: 4px solid #7a4b21;
    outline: 2px solid #c99e67;
    outline-offset: -12px;
    padding: 28px 34px 38px;
    display: flex; flex-direction: column;
    background: radial-gradient(circle at top, #fffaf0, #f5ead4);
  }}
  .banner {{
    background: #361b0b;
    color: #ffd37d;
    text-align: center;
    padding: 24px 20px 20px;
    border-radius: 6px;
    margin-bottom: 22px;
  }}
  .banner h1 {{ font-family: 'Fraunces', serif; font-size: 56px; letter-spacing: 3px; }}
  .banner p {{ color: #f4e2c2; font-size: 20px; margin-top: 6px; font-style: italic; }}
  .banner small {{ display: block; color: #d5b282; font-size: 14px; margin-top: 8px; letter-spacing: 1px; }}
  .cols {{ display: grid; grid-template-columns: 1fr 1fr; gap: 36px; flex: 1; }}
  .cat {{ margin-bottom: 24px; }}
  .cat-head {{
    background: #ead7b7;
    border-left: 5px solid #7a4b21;
    padding: 8px 14px;
    font-family: 'Fraunces', serif;
    font-size: 22px;
    letter-spacing: 1px;
    color: #421f07;
    margin-bottom: 10px;
  }}
  .row {{
    display: flex; justify-content: space-between; align-items: center;
    padding: 8px 6px;
    border-bottom: 1px solid #e2cfa9;
  }}
  .en {{ font-size: 19px; font-weight: 700; color: #1e1107; }}
  .kn {{ font-size: 16px; font-weight: 500; color: #6c4d2e; margin-top: 2px; font-family: 'Noto Sans Kannada', sans-serif; }}
  .price {{ font-size: 20px; font-weight: 700; color: #6a2d05; white-space: nowrap; margin-left: 14px; }}
  .foot {{
    border-top: 2px solid #b88b52;
    padding-top: 12px;
    margin-bottom: 6px;
    text-align: center;
    font-size: 16px;
    color: #5c3d21;
    font-weight: 600;
  }}
</style>
</head>
<body>
  <div class="frame">
    <div class="banner">
      <h1>DOSA CORNER</h1>
      <p>Authentic South Indian Kitchen &bull; Bengaluru</p>
      <small>PURE VEGETARIAN &nbsp;|&nbsp; FILTER COFFEE &nbsp;|&nbsp; HOTEL MENU CARD</small>
    </div>
    <div class="cols">
      <div>{''.join(left_html)}</div>
      <div>{''.join(right_html)}</div>
    </div>
    <div class="foot">Scan table QR or speak your order in Kannada, Hindi, or English &bull; ಎಲ್ಲರಿಗೂ ಸ್ವಾಗತ</div>
  </div>
</body>
</html>"""

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1240, "height": 1754})
        page.set_content(doc, wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT_PATH))
        b.close()
    print(f"Saved {OUT_PATH} ({OUT_PATH.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
