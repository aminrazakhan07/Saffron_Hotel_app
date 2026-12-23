"""Saare business rules yahan code mein hain; LLM in ko badal nahi sakta."""
import csv, re, threading, uuid
from datetime import datetime, date, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Karachi")
DATA = Path(__file__).parent / "data"
LOCK = threading.Lock()

def now():
    return datetime.now(TZ)

MENU = {c: (n, int(p)) for c, n, p in (x.split("|") for x in """S1|Chicken corn soup|450
S2|Vegetable spring rolls (6)|550
S3|Dahi baray|400
S4|Fish fingers (8)|950
M1|Chicken karahi (half)|1400
M2|Mutton karahi (half)|2600
M3|Chicken biryani (single)|550
M4|Daal makhani|700
M5|Grilled chicken with vegetables|1250
M6|Beef burger with fries|900
M7|Vegetable Alfredo pasta|1100
B1|Chicken tikka (quarter)|500
B2|Seekh kebab, beef (4)|900
B3|Malai boti (8 pieces)|950
R1|Tandoori roti|40
R2|Garlic naan|180
D1|Gulab jamun (4)|350
D2|Kheer|300
D3|Chocolate brownie|500
K1|Mint margarita|350
K2|Sweet or salted lassi|300
K3|Soft drink (345 ml)|150
K4|Mineral water (500 ml)|80""".splitlines())}
FEES = {"clifton": 100, "dha": 150, "saddar": 200, "pechs": 250}
TABLES = {1: 2, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 4, 8: 6, 9: 6, 10: 10}
FILES = {
    "orders": "order_id,name,email,address,items,quantity,total,status,created_at",
    "reservations": "reservation_id,name,email,date,start_time,party_size,table_no,status",
    "complaints": "complaint_id,order_id,description,status,created_at",
}

def rows(kind):
    path = DATA / f"{kind}.csv"
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def save(kind, row):
    DATA.mkdir(exist_ok=True)
    path = DATA / f"{kind}.csv"
    new = not path.exists()
    # CSV formula injection se bachao
    row = {k: "'" + v if isinstance(v, str) and v[:1] in "=+-@" else v for k, v in row.items()}
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FILES[kind].split(","))
        if new:
            w.writeheader()
        w.writerow(row)

def new_id(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"

def valid_email(e):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e.strip()))

def opening(d: date):
    return time(14, 0) if d.weekday() == 4 else time(12, 0)

def price_order(name, email, address, area, items: dict[str, int]):
    if not name.strip() or not address.strip():
        return {"error": "Name and address are required."}
    if not valid_email(email):
        return {"error": "Invalid email."}
    fee = FEES.get(area.strip().lower())
    if fee is None:
        return {"error": "We deliver only to Clifton, DHA, Saddar and PECHS."}
    if not items:
        return {"error": "No item selected."}
    merged = {}
    for code, qty in items.items():
        merged[code.upper()] = merged.get(code.upper(), 0) + qty
    items = merged
    lines, subtotal = [], 0
    for code, qty in items.items():
        code = code.upper()
        if code not in MENU:
            return {"error": f"Code {code} is not on the menu."}
        if not 1 <= qty <= 20:
            return {"error": "Quantity of each item must be 1 to 20; contact the manager for more."}
        item, price = MENU[code]
        lines.append(f"{qty} x {item}")
        subtotal += qty * price
    if subtotal < 800:
        return {"error": f"Minimum order is Rs 800; yours is Rs {subtotal}."}
    return {"name": name.strip(), "email": email.strip(), "address": f"{address.strip()}, {area.strip()}",
            "items": "; ".join(lines), "quantity": sum(items.values()),
            "subtotal": subtotal, "delivery_fee": fee, "total": subtotal + fee}

def place_order(draft, at=None):
    at = at or now()
    if not opening(at.date()) <= at.time() <= time(22, 15):
        return {"error": "Delivery orders are closed at this time."}
    row = {k: v for k, v in draft.items() if k in FILES["orders"].split(",")}
    row |= {"order_id": new_id("ORD"), "status": "confirmed", "created_at": at.isoformat(timespec="seconds")}
    with LOCK:
        save("orders", row)
    return {"order_id": row["order_id"], "total": row["total"], "status": "confirmed"}

def book_table(name, email, day: str, start: str, party: int, at=None):
    at = at or now()
    if not name.strip() or not valid_email(email):
        return {"error": "Invalid name or email."}
    try:
        d = date.fromisoformat(day)
        t = datetime.strptime(start, "%H:%M").time()
    except ValueError:
        return {"error": "Use date YYYY-MM-DD and time HH:MM (24 hour)."}
    begin = datetime.combine(d, t, TZ)
    if begin <= at:
        return {"error": "You cannot book a past time."}
    if (d - at.date()).days > 30:
        return {"error": "Bookings open only 30 days ahead."}
    if not opening(d) <= t <= time(21, 30):
        return {"error": f"Bookings on this day run from {opening(d):%H:%M} to 21:30."}
    if not 1 <= party <= 10:
        return {"error": "1 to 10 persons; contact the manager for more."}

    def free_table(slot):
        taken = {int(r["table_no"]) for r in rows("reservations")
                 if r["status"] == "confirmed" and r["date"] == day
                 and abs(datetime.combine(d, time.fromisoformat(r["start_time"]), TZ) - slot) < timedelta(minutes=90)}
        fits = sorted((seats, no) for no, seats in TABLES.items() if seats >= party and no not in taken)
        return fits[0][1] if fits else None

    with LOCK:  # check aur save ek sath, taake double booking na ho
        table = free_table(begin)
        if table is None:
            slot, last = datetime.combine(d, opening(d), TZ), datetime.combine(d, time(21, 30), TZ)
            free = []
            while slot <= last:
                if slot > at and free_table(slot):
                    free.append(slot)
                slot += timedelta(minutes=30)
            free.sort(key=lambda s: abs(s - begin))
            return {"error": "No table is free at this time.", "suggested_times": [f"{s:%H:%M}" for s in free[:3]]}
        rid = new_id("RES")
        save("reservations", {"reservation_id": rid, "name": name.strip(), "email": email.strip(), "date": day,
                              "start_time": f"{t:%H:%M}", "party_size": party, "table_no": table, "status": "confirmed"})
    return {"reservation_id": rid, "table_no": table, "date": day, "start_time": f"{t:%H:%M}"}

def record_complaint(order_id, email, description, at=None):
    at = at or now()
    order = next((r for r in rows("orders") if r["order_id"] == order_id.strip().upper()
                  and r["email"].lower() == email.strip().lower()), None)
    if order is None:
        # Jaan boojh kar ek hi jawab: doosre customer ka Order ID zahir na ho
        return {"error": "No order found for this Order ID and email."}
    if at - datetime.fromisoformat(order["created_at"]) > timedelta(hours=24):
        return {"error": "Complaints must be made within 24 hours; please contact the manager."}
    if not description.strip():
        return {"error": "Please describe the problem."}
    cid = new_id("CMP")
    with LOCK:
        save("complaints", {"complaint_id": cid, "order_id": order["order_id"], "description": description.strip(),
                            "status": "open", "created_at": at.isoformat(timespec="seconds")})
    return {"complaint_id": cid, "note": "A manager will review it within 2 working days."}

def availability(day: str, party: int, at=None):
    """Har adhe ghante ke start time par khali (aur munasib) table numbers. Customer data shamil nahi."""
    at = at or now()
    try:
        d = date.fromisoformat(day)
    except ValueError:
        return {"error": "Date YYYY-MM-DD mein ho."}
    if not 0 <= (d - at.date()).days <= 30:
        return {"error": "Aaj se 30 din tak ki date dein."}
    if not 1 <= party <= 10:
        return {"error": "1 se 10 afraad."}
    booked = [(int(r["table_no"]), datetime.combine(d, time.fromisoformat(r["start_time"]), TZ))
              for r in rows("reservations") if r["status"] == "confirmed" and r["date"] == day]
    slot, last = datetime.combine(d, opening(d), TZ), datetime.combine(d, time(21, 30), TZ)
    slots = {}
    while slot <= last:
        if slot > at:
            free = [no for no, seats in TABLES.items() if seats >= party
                    and not any(n == no and abs(s - slot) < timedelta(minutes=90) for n, s in booked)]
            if free:
                slots[f"{slot:%H:%M}"] = free
        slot += timedelta(minutes=30)
    return {"date": day, "party_size": party, "slots": slots}