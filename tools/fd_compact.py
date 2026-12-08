# Boils football-data's two spreadsheets (about 8 MB) down to the rows and columns the page uses, in data/fd_rows.json,
# so phones download a few hundred KB instead. The new-leagues file keeps only the latest two seasons of each country.
import json, re, datetime, openpyxl
KEEP = re.compile(r"^(Div|Date|Time|HomeTeam|AwayTeam|Home|Away|FTHG|FTAG|HG|AG|Country|League|Season|HST|AST|HxG|AxG)$|^(B365|Avg|Max|PS)(C)?(H|D|A|>2\.5|<2\.5)$")
def rows(path, sheet_as_div=False):
    out = []
    wb = openpyxl.load_workbook(path, read_only=True)
    for ws in wb.worksheets:
        it = ws.iter_rows(values_only=True); h = next(it, None)
        if not h: continue
        cols = [(i, c) for i, c in enumerate(h) if c and KEEP.match(str(c))]
        for r in it:
            d = {}
            for i, c in cols:
                v = r[i] if i < len(r) else None
                if v is None or v == "": continue
                if isinstance(v, (datetime.datetime, datetime.date)): v = v.strftime("%d/%m/%Y")
                elif isinstance(v, datetime.time): v = v.strftime("%H:%M")
                elif isinstance(v, float) and v.is_integer() and c in ("FTHG", "FTAG", "HG", "AG", "HST", "AST", "Season"): v = int(v)
                d[c] = str(v) if c in ("Season", "Date", "Time") else v
            if sheet_as_div and "Div" not in d: d["Div"] = ws.title
            if d: out.append(d)
    return out
main = rows("data/all-euro-data-2026-2027.xlsx")
new = []
try:
    allnew = rows("data/new_leagues_data.xlsx", sheet_as_div=True)
    by = {}
    for r in allnew: by.setdefault(r.get("Div"), set()).add(str(r.get("Season")))
    keep = {k: sorted(v)[-2:] for k, v in by.items()}
    new = [r for r in allnew if str(r.get("Season")) in keep.get(r.get("Div"), [])]
except Exception as e: print("new leagues:", e)
# football-data's latest results for the new leagues (posted within a day or two; the spreadsheet above lags by up to a week)
try:
    import csv
    div_of = {r.get("Country"): r.get("Div") for r in new if r.get("Country")}
    have = {(r.get("Div"), r.get("Date"), r.get("Home"), r.get("Away")) for r in new}
    added = 0
    with open("data/new_latest_results.csv", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            r = {("B365CA" if k == "B36CA" else k): v for k, v in r.items() if k}   # their file spells one column B36CA
            div = div_of.get(r.get("Country"))
            if not div or not r.get("Home") or r.get("HG") in (None, ""): continue
            d = {}
            for k, v in r.items():
                if v in (None, "") or not KEEP.match(k): continue
                if k in ("HG", "AG"): v = int(float(v))
                elif k not in ("Country", "League", "Season", "Date", "Time", "Home", "Away"):
                    try: v = float(v); v = int(v) if v.is_integer() else v
                    except ValueError: continue
                d[k] = v
            d["Div"] = div
            key = (div, d.get("Date"), d.get("Home"), d.get("Away"))
            if key in have: continue
            have.add(key); new.append(d); added += 1
    print("latest new-league results added:", added)
except FileNotFoundError: pass
except Exception as e: print("new-league latest results:", e)
json.dump({"made": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "main": main, "new": new}, open("data/fd_rows.json", "w"), separators=(",", ":"))
print("main rows", len(main), "new-league rows", len(new))
