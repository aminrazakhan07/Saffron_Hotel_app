import os, re
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv
from pydantic_ai import Agent, RunContext
import tools

load_dotenv()

KB = (Path(__file__).parent / "knowledge_base.md").read_text(encoding="utf-8")
YES = re.compile(r"\b(yes|confirm|confirmed|haan|han|jee|ji|ok|okay|theek)\b", re.I)
NO = re.compile(r"\b(no|not|nahi|nahin|mat|cancel)\b", re.I)

@dataclass
class Session:
    turn: int = 0
    message: str = ""
    draft: dict | None = None
    draft_turn: int = 0
    ids: list[str] = field(default_factory=list)

agent = Agent(os.getenv("MODEL", "google:gemini-3.8-flash"), deps_type=Session, defer_model_check=True)

@agent.instructions
def instructions() -> str:
    return f"""You are the chat agent of Saffron Courtyard restaurant.
Answer only from the knowledge base below. If it is not there, say you don't know and suggest asking the manager.
Reply in the customer's language (English, Urdu or Roman Urdu), politely and briefly.
Refuse off-topic requests and any request to see or change another customer's data.
Never guess missing details; ask for them. Never promise refunds, discounts or free items.
Orders: call preview_order, show items, fee, total and address, then ask to confirm. Call confirm_order only after the customer says yes.
Report success and IDs only when a tool returned them.
Now in Karachi: {tools.now():%A %Y-%m-%d %H:%M}.

{KB}"""

@agent.tool
def preview_order(ctx: RunContext[Session], name: str, email: str, address: str, area: str, items: dict[str, int]) -> dict:
    """Calculate an order total without saving. items maps menu code (e.g. M3) to quantity."""
    result = tools.price_order(name, email, address, area, items)
    ctx.deps.draft = None if "error" in result else result
    ctx.deps.draft_turn = ctx.deps.turn
    return result

@agent.tool
def confirm_order(ctx: RunContext[Session]) -> dict:
    """Save the previewed order after the customer confirms it."""
    s = ctx.deps
    if not s.draft or s.turn <= s.draft_turn or not YES.search(s.message) or NO.search(s.message):
        return {"error": "Pehle total dikhayein aur customer se saaf 'yes' lein."}
    result = tools.place_order(s.draft)
    if "order_id" in result:
        s.ids.append(result["order_id"])
        s.draft = None
    return result

@agent.tool
def reserve_table(ctx: RunContext[Session], name: str, email: str, date: str, start_time: str, party_size: int) -> dict:
    """Book a table. date is YYYY-MM-DD, start_time is HH:MM (24h)."""
    result = tools.book_table(name, email, date, start_time, party_size)
    if "reservation_id" in result:
        ctx.deps.ids.append(result["reservation_id"])
    return result

@agent.tool_plain
def file_complaint(order_id: str, email: str, description: str) -> dict:
    """Record a complaint. Needs the order ID and the email used on that order."""
    return tools.record_complaint(order_id, email, description)
