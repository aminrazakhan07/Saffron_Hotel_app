import streamlit as st
import tools

st.title("Order karein")
st.caption("1. Items chunein  2. Apni tafseel likhein  3. Total dekh kar confirm karein")

codes = st.multiselect("Items", list(tools.MENU), placeholder="Menu se chunein",
                       format_func=lambda c: f"{tools.MENU[c][0]} - Rs {tools.MENU[c][1]:,}")
items = {c: st.number_input(f"Tadaad: {tools.MENU[c][0]}", 1, 20, 1, key=f"qty_{c}") for c in codes}
name = st.text_input("Naam")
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
        st.subheader("Order ka khulasa")
        st.write(draft["items"])
        st.write(f"Address: {draft['address']}")
        st.write(f"Items Rs {draft['subtotal']:,} + delivery Rs {draft['delivery_fee']} = **Total Rs {draft['total']:,}**")
        st.button("Order confirm karein", type="primary", on_click=confirm, args=(draft,),
                  disabled=st.session_state.get("last_order") == draft)
else:
    st.info("Items, naam, email aur address poora karein.")

result = st.session_state.pop("order_result", None)
if result:
    if "error" in result:
        st.error(result["error"])
    else:
        st.success(f"Order ho gaya. Order ID: {result['order_id']} (Total Rs {result['total']:,})")