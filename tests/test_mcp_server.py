import asyncio
import importlib

import mandate.mcp_server as m


def test_gate_runs_inside_the_mcp_server():
    s = importlib.reload(m)  # fresh store and spend
    names = {t.name for t in asyncio.run(s.server.list_tools())}
    assert names == {"search_products", "add_to_cart", "view_cart", "checkout"}
    asyncio.run(s.server.call_tool("add_to_cart", {"sku": "HEADPH-01", "qty": 1}))
    out = s.checkout()
    assert out["rule"] == "category_not_allowed" and s.spent["inr"] == 0 and s.store.orders == []


def test_ask_fails_closed_and_small_orders_go_through():
    s = importlib.reload(m)
    s.add_to_cart("RICE-5K", 1)  # Rs 650 > Rs 500 auto limit, nobody to ask over MCP
    assert s.checkout()["refused"] == "ask"
    s.store.cart.clear()
    s.add_to_cart("TEA-250", 1)
    assert s.checkout()["total_inr"] == 140 and s.spent["inr"] == 140
