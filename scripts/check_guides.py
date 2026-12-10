"""Check Thor guides against the rules every guide must meet.

Usage: python3 scripts/check_guides.py [guides/name.html ...]
With no arguments it checks every guide in guides/.

Checks:
  - works offline: no external scripts, styles, images, fonts or frames
  - every inline script passes `node --check`
  - has a <title> (the app's guide list shows it)
  - at the Thor bottom-screen sizes: no sideways scrolling, no script errors,
    pure black background, no visible text under 13px
  - progress saving: something is written to localStorage after the first tap
Screenshots go to shots/ so a person can look at them.
Exits 1 if any guide fails.
"""
import asyncio
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "shots"
VIEWPORTS = [(360, 413, 3), (393, 451, 2.75), (432, 496, 2.5)]

EXTERNAL = re.compile(
    r"""<(?:script|link|img|iframe|source|video|audio)\b[^>]*?\b(?:src|href)\s*=\s*["']?\s*(?:https?:)?//"""
    r"""|url\(\s*["']?\s*(?:https?:)?//"""
    r"""|@import\s+["']?\s*(?:https?:)?//""",
    re.I,
)
SCRIPT = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.I | re.S)

# Smallest visible font size, page background, and horizontal overflow.
MEASURE = """() => {
  let min = 99, where = '';
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) {
    const n = walk.currentNode;
    if (!n.textContent.trim()) continue;
    const el = n.parentElement;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity === 0) continue;
    const fs = parseFloat(cs.fontSize);
    if (fs < min) { min = fs; where = n.textContent.trim().slice(0, 40); }
  }
  const bg = getComputedStyle(document.body).backgroundColor;
  const htmlBg = getComputedStyle(document.documentElement).backgroundColor;
  return { min, where, bg, htmlBg,
           sw: document.documentElement.scrollWidth, vw: window.innerWidth };
}"""

BLACK = {"rgb(0, 0, 0)", "rgba(0, 0, 0, 0)"}


def static_checks(path, text):
    problems = []
    m = EXTERNAL.search(text)
    if m:
        problems.append(f"loads something from the internet: {m.group(0)[:80]}")
    if not re.search(r"<title[^>]*>\s*\S", text, re.I):
        problems.append("no <title>")
    for i, (attrs, body) in enumerate(SCRIPT.findall(text)):
        if "src=" in attrs.lower() or not body.strip():
            continue
        t = re.search(r"type\s*=\s*[\"']?([^\"'\s>]+)", attrs, re.I)
        if t and t.group(1).lower() not in ("text/javascript", "application/javascript", "module"):
            continue  # JSON data blocks and the like
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
            f.write(body)
        r = subprocess.run(["node", "--check", f.name], capture_output=True, text=True)
        Path(f.name).unlink()
        if r.returncode:
            lines = r.stderr.strip().splitlines()
            err = next((l for l in lines if "Error" in l), "syntax error")
            problems.append(f"script {i + 1} has a syntax error: {err}")
    return problems


async def browser_checks(pw, path):
    problems = []
    browser = await pw.chromium.launch()
    url = path.resolve().as_uri()
    SHOTS.mkdir(exist_ok=True)
    try:
        for w, h, scale in VIEWPORTS:
            ctx = await browser.new_context(
                viewport={"width": w, "height": h}, device_scale_factor=scale,
                has_touch=True, is_mobile=True,
            )
            page = await ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            await page.goto(url)
            await page.wait_for_timeout(300)
            m = await page.evaluate(MEASURE)
            tag = f"{w}x{h}"
            if m["sw"] > w or m["vw"] > w:
                problems.append(f"{tag}: scrolls sideways ({max(m['sw'], m['vw'])}px wide in a {w}px screen)")
            if m["min"] < 13:
                problems.append(f"{tag}: text at {m['min']}px is under 13px (\"{m['where']}\")")
            if m["bg"] not in BLACK or (m["bg"] == "rgba(0, 0, 0, 0)" and m["htmlBg"] not in BLACK):
                problems.append(f"{tag}: background is {m['bg']}, not pure black")
            for e in errors:
                problems.append(f"{tag}: script error: {e[:120]}")
            await page.screenshot(path=str(SHOTS / f"{path.stem}-{tag}.png"))
            await ctx.close()

        # Progress saving: tap the first tappable row and see that localStorage changes.
        ctx = await browser.new_context(viewport={"width": 393, "height": 451}, has_touch=True, is_mobile=True)
        page = await ctx.new_page()
        await page.goto(url)
        await page.wait_for_timeout(300)
        before = await page.evaluate("() => JSON.stringify(Object.assign({}, localStorage))")
        target = page.locator(".step, [data-step], [data-id]").first
        if await target.count():
            await target.click()
            await page.wait_for_timeout(300)
            after = await page.evaluate("() => JSON.stringify(Object.assign({}, localStorage))")
            if after == before:
                problems.append("tapping the first step saved nothing to localStorage")
        else:
            problems.append("note: couldn't find a step to tap, so progress saving wasn't tested")
        await ctx.close()
    finally:
        await browser.close()
    return problems


async def main(paths):
    failed = False
    async with async_playwright() as pw:
        for p in paths:
            text = p.read_text(encoding="utf-8", errors="replace")
            problems = static_checks(p, text) + await browser_checks(pw, p)
            hard = [x for x in problems if not x.startswith("note:")]
            print(("FAIL " if hard else "ok   ") + p.name)
            for x in problems:
                print("     - " + x)
            failed |= bool(hard)
    return 1 if failed else 0


if __name__ == "__main__":
    args = [Path(a) for a in sys.argv[1:]] or sorted((ROOT / "guides").glob("*.htm*"))
    if not args:
        print("no guides to check")
        sys.exit(0)
    sys.exit(asyncio.run(main(args)))
