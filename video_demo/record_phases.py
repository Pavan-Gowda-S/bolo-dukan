"""
Bolo Dukaan — Phase-by-Phase Screen Recorder (1920x1080, animated cursor)
=========================================================================
Usage:
    python video_demo/record_phases.py 2a    # Owner Portal (signup -> setup -> menu -> dashboard/3D -> staff -> QR)
    python video_demo/record_phases.py 2b    # Customer (David) + Waiter (Raju) + Kitchen Display + Voice + Games
    python video_demo/record_phases.py 2c    # Served -> Dashboard -> Request Bill -> Cashfree UPI -> Paid -> Report
"""
import json
import random
import string
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, Page, BrowserContext

BASE = "https://bolo-dukaan.onrender.com"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CLIPS = HERE / "clips_v2"
CLIPS.mkdir(parents=True, exist_ok=True)

MENU_CARD_IMG = HERE / "assets" / "dosa_corner_menu.png"
MENU_CSV = ROOT / "static" / "dosa_corner_menu.csv"
BLUEPRINT_IMG = ROOT / "static" / "img" / "blueprints" / "dosa-corner-floor-plan.png"

META_FILE = HERE / "demo_meta.json"
OWNER_STATE = HERE / "owner_state.json"
WAITER_STATE = HERE / "waiter_state.json"
GUEST_STATE = HERE / "guest_state.json"

W, H = 1920, 1080

# Animated cursor + click ripple script injected on every page
CURSOR_SCRIPT = """
(() => {
  if (window.__bdCursorInit) return;
  window.__bdCursorInit = true;
  const setup = () => {
    if (document.getElementById('__bd_cursor')) return;
    const style = document.createElement('style');
    style.textContent = `
      #__bd_cursor {
        position: fixed; left: 960px; top: 540px; z-index: 2147483647;
        width: 24px; height: 24px; pointer-events: none;
        transform: translate(-4px, -4px);
        transition: left 0.38s cubic-bezier(.22,1,.36,1), top 0.38s cubic-bezier(.22,1,.36,1), transform 0.12s ease;
      }
      #__bd_cursor::before {
        content: ""; display: block; width: 20px; height: 20px; border-radius: 50%;
        background: rgba(255, 138, 61, 0.92);
        border: 3px solid #ffffff;
        box-shadow: 0 4px 16px rgba(255, 107, 0, 0.75);
      }
      .__bd_ripple {
        position: fixed; z-index: 2147483646; pointer-events: none;
        width: 18px; height: 18px; border-radius: 50%;
        border: 3px solid #2ee6a6; transform: translate(-50%, -50%) scale(0.4);
        animation: __bdRip 0.55s ease-out forwards;
      }
      @keyframes __bdRip {
        to { opacity: 0; transform: translate(-50%, -50%) scale(2.8); }
      }
    `;
    document.head.appendChild(style);
    const cur = document.createElement('div');
    cur.id = '__bd_cursor';
    document.body.appendChild(cur);
    window.__moveCursor = (x, y) => {
      cur.style.left = x + 'px';
      cur.style.top = y + 'px';
    };
    window.__clickRipple = (x, y) => {
      cur.style.transform = 'translate(-4px, -4px) scale(0.75)';
      setTimeout(() => { cur.style.transform = 'translate(-4px, -4px) scale(1)'; }, 140);
      const r = document.createElement('div');
      r.className = '__bd_ripple';
      r.style.left = x + 'px';
      r.style.top = y + 'px';
      document.body.appendChild(r);
      setTimeout(() => r.remove(), 600);
    };
  };
  if (document.body) setup();
  else window.addEventListener('DOMContentLoaded', setup);
})();
"""


def load_meta() -> dict:
    if META_FILE.exists():
        return json.loads(META_FILE.read_text(encoding="utf-8"))
    return {}


def save_meta(d: dict):
    META_FILE.write_text(json.dumps(d, indent=2), encoding="utf-8")


def new_ctx(pw, state_path: Path | None = None, perms: list[str] | None = None) -> tuple:
    browser = pw.chromium.launch(headless=False, args=["--autoplay-policy=no-user-gesture-required"])
    opts = {
        "viewport": {"width": W, "height": H},
        "record_video_dir": str(CLIPS),
        "record_video_size": {"width": W, "height": H},
    }
    if state_path and state_path.exists():
        opts["storage_state"] = str(state_path)
    ctx = browser.new_context(**opts)
    if perms:
        ctx.grant_permissions(perms, origin=BASE)
    ctx.add_init_script(CURSOR_SCRIPT)
    return browser, ctx


def finish_clip(browser, ctx, name: str):
    for p in list(ctx.pages):
        try:
            p.close()
        except Exception:
            pass
    ctx.close()
    browser.close()
    webms = sorted(
        [f for f in CLIPS.glob("*.webm") if not f.name.startswith("clip_")],
        key=lambda f: f.stat().st_mtime,
        reverse=True,
    )
    if webms:
        target = CLIPS / name
        if target.exists():
            target.unlink()
        webms[0].rename(target)
        print(f"   ✓ saved {name} ({target.stat().st_size / 1048576:.2f} MB)")


def pause(page: Page, ms: int = 1000):
    page.wait_for_timeout(ms)


def move_and_click(page: Page, locator, pause_after: int = 700):
    locator.scroll_into_view_if_needed()
    pause(page, 250)
    box = locator.bounding_box()
    if box:
        cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        page.evaluate(f"window.__moveCursor && window.__moveCursor({cx:.1f}, {cy:.1f})")
        pause(page, 420)
        page.evaluate(f"window.__clickRipple && window.__clickRipple({cx:.1f}, {cy:.1f})")
    locator.click()
    pause(page, pause_after)


def move_only(page: Page, locator, pause_after: int = 600):
    locator.scroll_into_view_if_needed()
    pause(page, 200)
    box = locator.bounding_box()
    if box:
        cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        page.evaluate(f"window.__moveCursor && window.__moveCursor({cx:.1f}, {cy:.1f})")
    pause(page, pause_after)


def slow_type(page: Page, locator, text: str, delay: int = 45):
    move_and_click(page, locator, pause_after=200)
    locator.fill("")
    locator.press_sequentially(text, delay=delay)
    pause(page, 350)


def smooth_scroll(page: Page, y: int, wait_ms: int = 900):
    page.evaluate(f"window.scrollTo({{top: {y}, behavior: 'smooth'}})")
    pause(page, wait_ms)


def wake_render(page: Page):
    """Ensure Render service is awake before recording starts."""
    for _ in range(4):
        try:
            resp = page.goto(BASE, wait_until="domcontentloaded", timeout=45000)
            if resp and resp.status < 500:
                page.wait_for_load_state("networkidle", timeout=20000)
                return
        except Exception:
            pass
        pause(page, 5000)


# ===================================================================== PHASE 2A: OWNER PORTAL

def run_2a(start_clip: int = 1):
    meta = load_meta()
    if start_clip == 1:
        suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=5))
        owner_email = f"owner.dosa.{suffix}@bolodukaan.demo"
        owner_pass = "DosaCorner#2026"
        meta.update({
            "owner_email": owner_email,
            "owner_pass": owner_pass,
        })
    rest_name = "Dosa Corner"
    meta.update({
        "restaurant_name": rest_name,
        "waiter_name": "Raju",
        "waiter_user": "raju",
        "waiter_pin": "4521",
    })

    with sync_playwright() as pw:
        # Warm up Render first in a throwaway page (no recording)
        wb = pw.chromium.launch(headless=True)
        wp = wb.new_page()
        wake_render(wp)
        wb.close()

        if start_clip <= 1:
            # ── CLIP 01: Landing + Create My Restaurant (Signup) ─────────────────
            print("▶ 2A-1: Landing & Owner Signup")
            b, ctx = new_ctx(pw)
            page = ctx.new_page()
            page.goto(BASE, wait_until="networkidle")
            pause(page, 2500)
            move_only(page, page.locator(".hero-visual, .showcase, h1").first, 1000)
            cta = page.locator("a[href='/owner/signup']").first
            move_and_click(page, cta, 1200)
            page.wait_for_url("**/owner/signup**", timeout=15000)
            pause(page, 1000)

            slow_type(page, page.locator("input[name='restaurant_name']"), rest_name)
            slow_type(page, page.locator("input[name='email']"), meta["owner_email"])
            slow_type(page, page.locator("input[name='password']"), meta["owner_pass"])
            move_and_click(page, page.locator("#go"), 2500)
            page.wait_for_url("**/owner/setup**", timeout=20000)
            pause(page, 1200)
            ctx.storage_state(path=str(OWNER_STATE))
            finish_clip(b, ctx, "clip_01_owner_signup.webm")

        if start_clip <= 2:
            # ── CLIP 02: Initial Setup (Tables, Chairs, Languages, Wi-Fi) ────────
            print("▶ 2A-2: Initial Setup (Tables, Chairs, Languages)")
            b, ctx = new_ctx(pw, OWNER_STATE)
            page = ctx.new_page()
            page.goto(f"{BASE}/owner/setup", wait_until="networkidle")
            pause(page, 1500)

            # Ensure 8 tables, 4 chairs, language Kannada/Hindi/English showcase, Wi-Fi
            move_only(page, page.locator("#count"), 600)
            page.locator("#count").fill("8")
            pause(page, 500)
            move_only(page, page.locator("#seatsAll"), 600)
            page.locator("#seatsAll").fill("4")
            pause(page, 500)
            # Click through language options to show multi-language support, end on kn-IN
            for lang in ["hi-IN", "en-IN", "kn-IN"]:
                lbl = page.locator(f"input[name='language'][value='{lang}']").locator("..")
                move_and_click(page, lbl, 550)
            slow_type(page, page.locator("#wifi_name"), "DosaCorner-Guest", delay=40)
            slow_type(page, page.locator("#wifi_password"), "dosa2026", delay=40)
            smooth_scroll(page, 250, 900)
            move_and_click(page, page.locator("#go"), 2200)
            page.wait_for_url("**/owner/menu**", timeout=20000)
            pause(page, 1200)
            ctx.storage_state(path=str(OWNER_STATE))
            finish_clip(b, ctx, "clip_02_owner_setup.webm")

        if start_clip <= 3:
            # ── CLIP 03: Menu Card Photo Upload & Live Menu Editing ──────────────
            print("▶ 2A-3: Upload Menu Card Photo & Edit Menu")
            b, ctx = new_ctx(pw, OWNER_STATE)
            page = ctx.new_page()
            page.goto(f"{BASE}/owner/menu", wait_until="networkidle")
            pause(page, 1500)

            existing_dishes = page.locator("#list .dish").count()
            # Upload dosa_corner_menu.png to show AI menu card reading
            photo_in = page.locator("#photoInput")
            move_only(page, page.locator("#photoDrop"), 900)
            photo_in.set_input_files(str(MENU_CARD_IMG))

            ocr_saved = False
            try:
                page.wait_for_selector("#rvSave, #rvBody .notice.bad", timeout=50000)
                if page.locator("#rvSave").count() > 0:
                    pause(page, 1800)
                    page.evaluate("""() => {
                      document.querySelectorAll('#rvBody input[data-f="price"]').forEach(el => {
                        if (!el.value || Number(el.value) <= 0) {
                          el.value = '60';
                          el.dispatchEvent(new Event('input', {bubbles: true}));
                          el.dispatchEvent(new Event('change', {bubbles: true}));
                        }
                      });
                    }""")
                    pause(page, 900)
                    if existing_dishes >= 15:
                        # Menu already populated from earlier step; close draft cleanly or save if empty
                        move_and_click(page, page.locator("#rvCancel"), 900)
                        ocr_saved = True
                    else:
                        save_btn = page.locator("#rvSave")
                        if not save_btn.is_disabled():
                            move_and_click(page, save_btn, 1200)
                            page.wait_for_selector("#review.show", state="hidden", timeout=15000)
                            ocr_saved = True
            except Exception as e:
                print(f"   ⚠ Menu OCR modal fallback ({e})")

            # Ensure any open modal/overlay is closed before checking dishes or uploading CSV
            if page.locator("#review.show, #ov.show").count() > 0:
                page.keyboard.press("Escape")
                pause(page, 600)
                if page.locator("#review.show").count() > 0:
                    page.locator("#review [data-close]").first.click()
                    pause(page, 600)

            count_dishes = page.locator("#list .dish").count()
            if not ocr_saved and count_dishes == 0:
                print("   → Uploading CSV fallback to populate dishes cleanly")
                page.locator("#csvInput").set_input_files(str(MENU_CSV))
                page.wait_for_selector("#list .dish", timeout=15000)
                pause(page, 2000)

            # Scroll menu and edit first dish (e.g. Masala Dosa) to show editing capability
            smooth_scroll(page, 380, 1000)
            first_ed = page.locator("[data-ed]").first
            if first_ed.count() > 0:
                move_and_click(page, first_ed, 1000)
                page.wait_for_selector("#edit.show", timeout=8000)
                desc = page.locator("#editForm textarea[name='description']")
                if desc.is_visible():
                    slow_type(page, desc, "Crispy golden dosa with spiced potato masala, coconut chutney & hot sambar.", delay=20)
                move_and_click(page, page.locator("#edSave"), 1400)
                page.wait_for_selector("#edit.show", state="hidden", timeout=8000)

            smooth_scroll(page, 0, 700)
            pause(page, 1000)
            ctx.storage_state(path=str(OWNER_STATE))
            finish_clip(b, ctx, "clip_03_menu_upload_edit.webm")

        # ── CLIP 04: Floor Plan Blueprint -> 3D View -> Dashboard Tour ───────
        print("▶ 2A-4: Dashboard Overview, Blueprint & 3D Floor View")
        b, ctx = new_ctx(pw, OWNER_STATE)
        page = ctx.new_page()

        # First upload blueprint on /owner/floor so 3D floor looks rich & matches blueprint!
        page.goto(f"{BASE}/owner/floor", wait_until="networkidle")
        pause(page, 1500)
        if BLUEPRINT_IMG.exists():
            move_only(page, page.locator(".fp-tools label").first, 700)
            page.locator("#file").set_input_files(str(BLUEPRINT_IMG))
            try:
                page.wait_for_selector("#aiApply", timeout=35000)
                pause(page, 1800)
                move_and_click(page, page.locator("#aiApply"), 2500)
            except Exception:
                # If AI read skipped, just save positions
                if not page.locator("#save").is_disabled():
                    move_and_click(page, page.locator("#save"), 1500)

        # Now tour Dashboard (/dashboard): stats, legend, grid, 3D floor!
        page.goto(f"{BASE}/dashboard", wait_until="networkidle")
        pause(page, 2200)
        # Highlight sound button, stats, legend
        move_and_click(page, page.locator("#soundBtn"), 900)
        move_only(page, page.locator("#stBusy"), 800)
        move_only(page, page.locator("#stNeeds"), 800)
        move_only(page, page.locator("#stBills"), 800)
        move_only(page, page.locator("#stRev"), 800)
        move_only(page, page.locator(".legend"), 1200)
        smooth_scroll(page, 350, 1000)
        smooth_scroll(page, 0, 800)

        # Switch to 3D Floor tab and orbit gently with mouse drag!
        floor_tab = page.locator("button[data-view='floor']")
        move_and_click(page, floor_tab, 3000)
        mount = page.locator("#floorMount")
        box = mount.bounding_box()
        if box:
            sx, sy = box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5
            page.mouse.move(sx, sy)
            page.mouse.down()
            page.mouse.move(sx + 180, sy - 60, steps=20)
            pause(page, 400)
            page.mouse.move(sx - 120, sy + 40, steps=20)
            page.mouse.up()
            pause(page, 1800)

        # Switch back to Grid
        move_and_click(page, page.locator("button[data-view='grid']"), 1200)

        # Grab kitchen link URL for Phase 2B
        k_resp = page.evaluate("() => fetch('/api/owner/kitchen-link').then(r => r.json())")
        if isinstance(k_resp, dict) and k_resp.get("url"):
            meta["kitchen_url"] = k_resp["url"]

        ctx.storage_state(path=str(OWNER_STATE))
        finish_clip(b, ctx, "clip_04_dashboard_3d.webm")

        # ── CLIP 05: Staff Creation, QR Codes & Setup Revisit ────────────────
        print("▶ 2A-5: Staff Setup, QR Codes & Setup Check")
        b, ctx = new_ctx(pw, OWNER_STATE)
        page = ctx.new_page()

        # Staff page
        page.goto(f"{BASE}/owner/staff", wait_until="networkidle")
        pause(page, 1500)
        slow_type(page, page.locator("#add input[name='name']"), meta["waiter_name"], delay=50)
        slow_type(page, page.locator("#add input[name='username']"), meta["waiter_user"], delay=50)
        slow_type(page, page.locator("#add input[name='pin']"), meta["waiter_pin"], delay=60)
        move_and_click(page, page.locator("#go"), 2000)

        # Read restaurant code & staff login URL from API
        st_data = page.evaluate("() => fetch('/api/owner/staff').then(r => r.json())")
        if isinstance(st_data, dict):
            meta["restaurant_code"] = st_data.get("restaurant_code", "")
            meta["staff_login_url"] = st_data.get("login_url", f"{BASE}/staff/login")
        move_only(page, page.locator("#list .sm-card").first, 1500)

        # QR Codes page
        page.goto(f"{BASE}/owner/qr", wait_until="networkidle")
        pause(page, 2000)
        qr_data = page.evaluate("() => fetch('/api/owner/qr').then(r => r.json())")
        if isinstance(qr_data, dict) and qr_data.get("tables"):
            t5 = next((t for t in qr_data["tables"] if t["number"] == 5), qr_data["tables"][0])
            meta["table5_url"] = t5["url"]
            meta["table5_number"] = t5["number"]
        smooth_scroll(page, 450, 1200)
        move_only(page, page.locator(".qcard").nth(4) if page.locator(".qcard").count() >= 5 else page.locator(".qcard").first, 1500)
        smooth_scroll(page, 0, 800)

        # Briefly visit Setup again to show settings can be adjusted anytime
        page.goto(f"{BASE}/owner/setup", wait_until="networkidle")
        pause(page, 1800)

        ctx.storage_state(path=str(OWNER_STATE))
        save_meta(meta)
        finish_clip(b, ctx, "clip_05_staff_qr_setup.webm")

    print("\n✅ Phase 2A complete! Saved meta:", json.dumps(meta, indent=2))


# ===================================================================== PHASE 2B: GUEST + WAITER + KITCHEN + GAMES

def run_2b(start_step: int = 1):
    meta = load_meta()
    table5_url = meta.get("table5_url")
    staff_login_url = meta.get("staff_login_url", f"{BASE}/staff/login")
    kitchen_url = meta.get("kitchen_url")
    if not table5_url or not kitchen_url:
        raise RuntimeError("Missing table5_url or kitchen_url in demo_meta.json; run 2a first.")

    with sync_playwright() as pw:
        wb = pw.chromium.launch(headless=True)
        wp = wb.new_page()
        wake_render(wp)
        wb.close()

        if start_step <= 1:
            # ── CLIP 06: Guest (David) scans Table 5 QR & starts ordering ────────
            print("▶ 2B-1: Customer (David) Scans QR & Previews Menu")
            b_g, ctx_g = new_ctx(pw, GUEST_STATE if GUEST_STATE.exists() else None)
            p_g = ctx_g.new_page()
            p_g.on("dialog", lambda d: d.accept())
            p_g.goto(table5_url, wait_until="networkidle")
            pause(p_g, 2400)
            move_only(p_g, p_g.locator(".plate3d"), 900)
            prev_btn = p_g.locator("#sWelcome .preview-btn")
            if prev_btn.is_visible():
                move_and_click(p_g, prev_btn, 1800)
                smooth_scroll(p_g, 420, 900)
                move_and_click(p_g, p_g.locator("#previewBack"), 900)
            move_and_click(p_g, p_g.locator("#startBtn"), 2200)
            p_g.wait_for_selector("#sWaiting:not(.hidden)", timeout=15000)
            pause(p_g, 1800)
            ctx_g.storage_state(path=str(GUEST_STATE))
            finish_clip(b_g, ctx_g, "clip_06_guest_scan_wait.webm")

        if start_step <= 2:
            # ── CLIP 07: Waiter (Raju) logs in & approves Table 5 ────────────────
            print("▶ 2B-2: Waiter Portal Login & Table 5 Approval")
            b_w, ctx_w = new_ctx(pw)
            p_w = ctx_w.new_page()
            p_w.on("dialog", lambda d: d.accept())
            p_w.goto(staff_login_url, wait_until="networkidle")
            pause(p_w, 1200)
            if meta.get("restaurant_code"):
                rc = p_w.locator("input[name='restaurant']")
                if not rc.input_value():
                    slow_type(p_w, rc, meta["restaurant_code"], delay=40)
            slow_type(p_w, p_w.locator("input[name='username']"), meta["waiter_user"], delay=50)
            slow_type(p_w, p_w.locator("input[name='pin']"), meta["waiter_pin"], delay=60)
            move_and_click(p_w, p_w.locator("#go"), 2200)
            p_w.wait_for_url("**/waiter**", timeout=15000)
            p_w.wait_for_selector("[data-a='approve']", timeout=15000)
            pause(p_w, 1200)
            move_and_click(p_w, p_w.locator("#soundBtn"), 900)
            app_btn = p_w.locator("[data-a='approve']").first
            move_and_click(p_w, app_btn, 2200)
            ctx_w.storage_state(path=str(WAITER_STATE))
            finish_clip(b_w, ctx_w, "clip_07_waiter_approve.webm")

        if start_step <= 3:
            # ── CLIP 08: Guest explores Dish Details, Budget Order, Voice Order, Call Waiter
            print("▶ 2B-3: Customer Menu, Nutrition, Budget Order & Voice Ordering")
            b_g, ctx_g = new_ctx(pw, GUEST_STATE)
            p_g = ctx_g.new_page()
            p_g.on("dialog", lambda d: d.accept())
            p_g.goto(table5_url, wait_until="networkidle")
            p_g.wait_for_selector("#sMain:not(.hidden)", timeout=15000)
            pause(p_g, 1800)

            dish_el = p_g.locator("#menuList [data-item]").first
            if dish_el.count() > 0:
                move_and_click(p_g, dish_el, 2000)
                if p_g.locator("#dishSheet.show").count() > 0:
                    pause(p_g, 1400)
                    p_g.evaluate("document.getElementById('ov')?.click()")
                    pause(p_g, 600)

            if p_g.locator("#budgetBtn:not(.hidden)").count() > 0:
                move_and_click(p_g, p_g.locator("#budgetBtn"), 1200)
                slow_type(p_g, p_g.locator("#bBudget"), "450", delay=50)
                slow_type(p_g, p_g.locator("#bPeople"), "2", delay=50)
                move_and_click(p_g, p_g.locator("#bGo"), 2800)
                pause(p_g, 1800)
                p_g.evaluate("document.getElementById('ov')?.click()")
                pause(p_g, 700)

            if p_g.locator("#micFab:not(.hidden)").count() > 0:
                move_and_click(p_g, p_g.locator("#micFab"), 1200)
                if p_g.locator("#vOrb").is_visible():
                    move_only(p_g, p_g.locator("#vOrb"), 600)
                    p_g.evaluate("""() => {
                      const st = document.getElementById('vState');
                      const orb = document.getElementById('vOrb');
                      if (st) st.textContent = 'Listening: "2 masala dosa, 1 benne masala dosa, 1 filter coffee"...';
                      if (orb) orb.classList.add('rec');
                    }""")
                    pause(p_g, 1600)
                    p_g.evaluate("document.getElementById('vOrb')?.classList.remove('rec')")
                slow_type(p_g, p_g.locator("#vText"), "2 masala dosa, 1 benne masala dosa and 1 filter coffee", delay=30)
                move_and_click(p_g, p_g.locator("#vSend"), 4000)

                add_v = p_g.locator("#vResult button.btn").first
                if add_v.count() > 0 and add_v.is_visible():
                    move_and_click(p_g, add_v, 1500)
                if p_g.locator("#voiceSheet.show").count() > 0:
                    p_g.evaluate("document.getElementById('ov')?.click()")
                    pause(p_g, 600)

            cart_cnt = int((p_g.locator("#cartCount").text_content() or "0").strip() or "0")
            if cart_cnt == 0:
                add_btns = p_g.locator("#menuList [data-inc]")
                for idx in range(min(4, add_btns.count())):
                    move_and_click(p_g, add_btns.nth(idx), 450)

            move_and_click(p_g, p_g.locator("#cartOpen"), 1400)
            move_and_click(p_g, p_g.locator("#placeBtn"), 2200)

            move_and_click(p_g, p_g.locator("#waiterBtn"), 1200)
            water_btn = p_g.locator("#wsBody [data-reason='Water']")
            if water_btn.count() > 0:
                move_and_click(p_g, water_btn, 1600)
            p_g.evaluate("document.getElementById('ov')?.click()")
            pause(p_g, 900)
            ctx_g.storage_state(path=str(GUEST_STATE))
            finish_clip(b_g, ctx_g, "clip_08_guest_voice_budget.webm")

        if start_step <= 4:
            # ── CLIP 09: Waiter Accepts Order + Kitchen Display & Voice Alert ─────
            print("▶ 2B-4: Waiter Accepts Order -> Kitchen Display & Voice")
            b_k, ctx_k = new_ctx(pw)
            p_k = ctx_k.new_page()
            p_k.goto(kitchen_url, wait_until="networkidle")
            pause(p_k, 1200)
            move_and_click(p_k, p_k.locator("#go"), 1500)

            b_w, ctx_w = new_ctx(pw, WAITER_STATE)
            p_w = ctx_w.new_page()
            p_w.on("dialog", lambda d: d.accept())
            p_w.goto(f"{BASE}/waiter", wait_until="networkidle")
            if "login" in p_w.url:
                if meta.get("restaurant_code"):
                    p_w.locator("input[name='restaurant']").fill(meta["restaurant_code"])
                p_w.locator("input[name='username']").fill(meta["waiter_user"])
                p_w.locator("input[name='pin']").fill(meta["waiter_pin"])
                p_w.locator("#go").click()
                p_w.wait_for_url("**/waiter**", timeout=15000)
            pause(p_w, 1600)
            move_and_click(p_w, p_w.locator("#soundBtn"), 700)

            # Clear waiter call if visible
            for _ in range(3):
                if p_w.locator("[data-a='wdone']").count() == 0:
                    break
                try:
                    move_and_click(p_w, p_w.locator("[data-a='wdone']").first, 900)
                except Exception:
                    pause(p_w, 400)

            # Tick every unchecked item safely (grid re-renders on tick and every 3s poll)
            for _ in range(15):
                unchk = p_w.locator("[data-tick]:not(:checked)")
                if unchk.count() == 0:
                    break
                try:
                    loc = unchk.first
                    box = loc.bounding_box()
                    if box:
                        cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
                        p_w.evaluate(f"window.__moveCursor && window.__moveCursor({cx:.1f}, {cy:.1f})")
                        pause(p_w, 250)
                        p_w.evaluate(f"window.__clickRipple && window.__clickRipple({cx:.1f}, {cy:.1f})")
                    loc.click(force=True)
                    pause(p_w, 550)
                except Exception:
                    pause(p_w, 400)

            for _ in range(3):
                accept_btn = p_w.locator("[data-a='accept']:not([disabled])").first
                if accept_btn.count() > 0:
                    try:
                        move_and_click(p_w, accept_btn, 2200)
                        break
                    except Exception:
                        pause(p_w, 400)
            ctx_w.storage_state(path=str(WAITER_STATE))
            finish_clip(b_w, ctx_w, "clip_09a_waiter_accept.webm")

            try:
                p_k.wait_for_selector(".tk", timeout=12000)
            except Exception:
                pass
            pause(p_k, 5500)
            finish_clip(b_k, ctx_k, "clip_09b_kitchen_display.webm")

        # ── CLIP 10: David Explores All Games While Waiting ──────────────────
        print("▶ 2B-5: Guest Explores All Table Games")
        b_g, ctx_g = new_ctx(pw, GUEST_STATE)
        p_g = ctx_g.new_page()
        p_g.on("dialog", lambda d: d.accept())
        p_g.goto(table5_url, wait_until="networkidle")
        p_g.wait_for_selector("#sMain:not(.hidden)", timeout=15000)
        pause(p_g, 1000)

        # Open Games drawer
        move_and_click(p_g, p_g.locator("#sMain .open-games").first, 1500)
        p_g.wait_for_selector(".gx.show .gx-pick", timeout=8000)
        pause(p_g, 1500)

        # Scroll down inside .gx-body to show all available games
        p_g.evaluate("document.querySelector('.gx-body')?.scrollBy({top: 320, behavior: 'smooth'})")
        pause(p_g, 1200)
        p_g.evaluate("document.querySelector('.gx-body')?.scrollTo({top: 0, behavior: 'smooth'})")
        pause(p_g, 800)

        # 1. Open Private Room ("Play with my table")
        room_btn = p_g.locator(".gx-mode[data-mode='room']")
        if room_btn.count() > 0 and room_btn.is_visible():
            move_and_click(p_g, room_btn, 2200)
            move_and_click(p_g, p_g.locator(".gx-back"), 900)

        # 2. Explore Dosa Flip briefly
        dosa_card = p_g.locator(".gx-card[data-g='dosa']")
        if dosa_card.count() > 0:
            move_and_click(p_g, dosa_card, 2600)
            # Tap center of canvas a couple times to flip!
            st_box = p_g.locator(".gx-stage").bounding_box()
            if st_box:
                p_g.mouse.click(st_box["x"] + st_box["width"] * 0.5, st_box["y"] + st_box["height"] * 0.55)
                pause(p_g, 900)
            move_and_click(p_g, p_g.locator(".gx-back"), 900)

        # 3. Explore Lucky Spin (should be unlocked if >= Rs 300!)
        spin_card = p_g.locator(".gx-card[data-g='spin']")
        if spin_card.count() > 0:
            move_and_click(p_g, spin_card, 1800)
            sp_go = p_g.locator("[data-spin]")
            if sp_go.count() > 0 and sp_go.is_visible():
                move_and_click(p_g, sp_go, 5800)
            move_and_click(p_g, p_g.locator(".gx-back"), 900)

        # 4. Explore Housie
        housie_card = p_g.locator(".gx-card[data-g='housie']")
        if housie_card.count() > 0:
            move_and_click(p_g, housie_card, 1800)
            join_h = p_g.locator(".hs [data-join]")
            if join_h.count() > 0 and join_h.is_visible():
                move_and_click(p_g, join_h, 2000)
            move_and_click(p_g, p_g.locator(".gx-back"), 900)

        # 5. Explore Bill Roulette
        roul_card = p_g.locator(".gx-card[data-g='roulette']")
        if roul_card.count() > 0:
            move_and_click(p_g, roul_card, 2000)
            move_and_click(p_g, p_g.locator(".gx-back"), 800)

        # 6. Explore Table Quiz
        quiz_card = p_g.locator(".gx-card[data-g='quiz']")
        if quiz_card.count() > 0:
            move_and_click(p_g, quiz_card, 1800)
            move_and_click(p_g, p_g.locator(".gx-back"), 800)

        move_and_click(p_g, p_g.locator(".gx-close"), 1000)
        ctx_g.storage_state(path=str(GUEST_STATE))
        finish_clip(b_g, ctx_g, "clip_10_games_explore.webm")

    print("\n✅ Phase 2B complete!")


# ===================================================================== PHASE 2C: SERVED -> BILL -> CASHFREE UPI -> REPORT

def run_2c():
    meta = load_meta()
    table5_url = meta.get("table5_url")
    if not table5_url:
        raise RuntimeError("Missing table5_url in demo_meta.json")

    with sync_playwright() as pw:
        wb = pw.chromium.launch(headless=True)
        wp = wb.new_page()
        wake_render(wp)
        wb.close()

        # ── CLIP 11: Waiter Marks Served -> Owner Sees Live Dashboard ────────
        print("▶ 2C-1: Waiter Serves Food & Owner Dashboard Live Update")
        b_w, ctx_w = new_ctx(pw, WAITER_STATE)
        p_w = ctx_w.new_page()
        p_w.on("dialog", lambda d: d.accept())
        p_w.goto(f"{BASE}/waiter", wait_until="networkidle")
        pause(p_w, 1500)
        if p_w.locator("[data-a='prep']").count() > 0:
            move_and_click(p_w, p_w.locator("[data-a='prep']").first, 1200)
        if p_w.locator("[data-a='served']").count() > 0:
            move_and_click(p_w, p_w.locator("[data-a='served']").first, 1800)
        finish_clip(b_w, ctx_w, "clip_11a_waiter_served.webm")

        b_o, ctx_o = new_ctx(pw, OWNER_STATE)
        p_o = ctx_o.new_page()
        p_o.goto(f"{BASE}/dashboard", wait_until="networkidle")
        pause(p_o, 2200)
        # If there's a game prize button (from Lucky Spin!), click Give free ...
        if p_o.locator("[data-a='gprize']").count() > 0:
            move_and_click(p_o, p_o.locator("[data-a='gprize']").first, 1600)
        # Open Table 5 drawer on dashboard
        t5_card = p_o.locator("#gridView .tcard", has_text="Table 5").first
        if t5_card.count() > 0:
            move_and_click(p_o, t5_card, 2000)
            p_o.evaluate("document.getElementById('ov')?.click()")
            pause(p_o, 800)
        # Briefly show 3D floor live status
        move_and_click(p_o, p_o.locator("button[data-view='floor']"), 2500)
        move_and_click(p_o, p_o.locator("button[data-view='grid']"), 1000)
        ctx_o.storage_state(path=str(OWNER_STATE))
        finish_clip(b_o, ctx_o, "clip_11b_owner_live_dashboard.webm")

        # ── CLIP 12: Guest Requests Bill -> Cashfree UPI Link Interface ──────
        print("▶ 2C-2: Guest Requests Bill & Cashfree UPI Payment Interface")
        b_g, ctx_g = new_ctx(pw, GUEST_STATE)
        p_g = ctx_g.new_page()
        p_g.on("dialog", lambda d: d.accept())
        p_g.goto(table5_url, wait_until="networkidle")
        p_g.wait_for_selector("#sMain:not(.hidden)", timeout=15000)
        pause(p_g, 1200)

        # Open Bill tab
        move_and_click(p_g, p_g.locator("button[data-tab='bill']"), 1600)
        if p_g.locator("#reqBill").count() > 0 and not p_g.locator("#reqBill").is_disabled():
            move_and_click(p_g, p_g.locator("#reqBill"), 2200)

        # Scroll gently through Bill view: WhatsApp share, Split Bill, Tip, Pay form
        smooth_scroll(p_g, 250, 900)
        if p_g.locator("#shareWa").count() > 0:
            move_only(p_g, p_g.locator("#shareWa"), 900)
        if p_g.locator("#splitEqual").count() > 0:
            move_only(p_g, p_g.locator("#splitEqual"), 900)
        smooth_scroll(p_g, 520, 900)

        # Enter phone & click Pay -> Cashfree UPI Checkout
        if p_g.locator("#payPhone").count() > 0:
            slow_type(p_g, p_g.locator("#payPhone"), "9876543210", delay=40)
            move_and_click(p_g, p_g.locator("#payBtn"), 5000)
            pause(p_g, 3500)
            print("   → Landed on payment URL:", p_g.url)

        finish_clip(b_g, ctx_g, "clip_12_bill_cashfree.webm")

        # ── CLIP 13: Owner Closes Session & Daily Report ─────────────────────
        print("▶ 2C-3: Owner Dashboard Settlement & Daily Report")
        b_o, ctx_o = new_ctx(pw, OWNER_STATE)
        p_o = ctx_o.new_page()
        p_o.on("dialog", lambda d: d.accept())
        p_o.goto(f"{BASE}/dashboard", wait_until="networkidle")
        pause(p_o, 2200)
        # Settle bill on dashboard so Daily Report shows real collected revenue + sold items!
        if p_o.locator("[data-a='cash']").count() > 0:
            move_and_click(p_o, p_o.locator("[data-a='cash']").first, 2000)
        pause(p_o, 1500)
        if p_o.locator("[data-a='free']").count() > 0:
            move_and_click(p_o, p_o.locator("[data-a='free']").first, 1500)

        # Visit Daily Report
        p_o.goto(f"{BASE}/owner/report", wait_until="networkidle")
        pause(p_o, 2500)
        smooth_scroll(p_o, 320, 1100)
        move_only(p_o, p_o.locator("#csv"), 900)
        move_only(p_o, p_o.locator("#pdf"), 900)
        smooth_scroll(p_o, 0, 800)
        pause(p_o, 1200)
        finish_clip(b_o, ctx_o, "clip_13_dashboard_report.webm")

    print("\n✅ Phase 2C complete!")


if __name__ == "__main__":
    phase = sys.argv[1].lower() if len(sys.argv) > 1 else "2a"
    if phase == "2a":
        run_2a(1)
    elif phase == "2a_from3":
        run_2a(3)
    elif phase == "2b":
        run_2b(1)
    elif phase == "2b_from4":
        run_2b(4)
    elif phase == "2c":
        run_2c()
    elif phase == "2c_report":
        with sync_playwright() as pw:
            b_o, ctx_o = new_ctx(pw, OWNER_STATE)
            p_o = ctx_o.new_page()
            p_o.on("dialog", lambda d: d.accept())
            p_o.goto(f"{BASE}/dashboard", wait_until="networkidle")
            pause(p_o, 2200)
            if p_o.locator("[data-a='cash']").count() > 0:
                move_and_click(p_o, p_o.locator("[data-a='cash']").first, 2000)
            pause(p_o, 1500)
            if p_o.locator("[data-a='free']").count() > 0:
                move_and_click(p_o, p_o.locator("[data-a='free']").first, 1500)
            p_o.goto(f"{BASE}/owner/report", wait_until="networkidle")
            pause(p_o, 2500)
            smooth_scroll(p_o, 320, 1100)
            move_only(p_o, p_o.locator("#csv"), 900)
            move_only(p_o, p_o.locator("#pdf"), 900)
            smooth_scroll(p_o, 0, 800)
            pause(p_o, 1200)
            finish_clip(b_o, ctx_o, "clip_13_dashboard_report.webm")
    else:
        print("Phase not implemented yet:", phase)
