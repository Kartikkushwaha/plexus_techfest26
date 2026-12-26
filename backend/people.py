"""Reading participant lists (.xlsx / .csv) and matching names and phone numbers."""
import csv
import io
import re

import db
from certificate import clean


def clean_name(s):
    """'Ram Bansal Bansal' -> 'Ram Bansal' (Unstop repeats surnames). Initials are kept."""
    out = []
    for w in clean(s).split(" "):
        if len(w) < 3 or not out or w.lower() != out[-1].lower():
            out.append(w)
    return " ".join(out)


def match_name(s):
    return clean_name(re.sub(r"[.]", " ", str(s or ""))).lower()


def digits(s):
    s = str(s or "").strip()
    return re.sub(r"\D", "", s[:-2] if re.fullmatch(r"\d+\.0", s) else s)


def phone10(s):
    return digits(s)[-10:]


def store_phone(s):
    d = digits(s)
    indian = len(d) <= 10 or (len(d) == 12 and d.startswith("91")) or (len(d) == 11 and d.startswith("0"))
    return d[-10:] if indian else "+" + d


def _rows(filename, data):
    if filename.lower().endswith(".xlsx"):
        from openpyxl import load_workbook
        ws = load_workbook(io.BytesIO(data), read_only=True, data_only=True).worksheets[0]
        return [["" if v is None else str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)
                 for v in r] for r in ws.iter_rows(values_only=True)]
    if filename.lower().endswith(".csv"):
        return list(csv.reader(io.StringIO(data.decode("utf-8-sig", errors="replace"), newline="")))
    raise ValueError("Upload a .xlsx or .csv file.")


COLUMNS = {
    "name": ("name", "candidate's name", "full name", "participant name"),
    "email": ("email", "candidate's email", "email id"),
    "phone": ("phone", "candidate's mobile", "mobile", "phone number", "mobile number"),
    "college": ("college", "candidate's organisation", "college name", "organisation", "institute"),
    "event": ("event", "event name"),
}


def read_file(filename, data, event=""):
    rows = [r for r in _rows(filename or "", data) if any(c.strip() for c in r)]
    if len(rows) < 2:
        raise ValueError("The file has no participants.")
    head = [clean(h).lower() for h in rows[0]]
    col = {k: next((head.index(n) for n in names if n in head), None) for k, names in COLUMNS.items()}
    if col["name"] is None or col["phone"] is None:
        raise ValueError("Name and Phone columns were not found.")
    if col["event"] is None and not event:
        raise ValueError("There is no Event column. Type the event name first.")
    people, bad = [], []
    for n, r in enumerate(rows[1:], 2):
        r = r + [""] * (len(head) - len(r))
        p = {k: clean(r[i]) if i is not None else "" for k, i in col.items()}
        p["event"] = event or p["event"]
        if re.fullmatch(r"DeletedUser\d+", p["name"], re.I):
            continue
        if "E+" in p["phone"].upper() or len(phone10(p["phone"])) != 10 or not p["name"] or not p["event"]:
            bad.append(n)  # e.g. 9.23266E+11: Excel has destroyed this number
            continue
        people.append(p)
    return people, bad


def save(people, added_by="import"):
    """One row per phone number per event. Known people get their details refreshed."""
    added = 0
    with db.cursor() as cur:
        for p in people:
            cur.execute("""
                INSERT INTO tf_participants (name, email, phone, phone10, college, event, added_by)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (phone10, event) DO UPDATE SET
                    name = EXCLUDED.name,
                    email = COALESCE(NULLIF(EXCLUDED.email, ''), tf_participants.email),
                    college = COALESCE(NULLIF(EXCLUDED.college, ''), tf_participants.college)
                RETURNING (xmax = 0) AS is_new""",
                        (clean_name(p["name"])[:120], clean(p.get("email")).lower()[:200], store_phone(p["phone"]),
                         phone10(p["phone"]), clean(p.get("college"))[:250], clean(p["event"])[:120], added_by))
            added += cur.fetchone()["is_new"]
    return added, len(people) - added


def find(name, phone, event):
    row = db.one("SELECT * FROM tf_participants WHERE phone10=%s AND event=%s", (phone10(phone), event))
    return row if row and match_name(row["name"]) == match_name(name) else None
