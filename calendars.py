"""Reads every published Subsplash calendar and writes all.json for the Events page. New calendars show up on their own."""
import json, datetime
from zoneinfo import ZoneInfo
AZ = ZoneInfo("America/Phoenix")
PAGE = "https://subsplash.com/+f31f/lb/ca/+dg7y4p6?embed&branding"
EVENT = "https://subsplash.com/+f31f/lb/ev/+"
MAIN = "dg7y4p6"
# Runs inside Subsplash's own public calendar page, with the same visitor pass that page gives everyone.
JS = """async () => {
 const key = '968FQ5', pass = JSON.parse(document.getElementById('shoebox-tokens').textContent).apiToken;
 const get = async u => { const r = await fetch('https://core.subsplash.com/events/v2/' + u, {headers: {Authorization: 'Bearer ' + pass}}); if (!r.ok) throw new Error('Subsplash said ' + r.status + ' for ' + u.split('?')[0]); return r.json() };
 const f = 'filter%5Bapp_key%5D=' + key, now = encodeURIComponent(new Date().toISOString().slice(0, 19) + 'Z');
 const cals = (await get('calendars?' + f + '&page%5Bsize%5D=100'))._embedded.calendars.filter(c => c.published), rows = [], rules = {};
 for (const c of cals) {
  for (let n = 1; ; n++) {
   const list = ((await get('events?' + f + '&filter%5Bcalendar.short_code%5D=' + c.short_code + '&filter%5Bend_at%5D=%3E' + now + '&filter%5Bstatus%5D=published&page%5Bnumber%5D=' + n + '&page%5Bsize%5D=50&sort=start_at'))._embedded || {}).events || [];
   for (const e of list) {
    if (e.visibility !== 'public') continue;
    const x = e._embedded || {}, rep = (x['repeating-event'] || {}).id || '', im = (x.images || []).find(i => i.type === 'wide');
    if (rep && !(rep in rules)) rules[rep] = ((await get('repeating-events/' + rep)).repetition_rules || []).join(' ');
    rows.push({cal: c.short_code, id: e.short_code, title: e.title, start: e.start_at, end: e.end_at, all_day: !!e.all_day, url: e.url || '', button: e.url_title || '', image: im ? im.id : '', rule: rules[rep] || ''});
   }
   if (list.length < 50) break;
  }
 }
 return {calendars: cals.map(c => ({id: c.short_code, title: c.title})), rows};
}"""

def clock(t): return t.strftime("%-I:%M%p").lower()

def line_for(start, end, all_day):
    """The line under the title, in Arizona time."""
    last = (end - datetime.timedelta(seconds=1)).date()
    if all_day or (last - start.date()).days > 1:
        if last == start.date(): return start.strftime("%A")
        return f"{start:%B} {start.day} to {'' if last.month == start.month else last.strftime('%B') + ' '}{last.day}"
    if end - start == datetime.timedelta(hours=24): return f"{clock(start)} to {clock(end)} the next day"
    a = clock(start)
    return f"{a[:-2] if a[-2:] == clock(end)[-2:] else a} to {clock(end)}" if end > start else a

def build_all(raw, custom):
    cals = [{"id": c["id"], "title": " ".join(c["title"].split())} for c in raw["calendars"]]
    monthly = next((c["id"] for c in cals if c["title"].lower() == "monthly"), None)
    out = {}
    for r in raw["rows"]:
        title = " ".join(r["title"].split())
        if r["id"] in out:  # Same event on two calendars: list it once, under both.
            if r["cal"] not in out[r["id"]]["cals"]: out[r["id"]]["cals"].append(r["cal"])
            continue
        when = lambda s: datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(AZ)
        start, end = when(r["start"]), when(r["end"])
        c = custom.get(r["id"]) or custom.get(title.lower()) or {}
        e = {"id": r["id"], "date": start.date().isoformat(), "end": max(start.date(), (end - datetime.timedelta(seconds=1)).date()).isoformat(),
             "title": c.get("title", title), "line": c.get("line", line_for(start, end, r["all_day"])), "cals": [r["cal"]], "repeats": bool(r["rule"]),
             "link": r["url"] if r["url"].startswith("https://") else EVENT + r["id"], "button": r["button"] if r["url"].startswith("https://") and r["button"] else "Learn More", "image": r["image"]}
        if "FREQ=WEEKLY" in r["rule"] and "line" not in c: e["line"] += f", every {start:%A}"
        if monthly and "FREQ=MONTHLY" in r["rule"] and monthly not in e["cals"]: e["cals"].append(monthly)
        e["_t"] = start.isoformat()
        out[r["id"]] = e
    if not out: raise ValueError("No events found on any calendar, so the old list stays.")
    events = sorted(out.values(), key=lambda e: (e["date"], e["_t"], e["title"]))
    for e in events: del e["_t"]
    return {"updated": datetime.datetime.now(AZ).strftime("%Y-%m-%d"), "main": MAIN, "calendars": sorted(cals, key=lambda c: c["id"] != MAIN), "events": events}

def read_all():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        page = p.chromium.launch().new_page()
        page.goto(PAGE, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("#shoebox-tokens", state="attached", timeout=60000)
        return page.evaluate(JS)

if __name__ == "__main__":
    data = build_all(read_all(), json.load(open("custom.json")))
    json.dump(data, open("all.json", "w"), indent=1, ensure_ascii=False)
    for c in data["calendars"]: print(c["title"], "|", sum(c["id"] in e["cals"] for e in data["events"]), "events")
    for e in data["events"]: print(e["date"], e["title"], "|", e["line"])
