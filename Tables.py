from datetime import datetime, time, timedelta
import streamlit as st
import tools

st.title("Khali Tables")
today = tools.now().date()
day = st.date_input("Tareekh", today, min_value=today, max_value=today + timedelta(days=30))

slots, slot = [], datetime.combine(day, tools.opening(day), tools.TZ)
while slot.time() <= time(21, 30):
    if slot > tools.now():
        slots.append(slot)
    slot += timedelta(minutes=30)

if not slots:
    st.info("Is din ke liye ab koi booking waqt baqi nahi. Doosri tareekh chunein.")
    st.stop()

chosen = st.selectbox("Shuru hone ka waqt (booking 90 minute ki)", slots, format_func=lambda s: f"{s:%I:%M %p}")
booked = {int(r["table_no"]) for r in tools.rows("reservations")
          if r["status"] == "confirmed" and r["date"] == day.isoformat()
          and abs(datetime.combine(day, time.fromisoformat(r["start_time"]), tools.TZ) - chosen) < timedelta(minutes=90)}

grid = {}
for seats in sorted(set(tools.TABLES.values())):
    free = [str(no) for no, n in tools.TABLES.items() if n == seats and no not in booked]
    grid[seats] = ", ".join(free) or "Koi nahi"

st.subheader("Khali table number")
for col, (seats, numbers) in zip(st.columns(len(grid)), grid.items()):
    col.markdown(f"**{seats} seats**")
    col.write(numbers)
st.button("Refresh")