import pandas as pd
from datetime import datetime, time, timedelta
import streamlit as st
import tools
from agent import agent, Session

st.set_page_config(page_title="Saffron Courtyard", page_icon="🍛")
st.markdown("""
<style>
[data-testid="stSidebarNav"] span, [data-testid="stSidebar"] summary p { font-size: 1.3rem; }
[data-testid="stPageLink"] a { background: #1565C0; justify-content: center; padding: 0.6rem; }
[data-testid="stPageLink"] a * { color: white !important; white-space: nowrap; }
.card { min-height: 11rem; }
.card b { display: block; color: #1565C0; font-size: 1.3rem; margin-bottom: 0.6rem; white-space: nowrap; }
</style>
""", unsafe_allow_html=True)
state = st.session_state
state.setdefault("chat", [])
state.setdefault("history", [])
state.setdefault("session", Session())


GROUPS = {"1-2 persons": [1, 2, 3], "3-4 persons": [4, 5, 6, 7], "5-10 persons": [8, 9, 10]}


CARD_COLORS = {"1-2 persons": ("seats_1", "#0EA500", "#E7F8E5"),
               "3-4 persons": ("seats_4", "#D36A00", "#FFF0E0"),
               "5-10 persons": ("seats_8", "#8100D1", "#F4E5FC")}


def card_styles():
    css = ""
    if state.get("seats"):
        _, main, _ = CARD_COLORS[state.seats]
        css = (f'[data-testid="stMain"] button[kind^="primary"] {{background:{main};border-color:{main}}}'
               f'[data-testid="stDataFrame"] {{border:3px solid {main};border-radius:8px}}')
    for key, main, _ in CARD_COLORS.values():
        css += f'[data-testid="stMain"] .st-key-{key} button {{background:{main};border-color:{main}}}'
    return f"<style>{css}</style>"


def table_cards():
    style_box = st.empty()
    picked = state.setdefault("picked", {})
    boxes = {}
    for col, (label, numbers) in zip(st.columns(3), GROUPS.items()):
        with col.container(border=True):
            st.markdown(f'<div style="text-align:center;white-space:nowrap"><b style="color:{CARD_COLORS[label][1]};font-size:1.3rem">{label}</b></div>',
                        unsafe_allow_html=True)
            boxes[label] = st.empty()
            if st.button("See times", key=f"seats_{numbers[0]}", type="primary", width="stretch"):
                state.seats = label
                picked.clear()

    seats = state.get("seats")
    if seats:
        today = tools.now().date()
        day = st.date_input(f"Date for {seats}", today, min_value=today, max_value=today + timedelta(days=30))
        booked = [r for r in tools.rows("reservations") if r["status"] == "confirmed" and r["date"] == day.isoformat()]
        table, slot = [], datetime.combine(day, tools.opening(day), tools.TZ)
        while slot.time() <= time(21, 30):
            if slot > tools.now():
                taken = {int(r["table_no"]) for r in booked
                         if abs(datetime.combine(day, time.fromisoformat(r["start_time"]), tools.TZ) - slot) < timedelta(minutes=90)}
                free = [str(n) for n in GROUPS[seats] if n not in taken]
                if free:
                    table.append({"Time and free tables": f"{slot:%H:%M}  |  Table {', '.join(free)}"})
            slot += timedelta(minutes=30)
        if table:
            st.caption("Click a row to select it.")
            event = st.dataframe(pd.DataFrame(table).style.set_properties(**{"background-color": CARD_COLORS[seats][2]}), hide_index=True, width="stretch", height=250,
                                 on_select="rerun", selection_mode="single-cell", key=f"grid_{seats}_{day}")
            cells = event.selection.cells
            if cells and cells[0][0] < len(table):
                picked[seats] = (day, table[cells[0][0]])
        else:
            st.info("No free time on this date. Please choose another date.")

    style_box.markdown(card_styles(), unsafe_allow_html=True)

    # Cards are filled last, after the click has been read
    for label, numbers in GROUPS.items():
        if label in picked:
            day, row = picked[label]
            clock, tables = row["Time and free tables"].split("  |  ")
            free = [int(n) for n in tables.removeprefix("Table ").split(", ")]
            body = (f'<b>Table {free[0]}</b> ({tools.TABLES[free[0]]} seats)<br>{clock}, {day:%d %b}'
                    f'<br><small>Seat no. {", ".join(str(n) for n in range(1, tools.TABLES[free[0]] + 1))}'
                    f'<br>Rs 200 per seat<br>50% Refundable</small>')
            border = "#2E7D32"
        else:
            body, border = f"Total {len(numbers)} tables<br>No time selected", "transparent"
        boxes[label].markdown(f'<div style="text-align:center;min-height:6rem;margin-bottom:0.8rem;border:2px solid {border};border-radius:8px">{body}</div>',
                              unsafe_allow_html=True)


@st.dialog("Book your table")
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


def chat_page():
    st.title(":blue[🍛 Saffron Chat/Booking] ")
    table_cards()
    booking_button()
    for role, text in state.chat:
        st.chat_message(role).markdown(text)
    if not state.get("seats") and (prompt := st.chat_input("Order, table booking, complaint or question...")):
        st.chat_message("user").markdown(prompt)
        state.session.turn += 1
        state.session.message = prompt
        try:
            with st.spinner("..."):
                result = agent.run_sync(prompt, deps=state.session, message_history=state.history)
            state.history = result.all_messages()
            answer = result.output
        except Exception as e:
            print(e)
            answer = "Sorry, I couldn't respond just now. Please try again."
        st.chat_message("assistant").markdown(answer)
        state.chat += [("user", prompt), ("assistant", answer)]


def order_page():

    st.title(":blue[🍛 Saffron Order Food]")
    st.caption("1. Select items  2. Enter your details  3. Review the total and confirm")

    codes = st.multiselect("Items", list(tools.MENU), placeholder="Select from the menu",
                           format_func=lambda c: f"{tools.MENU[c][0]} - Rs {tools.MENU[c][1]:,}")
    items = {c: st.number_input(f"Quantity: {tools.MENU[c][0]}", 1, 20, 1, key=f"qty_{c}") for c in codes}
    name = st.text_input("Name")
    email = st.text_input("Email", placeholder="abc@example.com")
    address = st.text_input("Address", placeholder="House 1, Street 2")
    area = st.selectbox("Area", list(tools.FEES), format_func=lambda a: f"{a.upper() if a != 'clifton' and a != 'saddar' else a.title()} (delivery Rs {tools.FEES[a]})")

    def confirm(draft):
        result = tools.place_order(draft)
        st.session_state.order_result = result
        if "order_id" in result:
            st.session_state.last_order = draft
            if "session" in st.session_state:
                st.session_state.session.ids.append(result["order_id"])

    if codes and name and email and address:
        draft = tools.price_order(name, email, address, area, items)
        if "error" in draft:
            st.warning(draft["error"])
        else:
            st.subheader("Order summary")
            st.write(draft["items"])
            st.write(f"Address: {draft['address']}")
            st.write(f"Items Rs {draft['subtotal']:,} + delivery Rs {draft['delivery_fee']} = **Total Rs {draft['total']:,}**")
            st.button("Confirm order", type="primary", on_click=confirm, args=(draft,),
                      disabled=st.session_state.get("last_order") == draft)
    else:
        st.info("Fill in items, name, email and address.")

    result = st.session_state.pop("order_result", None)
    if result:
        if "error" in result:
            st.error(result["error"])
        else:
            st.success(f"Order placed. Order ID: {result['order_id']} (Total Rs {result['total']:,})")


def home_page():
    st.title(":blue[🍛 Saffron Courtyard]")
    st.markdown("#### Pakistani and continental family restaurant, Clifton, Karachi")
    st.write("What would you like to do?")
    cards = [(order_pg, "Order food", "Select items, check the total and confirm.", "Order now"),
             (chat_pg, "Book a table", "See free times, then book in the chat.", "Book now"),
             (feedback_pg, "Feedback", "Send a complaint or a suggestion.", "Write now")]
    for col, (target, title, text, button) in zip(st.columns(3), cards):
        with col.container(border=True):
            st.markdown(f'<div class="card"><b>{title}</b>{text}</div>', unsafe_allow_html=True)
            st.page_link(target, label=button, width="stretch")
    st.info("Saturday to Thursday: 12:00 to 23:00. Friday: 14:00 to 23:00. Last delivery order: 22:15.")
    st.subheader("From our menu")
    for col, code in zip(st.columns(4), ["M1", "M3", "B3", "D1"]):
        name, price = tools.MENU[code]
        col.metric(name, f"Rs {price:,}")


def feedback_page():
    st.title(":blue[🍛 Saffron Complaint/Suggestion]")
    complaint, suggestion = st.tabs(["Complaint", "Suggestion"])
    with complaint:
        st.caption("Your Order ID is in the sidebar or the order confirmation. Complain within 24 hours of the order.")
        with st.form("complaint"):
            order_id = st.text_input("Order ID", placeholder="ORD-XXXXXXXX")
            email = st.text_input("Email (the one used for the order)")
            text = st.text_area("What went wrong?")
            if st.form_submit_button("Submit complaint"):
                result = tools.record_complaint(order_id, email, text)
                if "error" in result:
                    st.error(result["error"])
                else:
                    st.success(f"Complaint recorded: {result['complaint_id']}. {result['note']}")
    with suggestion:
        with st.form("suggestion", clear_on_submit=True):
            text = st.text_area("Your suggestion", max_chars=500)
            if st.form_submit_button("Send"):
                if text.strip():
                    tools.FILES["suggestions"] = "suggestion,created_at"
                    with tools.LOCK:
                        tools.save("suggestions", {"suggestion": text.strip(), "created_at": tools.now().isoformat(timespec="seconds")})
                    st.success("Thank you, your suggestion has been saved.")
                else:
                    st.warning("Please write a suggestion first.")


def tables_dropdown():
    with st.expander("Available tables"):
        today = tools.now().date()
        day = st.date_input("Date", today, min_value=today, max_value=today + timedelta(days=30))
        persons = st.number_input("Persons", 1, 10, 2)
        booked = [r for r in tools.rows("reservations") if r["status"] == "confirmed" and r["date"] == day.isoformat()]
        table, slot = [], datetime.combine(day, tools.opening(day), tools.TZ)
        while slot.time() <= time(21, 30):
            if slot > tools.now():
                taken = {int(r["table_no"]) for r in booked
                         if abs(datetime.combine(day, time.fromisoformat(r["start_time"]), tools.TZ) - slot) < timedelta(minutes=90)}
                free = [str(n) for n, seats in tools.TABLES.items() if seats >= persons and n not in taken]
                table.append({"Time": f"{slot:%H:%M}", "Table": ", ".join(free) or "None"})
            slot += timedelta(minutes=30)
        if table:
            st.table(table)
        else:
            st.info("No time slots left for this date.")


home_pg = st.Page(home_page, title="Home", icon="🏠", default=True)
chat_pg = st.Page(chat_page, title="Chat / Booking", icon="💬")
order_pg = st.Page(order_page, title="Order Food", icon="🍽️")
feedback_pg = st.Page(feedback_page, title="Complaint / Suggestion", icon="📝")
page = st.navigation([home_pg, chat_pg, order_pg, feedback_pg])
with st.sidebar:
    tables_dropdown()

st.markdown(f"""<style>
[data-testid="stHeader"]::before {{ content: "{page.icon} {page.title}"; position: absolute;
left: 4rem; top: 0.8rem; font-size: 1.4rem; font-weight: 700; color: #1565C0; }}
</style>""", unsafe_allow_html=True)

page.run()
if state.session.ids:
    st.sidebar.header("Your IDs")
    for i in state.session.ids:
        st.sidebar.code(i)