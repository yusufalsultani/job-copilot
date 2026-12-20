"""Visible-browser form auto-fill.

Fills common application fields, uploads the tailored resume, highlights the
Submit button and then waits. It NEVER clicks Submit: you do that yourself.
The browser stays open until you close the window.
"""
import re
import threading
import time
from pathlib import Path

from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

from app.resume_render import load_master

STATUS: dict = {"state": "idle"}
REFILL = threading.Event()
ACTIVE_STATES = {"starting", "running", "waiting_for_user"}

FIELD_SELECTOR = (
    "input:not([type=hidden]):not([type=submit]):not([type=button]):not([type=image])"
    ":not([type=reset]):not([type=checkbox]):not([type=radio]):not([type=file])"
    ":not([type=password]), textarea"
)

DESCRIBE_JS = r"""
els => els.map((el, i) => {
  const parts = [];
  if (el.labels) for (const l of el.labels) parts.push(l.innerText);
  const lb = el.getAttribute('aria-labelledby');
  if (lb) for (const id of lb.split(/\s+/)) {
    const n = document.getElementById(id);
    if (n) parts.push(n.innerText);
  }
  const wrap = el.closest('label');
  if (wrap) parts.push(wrap.innerText);
  const r = el.getBoundingClientRect();
  const cs = getComputedStyle(el);
  return {
    i,
    tag: el.tagName.toLowerCase(),
    type: (el.getAttribute('type') || 'text').toLowerCase(),
    name: el.getAttribute('name') || '',
    id: el.id || '',
    placeholder: el.getAttribute('placeholder') || '',
    aria: el.getAttribute('aria-label') || '',
    ac: el.getAttribute('autocomplete') || '',
    label: parts.join(' '),
    value: el.value || '',
    visible: r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none',
    disabled: !!(el.disabled || el.readOnly),
  };
})
"""

FILE_DESCRIBE_JS = r"""
els => els.map((el, i) => {
  const parts = [el.name, el.id, el.accept, el.getAttribute('aria-label')];
  if (el.labels) for (const l of el.labels) parts.push(l.innerText);
  const wrap = el.closest('div, fieldset, section');
  if (wrap) parts.push((wrap.innerText || '').slice(0, 120));
  return { i, text: parts.filter(Boolean).join(' ').toLowerCase() };
})
"""

HIGHLIGHT_JS = r"""
() => {
  const re = /submit|apply|send application/i;
  const cands = [...document.querySelectorAll('button, input[type=submit], [role=button]')]
    .filter(b => re.test(((b.innerText || b.value) || '').trim()));
  const target = cands[cands.length - 1];
  if (!target) return null;
  target.style.outline = '4px solid #e11';
  target.scrollIntoView({ block: 'center' });
  return ((target.innerText || target.value) || '').trim();
}
"""

BANNER_JS = r"""
() => {
  if (document.getElementById('__copilot_banner')) return;
  const b = document.createElement('div');
  b.id = '__copilot_banner';
  b.textContent = 'Job Copilot: review every field, then click Submit yourself.';
  b.style.cssText = 'position:fixed;top:0;left:0;right:0;z-index:2147483647;background:#111;color:#fff;font:14px Arial;padding:6px 12px;text-align:center;pointer-events:none;opacity:.92';
  document.body.appendChild(b);
}
"""


def build_profile(master: dict) -> dict:
    c = master["contact"]
    parts = c["name"].split()
    return {
        "first_name": parts[0],
        "last_name": " ".join(parts[1:]),
        "full_name": c["name"],
        "email": c["email"],
        "phone": c["phone"],
        "linkedin": c["linkedin"],
        "github": c["github"],
        "location": c["location"],
    }


def _field_text(d: dict) -> str:
    return " ".join(
        [d["name"], d["id"], d["placeholder"], d["aria"], d["ac"], d["label"]]
    ).lower()


def pick_value(d: dict, profile: dict, cover_note: str, answers: dict):
    """Return (what, value) for a field, or None if we don't recognise it."""
    t = _field_text(d)

    # Explicit answers from the caller win (matched by a phrase in the label).
    for key, val in answers.items():
        if key.strip() and key.lower() in t:
            return f"answer: {key}", val

    if d["type"] == "email" or re.search(r"e-?mail", t):
        return "email", profile["email"]
    if d["type"] == "tel" or re.search(r"phone|mobile|contact[\s_-]*number", t):
        return "phone", profile["phone"]
    if re.search(r"first[\s_-]*name|given[\s_-]*name|\bfname\b", t):
        return "first name", profile["first_name"]
    if re.search(r"last[\s_-]*name|sur[\s_-]*name|family[\s_-]*name|\blname\b", t):
        return "last name", profile["last_name"]
    if re.search(r"linked[\s_-]*in", t):
        return "linkedin", profile["linkedin"]
    if re.search(r"git[\s_-]*hub", t):
        return "github", profile["github"]
    if (
        d["name"].lower() in ("name", "fullname", "full_name")
        or d["ac"].lower() == "name"
        or re.search(r"full[\s_-]*name|your[\s_-]*name", t)
    ):
        return "full name", profile["full_name"]
    if d["tag"] == "textarea" and cover_note and re.search(
        r"cover|additional information|anything else|comments|note to", t
    ):
        return "cover note", cover_note
    if d["tag"] == "input" and re.search(
        r"\bcity\b|\blocation\b|where are you (based|located)", t
    ):
        return "location", profile["location"]
    return None


def _fill_frame(frame, profile, cover_note, answers, pdf_path, report) -> int:
    try:
        descs = frame.eval_on_selector_all(FIELD_SELECTOR, DESCRIBE_JS)
    except Exception:
        return 0

    visible = 0
    for d in descs:
        if not d["visible"] or d["disabled"]:
            continue
        visible += 1
        if d["value"].strip():
            continue  # never overwrite something already there
        picked = pick_value(d, profile, cover_note, answers)
        if not picked:
            label = (d["label"] or d["aria"] or d["placeholder"] or d["name"]).strip()
            report["skipped"].append(label[:60] or f"(unlabeled {d['tag']})")
            continue
        what, value = picked
        if not value:
            continue
        try:
            frame.locator(FIELD_SELECTOR).nth(d["i"]).fill(value, timeout=3000)
            report["filled"].append(what)
        except Exception:
            report["skipped"].append(f"{what} (fill failed)")

    return visible


UPLOAD_BTN_RE = re.compile(
    r"attach|upload|choose file|browse|select file|add file", re.I
)


def _upload_resume(page, pdf_path, report):
    """Method 1: attach straight to a resume-looking <input type=file> (works even
    when it is hidden). Method 2: click an Attach/Upload button and answer the
    file chooser. Any failure is recorded in report['upload_note']."""
    for frame in page.frames:
        try:
            files = frame.eval_on_selector_all("input[type=file]", FILE_DESCRIBE_JS)
        except Exception:
            continue
        pick = None
        for f in files:
            tx = f["text"]
            if re.search(r"resume|\bcv\b|curriculum", tx) and not (
                "cover" in tx and "resume" not in tx
            ):
                pick = f["i"]
                break
        if pick is None and len(files) == 1:
            pick = files[0]["i"]
        if pick is not None:
            try:
                frame.locator("input[type=file]").nth(pick).set_input_files(
                    str(pdf_path), timeout=5000
                )
                report["file"] = Path(pdf_path).name
                return
            except Exception as e:
                report["upload_note"] = f"direct attach failed: {e!r}"[:200]

    for frame in page.frames:
        for role in ("button", "link"):
            try:
                loc = frame.get_by_role(role, name=UPLOAD_BTN_RE)
                count = min(loc.count(), 4)
            except Exception:
                continue
            for k in range(count):
                try:
                    with page.expect_file_chooser(timeout=2500) as fc:
                        loc.nth(k).click(timeout=2000)
                    fc.value.set_files(str(pdf_path))
                    report["file"] = Path(pdf_path).name
                    return
                except Exception:
                    continue

    if not report.get("upload_note"):
        report["upload_note"] = "no resume upload control found on this page"


def _fill_page(page, profile, cover_note, answers, pdf_path, report) -> int:
    total = 0
    for frame in page.frames:  # includes embedded iframes (e.g. Greenhouse embeds)
        total += _fill_frame(frame, profile, cover_note, answers, pdf_path, report)
    if pdf_path and not report["file"]:
        _upload_resume(page, pdf_path, report)
    return total


def _wait_for_form(page):
    try:
        page.wait_for_selector(FIELD_SELECTOR, state="visible", timeout=15000)
    except Exception:
        pass
    page.wait_for_timeout(2500)  # let SPAs and iframes finish rendering


def _try_open_application(page) -> bool:
    """If no fields are visible, click an 'Apply' link/button (never Submit)."""
    pattern = re.compile(r"^\s*apply( now| for this (job|position|role))?\s*$", re.I)
    for role in ("link", "button"):
        try:
            loc = page.get_by_role(role, name=pattern).first
            if loc.count():
                loc.click(timeout=3000)
                page.wait_for_timeout(3000)
                return True
        except Exception:
            continue
    return False


def _highlight_submit(page):
    found = None
    for frame in page.frames:
        try:
            txt = frame.evaluate(HIGHLIGHT_JS)
            if txt:
                found = txt
        except Exception:
            continue
    try:
        page.evaluate(BANNER_JS)
    except Exception:
        pass
    return found


def _run_fill(page, profile, pdf_path, cover_note, answers):
    report = {"filled": [], "skipped": [], "file": None, "upload_note": None}
    _wait_for_form(page)
    total = _fill_page(page, profile, cover_note, answers, pdf_path, report)
    if total == 0 and _try_open_application(page):
        _wait_for_form(page)
        total = _fill_page(page, profile, cover_note, answers, pdf_path, report)
    STATUS.update(
        {
            "filled": report["filled"],
            "skipped_fields": list(dict.fromkeys(report["skipped"])),
            "resume_uploaded": report["file"],
            "upload_note": None if report["file"] else report.get("upload_note"),
            "fields_seen": total,
            "submit_button_highlighted": _highlight_submit(page),
        }
    )


def _session(url, pdf_path, cover_note, answers):
    try:
        profile = build_profile(load_master())
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=False, channel="msedge")
            except Exception:
                browser = p.chromium.launch(headless=False)
            ctx = browser.new_context(no_viewport=True)
            page = ctx.new_page()
            STATUS["state"] = "running"
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            _run_fill(page, profile, pdf_path, cover_note, answers)
            STATUS["state"] = "waiting_for_user"

            # Stay open until the user closes the browser. Never submit.
            while True:
                try:
                    ctx.wait_for_event("close", timeout=500)
                    break
                except PWTimeout:
                    pass
                except Exception:
                    break
                if REFILL.is_set():
                    REFILL.clear()
                    STATUS["state"] = "running"
                    current = ctx.pages[-1] if ctx.pages else page
                    _run_fill(current, profile, pdf_path, cover_note, answers)
                    STATUS["state"] = "waiting_for_user"
        STATUS["state"] = "closed"
    except Exception as e:  # report instead of crashing the thread silently
        STATUS["state"] = "error"
        STATUS["error"] = repr(e)


def start_session(url: str, pdf_path, cover_note: str, answers: dict):
    STATUS.clear()
    STATUS.update({"state": "starting", "url": url})
    REFILL.clear()
    threading.Thread(
        target=_session, args=(url, pdf_path, cover_note, answers), daemon=True
    ).start()