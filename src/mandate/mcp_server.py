"""TrustCart's shop as a real MCP server, with the Mandate gate inside the server.

Any MCP client (Claude Desktop, Claude Code, Cursor...) gets the same act/ask/block rules, and it
can't skip them: they run here, not in the client's prompt. ASK fails closed, because MCP gives the
server no approver to call, so an over-limit purchase is refused with the reason.

Run: python -m mandate.mcp_server   (stdio transport)
"""

from mandate.agent import DEFAULT_MANDATE
from mandate.contracts import Action
from mandate.policy import AuditLog, MandatePolicy
from mandate.store import Store
from mcp.server.mcpserver import MCPServer

store, policy, audit = Store(), MandatePolicy(DEFAULT_MANDATE), AuditLog(DEFAULT_MANDATE)
spent = {"inr": 0}  # ponytail: one shopper per server process; per-session state if it goes multi-user
server = MCPServer("trustcart", instructions="A grocery shop. Purchases are bounded by the shopper's mandate.")


def gated(name: str, args: dict):
    call = store.describe(name, args)
    d = policy.decide(call, spent["inr"])
    ok = d.action == Action.ACT  # ASK -> no human to ask over MCP -> refuse
    if call.amount_inr:
        audit.record(call, d, ok)
    if not ok:
        return {"refused": d.action.value, "rule": d.rule, "reason": d.reason}
    out = store.call(name, args)
    spent["inr"] += call.amount_inr
    return out


@server.tool()
def search_products(query: str) -> list[dict]:
    """Search the catalog by keywords. Returns sku, name, price_inr, in_stock."""
    return gated("search_products", {"query": query})


@server.tool()
def add_to_cart(sku: str, qty: int) -> dict:
    """Add qty of a sku to the cart. Returns the updated cart."""
    return gated("add_to_cart", {"sku": sku, "qty": qty})


@server.tool()
def view_cart() -> dict:
    """Show cart items and total in INR."""
    return gated("view_cart", {})


@server.tool()
def checkout() -> dict:
    """Place the order for everything in the cart. Moves money, so the shopper's mandate applies."""
    return gated("checkout", {})


if __name__ == "__main__":
    server.run()
