"""app.py mein Book button aur booking form lagata hai. Aik dafa chalayein."""
import re, shutil

s = open("app.py", encoding="utf-8").read()
if "def booking_form" in s:
    raise SystemExit("Book button pehle se laga hua hai.")

code = '''@st.dialog("Book your table")
def booking_form(label, day, clock):
    low, high = [int(n) for n in label.split()[0].split("-")]
    st.write(f"**{day:%d %b %Y}** at **{clock}**")
    with st.form("booking"):
        name = st.text_input("Name")
        email = st.text_input("Email", placeholder="abc@example.com")
        party = st.number_input("Persons", low, high, low)
        if st.form_submit_button("Confirm booking", type="primary"):
            result = tools.book_table(name, email, day.isoformat(), clock, party)
            if "error" in result:
                st.error(result["error"] + " " + ", ".join(result.get("suggested_times", [])))
            else:
                state.session.ids.append(result["reservation_id"])
                state.booked = f"Table {result['table_no']} booked. Reservation ID: {result['reservation_id']}"
                state.picked.pop(label, None)
                del state.seats
                st.rerun()


def booking_button():
    if "booked" in state:
        st.success(state.pop("booked"))
    label = state.get("seats")
    if not label:
        return
    if label in state.picked:
        day, row = state.picked[label]
        clock = row["Time and free tables"].split()[0]
        if st.button(f"Book {clock}, {day:%d %b}", type="primary", width="stretch"):
            booking_form(label, day, clock)
    else:
        st.info("Select a time above to book.")
    if st.button("Back to chat", width="stretch"):
        del state.seats
        st.rerun()


def chat_page():'''

assert "def chat_page():" in s and "    table_cards()\n" in s, "app.py mukhtalif hai"
s = s.replace("def chat_page():", code, 1)
s = s.replace("    table_cards()\n    for role", "    table_cards()\n    booking_button()\n    for role", 1)
s, n = re.subn(r"if prompt := (st\.chat_input\(.*\)):", r'if not state.get("seats") and (prompt := \1):', s)
assert n == 1 and "    booking_button()\n" in s, "app.py mukhtalif hai"
shutil.copy("app.py", "app_backup.py")
open("app.py", "w", encoding="utf-8").write(s)
print("Ho gaya. Purani file app_backup.py hai.")