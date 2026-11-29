"""
Bolo Dukaan — Full Demo Video Recorder (v3)
============================================
Each clip is a SEPARATE video file.  We achieve this by:
  1. Launching one persistent-context (which records to a folder).
  2. After each clip we extract the video for the current page,
     save it, then continue on the same page (no re-launch).

Alternatively each clip is recorded independently by launching a
NEW non-persistent browser context that imports cookies from a
shared state file saved after the first login.

Usage:
    python video_demo/record_all.py          # records all 10 clips
    python video_demo/record_all.py 4 5 6   # records only clips 4-6

Output: video_demo/clips/clip_01_*.webm … clip_10_*.webm
Then:   python video_demo/compose.py
"""

import json
import pathlib
import time
from playwright.sync_api import sync_playwright, Page, BrowserContext

BASE       = "https://bolo-dukaan.onrender.com"
HERE       = pathlib.Path(__file__).parent
CLIPS      = HERE / "clips"
STATE_FILE = HERE / "auth_state.json"
CLIPS.mkdir(exist_ok=True)

OWNER_EMAIL = "demo.dosa.egojr@mailtest.dev"
OWNER_PASS  = "BoloDukaan#1"
W, H        = 1280, 800

# ── Helpers ──────────────────────────────────────────────────────────────────

def slow_type(loc, text: str, delay: int = 65):
    loc.click()
    loc.press_sequentially(text, delay=delay)

def pause(page: Page, ms: int = 1100):
    page.wait_for_timeout(ms)

def scroll_to(page: Page, y: int, smooth: bool = True):
    page.evaluate(f"window.scrollTo({{top:{y},behavior:'{'smooth' if smooth else 'instant'}' }})")
    page.wait_for_timeout(700)

def glow(page: Page, sel: str):
    page.evaluate(f"""
        (() => {{
            const el = document.querySelector("{sel}");
            if (!el) return;
            const prev = el.style.cssText;
            el.style.outline = '3px solid #FF6B00';
            el.style.boxShadow = '0 0 14px #FF6B00aa';
            el.style.borderRadius = '6px';
            setTimeout(() => el.style.cssText = prev, 2200);
        }})()
    """)
    page.wait_for_timeout(400)

def try_glow(page: Page, selectors: list[str]):
    for sel in selectors:
        try:
            if page.locator(sel).count() > 0:
                glow(page, sel)
                return True
        except Exception: pass
    return False

def new_ctx(pw, name: str, storage: str | None = None) -> BrowserContext:
    """Launch a fresh non-persistent context, optionally with saved auth."""
    browser = pw.chromium.launch(headless=False)
    opts = dict(
        viewport={"width": W, "height": H},
        record_video_dir=str(CLIPS),
        record_video_size={"width": W, "height": H},
    )
    if storage:
        opts["storage_state"] = storage
    return browser.new_context(**opts)

def save_state(ctx: BrowserContext):
    ctx.storage_state(path=str(STATE_FILE))

def close_and_rename(ctx: BrowserContext, name: str):
    page = ctx.pages[0] if ctx.pages else None
    if page:
        page.close()
    ctx.close()
    # rename the newest webm
    webms = sorted(CLIPS.glob("*.webm"), key=lambda f: f.stat().st_mtime, reverse=True)
    if webms:
        target = CLIPS / name
        if target.exists():
            target.unlink()
        webms[0].rename(target)
        print(f"   saved → {name}")

def login(page: Page):
    page.goto(f"{BASE}/owner/login", wait_until="networkidle")
    pause(page, 600)
    slow_type(page.locator("input[type=email]").first, OWNER_EMAIL)
    pause(page, 400)
    slow_type(page.locator("input[type=password]").first, OWNER_PASS)
    pause(page, 400)
    page.get_by_role("button", name="Log in").click()
    page.wait_for_timeout(3500)

def ensure_auth(page: Page):
    page.goto(f"{BASE}/owner/dashboard", wait_until="networkidle")
    if "login" in page.url:
        login(page)
        page.goto(f"{BASE}/owner/dashboard", wait_until="networkidle")

def get_table_url(page: Page) -> str | None:
    page.goto(f"{BASE}/owner/qr", wait_until="networkidle")
    pause(page, 1500)
    try:
        links = page.locator("a[href*='/t/']").all()
        if len(links) >= 5:
            href = links[4].get_attribute("href")  # table 5
        elif links:
            href = links[-1].get_attribute("href")
        else:
            return None
        return href if href.startswith("http") else BASE + href
    except Exception:
        return None


# ══════════════════════════════════════════════════════════════════════════════
# CLIP 01 — LANDING → "Get started" → SIGNUP FORM (account already exists so
#            we just show the form, then switch to login to establish session)
# ══════════════════════════════════════════════════════════════════════════════

def clip_01(pw):
    print("▶  clip 01 — landing + account creation")
    ctx = new_ctx(pw, "01")
    page = ctx.new_page()

    # landing page — let 3D canvas animate
    page.goto(BASE, wait_until="networkidle")
    pause(page, 3200)
    scroll_to(page, 380)
    pause(page, 2000)
    scroll_to(page, 0)
    pause(page, 1200)

    # click Get started
    page.get_by_role("link", name="Get started").first.click()
    page.wait_for_url("**/signup**", timeout=12000)
    pause(page, 1200)

    # show signup form being filled
    slow_type(page.locator("input[type=email]").first, "priya@dosacorner.in")
    pause(page, 700)
    slow_type(page.locator("input[type=password]").first, "MyPass1234!")
    pause(page, 800)

    # highlight the Create button (don't actually submit — this email doesn't exist)
    try_glow(page, ["button:has-text('Create')", "#go", "button[type=submit]"])
    pause(page, 2000)

    # Now actually log in with our real demo account to establish session
    login(page)
    save_state(ctx)   # saves cookies for all subsequent clips

    pause(page, 1500)
    close_and_rename(ctx, "clip_01_landing.webm")


# ══════════════════════════════════════════════════════════════════════════════
# CLIP 02 — RESTAURANT SETUP
# ══════════════════════════════════════════════════════════════════════════════

def clip_02(pw):
    print("▶  clip 02 — restaurant setup")
    ctx = new_ctx(pw, "02", str(STATE_FILE) if STATE_FILE.exists() else None)
    page = ctx.new_page()
    ensure_auth(page)

    page.goto(f"{BASE}/owner/setup", wait_until="networkidle")
    pause(page, 2000)
    scroll_to(page, 200)
    pause(page, 1500)

    # Highlight table count input
    try_glow(page, ["input[name=tables]", "#tables", "input[placeholder*='table']"])
    pause(page, 1800)

    # Highlight language checkboxes
    try_glow(page, ["input[type=checkbox]", ".lang-check", "label:has-text('Kannada')"])
    pause(page, 1800)

    scroll_to(page, 400)
    pause(page, 1000)

    # Click Save
    try:
        page.get_by_role("button", name="Save").first.click()
        pause(page, 2500)
    except Exception: pass

    scroll_to(page, 0)
    pause(page, 1200)
    close_and_rename(ctx, "clip_02_setup.webm")


# ══════════════════════════════════════════════════════════════════════════════
# CLIP 03 — MENU UPLOAD (show photo upload + existing menu items)
# ══════════════════════════════════════════════════════════════════════════════

def clip_03(pw):
    print("▶  clip 03 — menu upload + items")
    ctx = new_ctx(pw, "03", str(STATE_FILE) if STATE_FILE.exists() else None)
    page = ctx.new_page()
    ensure_auth(page)

    page.goto(f"{BASE}/owner/menu", wait_until="networkidle")
    pause(page, 2200)

    # Show top of menu page
    scroll_to(page, 0)
    pause(page, 1500)

    # Highlight upload photo/CSV button
    try_glow(page, [
        "button:has-text('Upload menu photo')",
        "button:has-text('photo')",
        "#photo-btn", ".upload-btn",
        "button:has-text('Upload CSV')",
        "button:has-text('CSV')",
    ])
    pause(page, 2000)

    # Try clicking Upload to show dialog
    for sel in ["button:has-text('Upload menu photo')", "button:has-text('Upload')"]:
        try:
            if page.locator(sel).count() > 0:
                page.locator(sel).first.click()
                pause(page, 2200)
                page.keyboard.press("Escape")
                pause(page, 800)
                break
        except Exception: pass

    # Scroll down to show dish list
    scroll_to(page, 500)
    pause(page, 1800)
    scroll_to(page, 1000)
    pause(page, 1500)
    scroll_to(page, 0)
    pause(page, 1200)

    close_and_rename(ctx, "clip_03_menu.webm")


# ══════════════════════════════════════════════════════════════════════════════
# CLIP 04 — DASHBOARD → 3D FLOOR → STAFF → QR CODES
# ══════════════════════════════════════════════════════════════════════════════

def clip_04(pw):
    print("▶  clip 04 — dashboard tour (grid, 3D floor, staff, QR)")
    ctx = new_ctx(pw, "04", str(STATE_FILE) if STATE_FILE.exists() else None)
    page = ctx.new_page()
    ensure_auth(page)

    # === Dashboard ===
    page.goto(f"{BASE}/owner/dashboard", wait_until="networkidle")
    pause(page, 3000)
    scroll_to(page, 500)
    pause(page, 2000)
    scroll_to(page, 0)
    pause(page, 1500)

    # === 3D Floor ===
    page.goto(f"{BASE}/owner/floor", wait_until="networkidle")
    pause(page, 4500)   # Three.js canvas render
    scroll_to(page, 200)
    pause(page, 2500)
    scroll_to(page, 0)
    pause(page, 1200)

    # === Staff ===
    page.goto(f"{BASE}/owner/staff", wait_until="networkidle")
    pause(page, 2500)
    scroll_to(page, 300)
    pause(page, 1800)
    try_glow(page, [
        "button:has-text('Add')", "button:has-text('New staff')",
        "#add-staff", ".add-btn",
    ])
    pause(page, 1800)
    scroll_to(page, 0)
    pause(page, 1000)

    # === QR codes ===
    page.goto(f"{BASE}/owner/qr", wait_until="networkidle")
    pause(page, 2500)
    scroll_to(page, 400)
    pause(page, 2000)
    try_glow(page, ["a[download]", "a:has-text('Download')", ".qr-card"])
    pause(page, 1800)
    scroll_to(page, 0)
    pause(page, 1200)

    close_and_rename(ctx, "clip_04_dashboard.webm")


# ══════════════════════════════════════════════════════════════════════════════
# CLIP 05 — GUEST EXPERIENCE (table page)
# ══════════════════════════════════════════════════════════════════════════════

def clip_05(pw):
    print("▶  clip 05 — guest experience (scan QR → browse → mic → budget)")
    ctx = new_ctx(pw, "05", str(STATE_FILE) if STATE_FILE.exists() else None)
    page = ctx.new_page()
    ensure_auth(page)

    table_url = get_table_url(page)
    if not table_url:
        print("   ⚠  no table URL found — skipping clip 05")
        close_and_rename(ctx, "clip_05_guest.webm")
        return

    # Open table page as a "guest"
    page.goto(table_url, wait_until="networkidle")
    pause(page, 2800)

    # Show "waiting for waiter" message
    scroll_to(page, 200)
    pause(page, 2500)

    # Scroll through the menu
    scroll_to(page, 700)
    pause(page, 1800)
    scroll_to(page, 1400)
    pause(page, 1500)

    # Tap a dish card
    for sel in [".item-card", ".dish-card", ".menu-item", "[data-id]"]:
        try:
            if page.locator(sel).count() > 0:
                page.locator(sel).first.click()
                pause(page, 2500)
                page.keyboard.press("Escape")
                pause(page, 800)
                break
        except Exception: pass

    scroll_to(page, 400)
    # Mic button
    try_glow(page, ["#mic-btn", ".mic-btn", "button[title*='voice']",
                    "button:has-text('🎙')", "[data-action=voice]"])
    pause(page, 1800)

    # Budget button
    try_glow(page, ["#budget-btn", ".budget-btn", "button:has-text('budget')",
                    "button:has-text('₹')", "[data-action=budget]"])
    pause(page, 1800)

    scroll_to(page, 0)
    pause(page, 1500)
    close_and_rename(ctx, "clip_05_guest.webm")


# ══════════════════════════════════════════════════════════════════════════════
# CLIP 06 — WAITER PORTAL
# ══════════════════════════════════════════════════════════════════════════════

def clip_06(pw):
    print("▶  clip 06 — waiter portal")
    ctx = new_ctx(pw, "06")  # waiter uses a different login — no owner cookies
    page = ctx.new_page()

    page.goto(f"{BASE}/owner/waiter", wait_until="networkidle")
    pause(page, 2200)

    # Show login form
    scroll_to(page, 200)
    pause(page, 1500)

    try_glow(page, [
        "#restaurant-code", "input[name=code]",
        "input[placeholder*='code']", "input[placeholder*='Code']",
    ])
    pause(page, 1500)
    try_glow(page, [
        "input[name=pin]", "input[type=password]", "#pin",
    ])
    pause(page, 1500)

    scroll_to(page, 500)
    pause(page, 2000)
    scroll_to(page, 0)
    pause(page, 1500)

    close_and_rename(ctx, "clip_06_waiter.webm")


# ══════════════════════════════════════════════════════════════════════════════
# CLIP 07 — KITCHEN DISPLAY
# ══════════════════════════════════════════════════════════════════════════════

def clip_07(pw):
    print("▶  clip 07 — kitchen display")
    ctx = new_ctx(pw, "07", str(STATE_FILE) if STATE_FILE.exists() else None)
    page = ctx.new_page()
    ensure_auth(page)

    page.goto(f"{BASE}/owner/kitchen", wait_until="networkidle")
    pause(page, 3000)
    scroll_to(page, 200)
    pause(page, 2500)

    # Try Start display button
    for sel in ["button:has-text('Start')", "#start-btn", ".start-btn"]:
        try:
            if page.locator(sel).count() > 0:
                glow(page, sel)
                pause(page, 1200)
                page.locator(sel).first.click()
                pause(page, 2500)
                break
        except Exception: pass

    scroll_to(page, 400)
    pause(page, 2000)
    scroll_to(page, 0)
    pause(page, 1500)

    close_and_rename(ctx, "clip_07_kitchen.webm")


# ══════════════════════════════════════════════════════════════════════════════
# CLIP 08 — TABLE GAMES
# ══════════════════════════════════════════════════════════════════════════════

def clip_08(pw):
    print("▶  clip 08 — table games")
    ctx = new_ctx(pw, "08", str(STATE_FILE) if STATE_FILE.exists() else None)
    page = ctx.new_page()
    ensure_auth(page)

    table_url = get_table_url(page)
    if table_url:
        page.goto(table_url, wait_until="networkidle")
        pause(page, 2500)
        scroll_to(page, 500)
        pause(page, 1500)

        # Games button
        for sel in ["button:has-text('Play')", "a:has-text('Play')",
                    "button:has-text('Game')", "button:has-text('🎮')",
                    "#game-btn", ".game-btn"]:
            try:
                if page.locator(sel).count() > 0:
                    glow(page, sel)
                    pause(page, 1200)
                    page.locator(sel).first.click()
                    pause(page, 3000)
                    break
            except Exception: pass

        scroll_to(page, 400)
        pause(page, 2000)
        scroll_to(page, 0)
        pause(page, 1500)

    close_and_rename(ctx, "clip_08_games.webm")


# ══════════════════════════════════════════════════════════════════════════════
# CLIP 09 — BILL + UPI PAYMENT
# ══════════════════════════════════════════════════════════════════════════════

def clip_09(pw):
    print("▶  clip 09 — bill + UPI payment")
    ctx = new_ctx(pw, "09", str(STATE_FILE) if STATE_FILE.exists() else None)
    page = ctx.new_page()
    ensure_auth(page)

    table_url = get_table_url(page)
    if table_url:
        page.goto(table_url, wait_until="networkidle")
        pause(page, 2500)
        scroll_to(page, 500)
        pause(page, 1500)

        # Bill button
        for sel in ["button:has-text('Bill')", "button:has-text('bill')",
                    "#bill-btn", ".bill-btn"]:
            try:
                if page.locator(sel).count() > 0:
                    glow(page, sel)
                    pause(page, 1200)
                    page.locator(sel).first.click()
                    pause(page, 2800)
                    break
            except Exception: pass

        # Pay button
        for sel in ["button:has-text('Pay')", "a:has-text('Pay')",
                    "#pay-btn", ".pay-btn"]:
            try:
                if page.locator(sel).count() > 0:
                    glow(page, sel)
                    pause(page, 1200)
                    page.locator(sel).first.click()
                    pause(page, 3000)
                    break
            except Exception: pass

    scroll_to(page, 200)
    pause(page, 2000)
    close_and_rename(ctx, "clip_09_bill.webm")


# ══════════════════════════════════════════════════════════════════════════════
# CLIP 10 — OWNER DAILY REPORT
# ══════════════════════════════════════════════════════════════════════════════

def clip_10(pw):
    print("▶  clip 10 — daily report download")
    ctx = new_ctx(pw, "10", str(STATE_FILE) if STATE_FILE.exists() else None)
    page = ctx.new_page()
    ensure_auth(page)

    page.goto(f"{BASE}/owner/report", wait_until="networkidle")
    pause(page, 2500)
    scroll_to(page, 300)
    pause(page, 2000)

    try_glow(page, [
        "a[href*=csv]", "a[download]", "#download-btn",
        "button:has-text('Download')", "a:has-text('Download')",
        "a:has-text('CSV')", "button:has-text('CSV')",
    ])
    pause(page, 2000)

    scroll_to(page, 0)
    pause(page, 1500)
    close_and_rename(ctx, "clip_10_report.webm")


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════

ALL = [clip_01, clip_02, clip_03, clip_04, clip_05,
       clip_06, clip_07, clip_08, clip_09, clip_10]

if __name__ == "__main__":
    import sys
    wanted = {int(x) for x in sys.argv[1:]} if len(sys.argv) > 1 else set(range(1, 11))

    with sync_playwright() as pw:
        for i, fn in enumerate(ALL, start=1):
            if i in wanted:
                try:
                    fn(pw)
                    print()
                except Exception as exc:
                    import traceback
                    print(f"   ✗  clip {i:02d} failed: {exc}")
                    traceback.print_exc()
                    print()

    print(f"Done.  Clips in: {CLIPS}")
    print("Next:  python video_demo/compose.py")
