"""Reads Passion Creek's Subsplash calendar and writes events.json for the homepage."""
import json, re, sys, datetime
from zoneinfo import ZoneInfo
CAL = "https://subsplash.com/+f31f/lb/ca/+dg7y4p6?embed&branding"
HANGOUTS = "https://subsplash.com/+f31f/lb/ca/+chz9md5?embed&branding"
LINK = "https://subsplash.com/+f31f/lb/ev/+"
MONTHS = "January February March April May June July August September October November December".split()
# These repeat on their own on the homepage, so skip them here.
REPEATING = {"start here", "start here class", "serve here", "serve here class", "set up", "saturday set up", "saturday setup"}

def parse(text):
    """'June 20 - 25, 2027 MST' -> (first day, line under the title)"""
    s = re.sub(r"\s+[A-Z]{2,4}$", "", re.sub(r"[\u2013\u2014]", "-", " ".join(text.split())))
    mon = "(" + "|".join(MONTHS) + ")"
    # Runs past midnight: "January 24, 7:00pm - January 25, 2027 7:00pm"
    t = r"(\d+(?::\d+)?\s*[ap]m)"
    n = re.match(mon + r" (\d+)(?:, (\d{4}))?,?(?: from| at)? " + t + " - " + mon + r" (\d+), (\d{4}),?(?: at)? " + t + "$", s, re.I)
    if n:
        m1, d1, y1, t1, m2, d2, y2, t2 = n.groups()
        end = datetime.date(int(y2), MONTHS.index(m2) + 1, int(d2))
        start = datetime.date(int(y1 or y2), MONTHS.index(m1) + 1, int(d1))
        if start > end: start = start.replace(year=start.year - 1)
        return start.isoformat(), f"{t1} to {t2} the next day" if (end - start).days == 1 else f"{m1} {d1} to {m2 + ' ' if m2 != m1 else ''}{d2}"
    m = re.match(mon + r" (\d+)(?:, (\d{4}))?(?: - (?:" + mon + r" )?(\d+), (\d{4}))?(.*)$", s)
    if not m: raise ValueError("Could not read this date: " + text)
    m1, d1, y1, m2, d2, y2, rest = m.groups()
    if not (y1 or y2): raise ValueError("No year in this date: " + text)
    start = datetime.date(int(y1 or y2), MONTHS.index(m1) + 1, int(d1))
    time = re.sub(r"^\s*(from|at)\s+", "", rest).strip()
    if d2:
        line = f"{m1} {d1} to {m2 + ' ' if m2 and m2 != m1 else ''}{d2}"
    elif time:
        line = time.replace(" - ", " to ")
    else:
        line = start.strftime("%A")
    return start.isoformat(), line

def build(rows, custom):
    out = []
    for title, when, href in rows:
        title = " ".join(title.split())
        if title.lower() in REPEATING: continue
        i = re.search(r"/ev/\+([a-z0-9]+)", href)[1]
        try:
            date, line = parse(when)
        except ValueError as err:
            # One date we can't read shouldn't stop the whole list from updating.
            print("SKIPPED", title, "|", err)
            continue
        if title.startswith("Prayer Gathering:"): title = "Prayer Gathering"
        c = custom.get(i, {})
        out.append({"id": i, "date": date, "title": c.get("title", title), "line": c.get("line", line), "link": LINK + i})
    if not out: raise ValueError("No events found, so the old list stays.")
    return sorted(out, key=lambda e: e["date"])

def read():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        page = p.chromium.launch().new_page()
        page.goto(CAL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector('a[href*="/lb/ev/+"] h2', timeout=60000)
        page.wait_for_timeout(3000)
        return page.eval_on_selector_all('a[href*="/lb/ev/+"]', "a=>a.map(e=>[e.querySelector('h2').innerText,e.querySelector('h3').innerText,e.getAttribute('href')])")

def read_hangouts():
    """The Hangouts calendar is often empty, so an empty list only counts if Subsplash says so."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        page = p.chromium.launch().new_page()
        page.goto(HANGOUTS, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_function("""()=>document.querySelector('a[href*="/lb/ev/+"] h2') || /no upcoming events/i.test(document.body.innerText)""", timeout=60000)
        page.wait_for_timeout(3000)
        rows = page.eval_on_selector_all('a[href*="/lb/ev/+"]', "a=>a.map(e=>[e.querySelector('h2').innerText,e.querySelector('h3').innerText,e.getAttribute('href')])")
        if not rows and "no upcoming events" not in page.inner_text("body").lower(): raise ValueError("Could not tell if the hangouts calendar is empty.")
        return rows

if __name__ == "__main__":
    events = build(read(), json.load(open("custom.json")))
    now = datetime.datetime.now(ZoneInfo("America/Phoenix"))
    json.dump({"updated": now.strftime("%Y-%m-%d"), "events": events}, open("events.json", "w"), indent=1, ensure_ascii=False)
    print(len(events), "events"); [print(e["date"], e["title"], "|", e["line"]) for e in events]
    # Hangouts page. If this part fails, the homepage list above is already saved and the old hangouts list stays.
    try:
        rows = read_hangouts()
        hangouts = build(rows, json.load(open("custom.json"))) if rows else []
        json.dump({"updated": now.strftime("%Y-%m-%d"), "events": hangouts}, open("hangouts.json", "w"), indent=1, ensure_ascii=False)
        print(len(hangouts), "hangouts"); [print(e["date"], e["title"], "|", e["line"]) for e in hangouts]
    except Exception as err:
        print("Hangouts were not updated:", err)
