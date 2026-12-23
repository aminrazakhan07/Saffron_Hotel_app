import tempfile
from datetime import datetime
from pathlib import Path
import tools
from agent import Session, confirm_order

tools.DATA = Path(tempfile.mkdtemp())
at = datetime(2026, 12, 23, 13, 0, tzinfo=tools.TZ)
book = lambda t="19:00", n=10: tools.book_table("abc", "abc@example.com", "2026-12-24", t, n, at)
order = tools.price_order("abc", "abc@example.com", "House 1", "Clifton", {"M3": 2})

assert order["total"] == 1200; print("1 order total")
assert "error" in tools.price_order("abc", "abc@example.com", "H1", "Gulshan", {"M3": 2}); print("2 bahar ka area")
oid = tools.place_order(order, at)["order_id"]; print("3 order save")
assert book()["table_no"] == 10; print("4 booking")
assert "suggested_times" in book("20:00"); print("5 double booking rad")
assert "error" in book("22:00", 2); print("6 band waqt")
assert "error" in tools.record_complaint("ORD-WRONG", "abc@example.com", "thanda", at); print("7 ghalat Order ID")
assert "error" in tools.record_complaint(oid, "other@example.com", "thanda", at); print("8 doosre ka order")
assert "complaint_id" in tools.record_complaint(oid, "abc@example.com", "thanda", at); print("9 complaint")
class C: deps = Session(turn=1, message="ok", draft=order, draft_turn=1)
assert "error" in confirm_order(C()); print("10 baghair confirmation order rad")
