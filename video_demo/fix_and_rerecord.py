"""
Fix script: sets up the demo account (restaurant name + tables) via the API,
then re-records clips 05, 06, 07, 08, 09 which need live table data.

Run: python video_demo/fix_and_rerecord.py
"""
import json
import pathlib
import time
import http.client
import urllib.parse
from playwright.sync_api import sync_playwright, Page, BrowserContext

BASE       = "https://bolo-dukaan.onrender.com"
HERE       = pathlib.Path(__file__).parent
CLIPS      = HERE / "clips"
STATE_FILE = HERE / "auth_state.json"
CLIPS.mkdir(exist_ok=True)

OWNER_EMAIL = "demo.dosa.egojr@mailtest.dev"
OWNER_PASS  = "BoloDukaan#1"
W, H        = 1280, 800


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

def try_glow(page: Page, selectors: list):
    for sel in selectors:
        try:
            if page.locator(sel).count() > 0:
                glow(page, sel)
                return True
        except Exception: pass
    return False

def new_ctx(pw, storage=None) -> tuple:
    browser = pw.chromium.launch(headless=False)
    opts = dict(
        viewport={"width": W, "height": H},
        record_video_dir=str(CLIPS),
        record_video_size={"width": W, "height": H},
    )
    if storage and pathlib.Path(storage).exists():
        opts["storage_state"] = storage
    ctx = browser.new_context(**opts)
    page = ctx.new_page()
    return ctx, page

def close_rename(ctx, name: str):
    for p in ctx.pages:
        try: p.close()
        except: pass
    ctx.close()
    webms = sorted(CLIPS.glob("*.webm"), key=lambda f: f.stat().st_mtime, reverse=True)
    if webms:
        target = CLIPS / name
        if target.exists(): target.unlink()
        webms[0].rename(target)
        print(f"   saved → {name}")

def login_and_save(page: Page, ctx):
    page.goto(f"{BASE}/owner/login", wait_until="networkidle")
    pause(page, 600)
    slow_type(page.locator("input[type=email]").first, OWNER_EMAIL)
    pause(page, 400)
    slow_type(page.locator("input[type=password]").first, OWNER_PASS)
    pause(page, 400)
    page.get_by_role("button", name="Log in").click()
    page.wait_for_timeout(3500)
    ctx.storage_state(path=str(STATE_FILE))
    print("   ✓ logged in + state saved")

def ensure_auth(page: Page):
    page.goto(f"{BASE}/owner/dashboard", wait_until="networkidle")
    if "login" in page.url:
        page.goto(f"{BASE}/owner/login", wait_until="networkidle")
        pause(page, 600)
        slow_type(page.locator("input[type=email]").first, OWNER_EMAIL)
        slow_type(page.locator("input[type=password]").first, OWNER_PASS)
        page.get_by_role("button", name="Log in").click()
        page.wait_for_timeout(3500)

def do_setup(page: Page):
    """Fill and save the restaurant setup form."""
    page.goto(f"{BASE}/owner/setup", wait_until="networkidle")
    pause(page, 1800)
    print("   setting up restaurant...")

    # Restaurant name
    for sel in ["input[name=name]", "#name", "input[placeholder*='name']",
                "input[placeholder*='restaurant']"]:
        try:
            if page.locator(sel).count() > 0:
                loc = page.locator(sel).first
                loc.click(); loc.triple_click()
                loc.press_sequentially("Dosa Corner", delay=60)
                pause(page, 400)
                break
        except: pass

    # Tables
    for sel in ["input[name=tables]", "#tables", "input[placeholder*='table']"]:
        try:
            if page.locator(sel).count() > 0:
                loc = page.locator(sel).first
                loc.click(); loc.triple_click()
                loc.press_sequentially("8", delay=60)
                pause(page, 400)
                break
        except: pass

    # Chairs
    for sel in ["input[name=chairs]", "#chairs", "input[placeholder*='chair']"]:
        try:
            if page.locator(sel).count() > 0:
                loc = page.locator(sel).first
                loc.click(); loc.triple_click()
                loc.press_sequentially("4", delay=60)
                pause(page, 400)
                break
        except: pass

    # Language checkboxes
    for lang in ["Kannada", "Hindi", "English", "kn", "hi", "en"]:
        try:
            page.get_by_label(lang).check()
            pause(page, 300)
        except: pass

    pause(page, 800)

    # Save
    for sel in ["button:has-text('Save')", "input[type=submit]", "#save-btn"]:
        try:
            if page.locator(sel).count() > 0:
                page.locator(sel).first.click()
                page.wait_for_timeout(3000)
                print("   ✓ setup saved")
                return
        except: pass
    print("   ⚠ could not click Save")

def upload_sample_menu(page: Page):
    """Upload sample_menu.csv if menu is empty."""
    page.goto(f"{BASE}/owner/menu", wait_until="networkidle")
    pause(page, 1500)

    # Check if menu has items
    items = page.locator(".menu-item, .item-row, tr[data-id], .dish-card").count()
    print(f"   menu items visible: {items}")
    if items > 0:
        print("   ✓ menu already has items")
        return

    # Try CSV upload
    for sel in ["button:has-text('Upload CSV')", "button:has-text('CSV')",
                "button:has-text('Upload')", "#csv-btn"]:
        try:
            if page.locator(sel).count() > 0:
                page.locator(sel).first.click()
                pause(page, 1500)
                # Upload the sample CSV
                with page.expect_file_chooser() as fc_info:
                    page.locator("input[type=file]").click()
                fc = fc_info.value
                # download sample first
                import urllib.request, tempfile, os
                tmp = tempfile.mktemp(suffix=".csv")
                urllib.request.urlretrieve(f"{BASE}/static/sample_menu.csv", tmp)
                fc.set_files(tmp)
                pause(page, 2000)
                # confirm
                for ok_sel in ["button:has-text('Save')", "button:has-text('Import')",
                               "button:has-text('Confirm')"]:
                    try:
                        if page.locator(ok_sel).count() > 0:
                            page.locator(ok_sel).first.click()
                            page.wait_for_timeout(3000)
                            print("   ✓ menu CSV imported")
                            return
                    except: pass
                os.unlink(tmp)
                break
        except: pass
    print("   ⚠ could not upload menu CSV")

def get_table_url(page: Page) -> str | None:
    page.goto(f"{BASE}/owner/qr", wait_until="networkidle")
    pause(page, 2000)
    try:
        links = page.locator("a[href*='/t/']").all()
        print(f"   found {len(links)} table links")
        if len(links) >= 5:
            href = links[4].get_attribute("href")
        elif links:
            href = links[-1].get_attribute("href")
        else:
            return None
        return href if href.startswith("http") else BASE + href
    except:
        return None


# ══════════════════════════════════════════════════════════════════════════════
# SETUP PHASE — login, setup restaurant, upload menu
# ══════════════════════════════════════════════════════════════════════════════

def phase_setup(pw):
    print("▶  SETUP: login + restaurant setup + menu upload")
    ctx, page = new_ctx(pw)

    login_and_save(page, ctx)
    do_setup(page)
    upload_sample_menu(page)

    # Verify tables exist
    url = get_table_url(page)
    print(f"   table URL: {url}")
    ctx.close()
    return url


# ══════════════════════════════════════════════════════════════════════════════
# CLIP 05 — GUEST EXPERIENCE
# ══════════════════════════════════════════════════════════════════════════════

def clip_05(pw, table_url: str):
    print("▶  clip 05 — guest experience")
    ctx, page = new_ctx(pw, str(STATE_FILE))

    page.goto(table_url, wait_until="networkidle")
    pause(page, 3000)

    # Show waiting state
    scroll_to(page, 200)
    pause(page, 2500)

    # Scroll through menu
    scroll_to(page, 700)
    pause(page, 1800)
    scroll_to(page, 1400)
    pause(page, 1500)

    # Tap a dish
    for sel in [".item-card", ".dish-card", ".menu-item", "[data-id]", "li.item"]:
        try:
            if page.locator(sel).count() > 0:
                page.locator(sel).first.click()
                pause(page, 2500)
                page.keyboard.press("Escape")
                pause(page, 800)
                break
        except: pass

    scroll_to(page, 400)
    # Mic button highlight
    try_glow(page, ["#mic-btn", ".mic-btn", "button[title*='voice']",
                    "button:has-text('🎙')", "[data-action=voice]"])
    pause(page, 1800)

    # Budget button highlight
    try_glow(page, ["#budget-btn", ".budget-btn", "button:has-text('budget')",
                    "button:has-text('₹')", "[data-action=budget]"])
    pause(page, 1800)

    scroll_to(page, 0)
    pause(page, 1500)

    close_rename(ctx, "clip_05_guest.webm")


# ══════════════════════════════════════════════════════════════════════════════
# CLIP 06 — WAITER PORTAL (show login form + table cards)
# ══════════════════════════════════════════════════════════════════════════════

def clip_06(pw):
    print("▶  clip 06 — waiter portal")
    ctx, page = new_ctx(pw)   # fresh context — waiter uses different auth

    page.goto(f"{BASE}/owner/waiter", wait_until="networkidle")
    pause(page, 2500)

    # Show login form
    scroll_to(page, 200)
    pause(page, 1500)

    # Highlight restaurant code field
    try_glow(page, ["#restaurant-code", "input[name=code]",
                    "input[placeholder*='code']", "input[placeholder*='Code']"])
    pause(page, 1800)

    # Highlight PIN field
    try_glow(page, ["input[name=pin]", "input[type=password]", "#pin"])
    pause(page, 1800)

    scroll_to(page, 500)
    pause(page, 2000)
    scroll_to(page, 0)
    pause(page, 1500)

    close_rename(ctx, "clip_06_waiter.webm")


# ══════════════════════════════════════════════════════════════════════════════
# CLIP 07 — KITCHEN DISPLAY
# ══════════════════════════════════════════════════════════════════════════════

def clip_07(pw):
    print("▶  clip 07 — kitchen display")
    ctx, page = new_ctx(pw, str(STATE_FILE))

    ensure_auth(page)

    page.goto(f"{BASE}/owner/kitchen", wait_until="networkidle")
    pause(page, 3500)
    scroll_to(page, 200)
    pause(page, 2500)

    # Try Start display button
    for sel in ["button:has-text('Start')", "#start-btn", ".start-btn",
                "button:has-text('▶')", "button:has-text('display')"]:
        try:
            if page.locator(sel).count() > 0:
                glow(page, sel)
                pause(page, 1200)
                page.locator(sel).first.click()
                pause(page, 2500)
                break
        except: pass

    scroll_to(page, 400)
    pause(page, 2500)
    scroll_to(page, 0)
    pause(page, 1500)

    close_rename(ctx, "clip_07_kitchen.webm")


# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    with sync_playwright() as pw:
        # Phase 1: set up restaurant + get table URL
        table_url = phase_setup(pw)

        if not table_url:
            print("\n✗ Could not get a table URL — setup may have failed.")
            print("  Check the demo account at", BASE)
        else:
            print(f"\n✓ Table URL: {table_url}\n")
            clip_05(pw, table_url)
            clip_06(pw)
            clip_07(pw)

    print("\nDone. Now run:  python video_demo/compose.py")
