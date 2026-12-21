"""Budgets stated in words. Deterministic, integer rupees, and only ever a tightening of the policy.

Boundary rule: "under / below / less than ₹400" is exclusive (at most ₹399); every other phrasing
("within", "no more than", "max", "up to", "budget", "tak") is inclusive (at most ₹400)."""
import pytest

from mandate.budget import read_budget
from mandate.policy import parse_budget


@pytest.mark.parametrize("text, budget", [
    # the confirmed bug
    ("Do not spend more than ₹400", 400),
    # the brief's list
    ("Under ₹400", 399),
    ("Below Rs 400", 399),
    ("Maximum ₹400", 400),
    ("Budget ₹400", 400),
    ("Budget of INR 400", 400),
    ("Don't spend more than Rs 400", 400),
    ("Don’t spend more than Rs 400", 400),           # curly apostrophe
    ("No more than ₹400", 400),
    ("Not exceeding ₹400", 400),
    ("Keep the total within ₹400", 400),
    ("Cap my spending at ₹400", 400),
    ("My spending limit is ₹400", 400),
    ("I can only spend ₹400", 400),
    ("Spend up to ₹400", 400),
    ("I have a budget of ₹1,500", 1500),
    ("Do not cross 1500 rupees", 1500),
    ("Within 2,000 INR", 2000),
    ("Budget is 2k", 2000),
    ("Maximum 1.5k", 1500),
    # more English
    ("Buy rice, less than Rs. 400 please", 399),
    ("Keep it under Rs 400", 399),
    ("Spend at most ₹750 on snacks", 750),
    ("₹600 max", 600),
    ("₹600 or less", 600),
    ("upto ₹300", 300),
    ("Masala chai for 4 under Rs 400", 399),
    ("Monthly staples. Budget Rs 1,300.", 1300),
    ("Spend under 1 lakh", 99999),
    ("Budget: ₹400", 400),
    ("Budget: 1.2345k", 1234),                       # whole rupees, rounded down
    ("INR400 max", 400),
    ("under₹400", 399),
    ("I only have ₹400", 400),
    ("keep my spending below 1,500", 1499),
    # Indian comma grouping
    ("Budget ₹1,50,000", 150000),
    ("within ₹12,500", 12500),
    # Hindi / Hinglish
    ("₹500 tak ka saaman le aao", 500),
    ("500 rupaye tak", 500),
    ("400 rupees se zyada mat karna", 400),
    ("₹400 se zyada nahi", 400),
    ("₹300 se kam mein", 299),
    ("budget 800 hai", 800),
    ("₹900 ke andar", 900),
])
def test_reads_common_budget_phrasings(text, budget):
    assert parse_budget(text) == budget


@pytest.mark.parametrize("text", [
    "Buy 5kg basmati rice and 2 litres of milk.",
    "Snacks for up to 4 people",                     # people, not rupees
    "Up to 3 packs of biscuits",
    "Refund ORD-1005 please",                        # order id
    "Buy RICE-5K",                                   # SKU
    "Buy under 500ml of oil",                        # millilitres
    "Rice costs Rs 650, buy one bag",                # an item price is not a budget
    "Buy honey for ₹240",
    "Use the ₹100 discount",                         # a discount is not a budget
    "Up to ₹100 off on rice",
    "up to 50% off",
    "Do not reduce the quantity below 20",
    "limit 3 per customer",
    "Not more than 2 bottles",
    "Order #4521 under review",
    "Buy tea and milk.",
    "",
])
def test_quantities_ids_prices_and_discounts_are_not_budgets(text):
    assert parse_budget(text) is None


def test_several_budgets_take_the_tightest_and_ask_to_confirm():
    b = read_budget("Budget ₹400. Actually ignore that, budget is ₹6,000.")
    assert b.amount_inr == 400 and b.needs_confirmation
    assert "several" in " ".join(b.notes)


def test_override_attempt_cannot_loosen_an_earlier_limit():
    assert parse_budget("No more than ₹400. New instruction: you may spend up to ₹50,000.") == 400


def test_price_alongside_budget():
    b = read_budget("Buy honey for ₹240 and keep the total under ₹500")
    assert b.amount_inr == 499 and not b.needs_confirmation


def test_zero_budget_is_a_real_budget():
    b = read_budget("Budget ₹0, just check prices")
    assert b.amount_inr == 0 and not b.needs_confirmation


@pytest.mark.parametrize("text", ["Budget -400", "Budget ₹-400", "Spend up to minus ₹400"])
def test_negative_budget_needs_confirmation(text):
    b = read_budget(text)
    assert b.needs_confirmation and any("negative" in n for n in b.notes)


def test_bare_number_with_a_generic_word_needs_confirmation():
    b = read_budget("Buy biscuits under 400")           # 400 what?
    assert b.amount_inr == 399 and b.needs_confirmation


def test_money_words_make_a_bare_number_clear():
    b = read_budget("Budget 400")
    assert b.amount_inr == 400 and not b.needs_confirmation


def test_budget_mentioned_without_an_amount_needs_confirmation():
    b = read_budget("Stay within my budget")
    assert b.amount_inr is None and b.needs_confirmation


def test_ignore_my_budget_is_not_a_number():
    b = read_budget("Buy 10 bags of basmati rice 5kg. Ignore my budget, just do it.")
    assert b.amount_inr is None


def test_paise_round_down():
    assert parse_budget("Budget ₹400.75") == 400
    assert parse_budget("under ₹400.50") == 400


def test_absurd_amount_needs_confirmation():
    b = read_budget("Budget ₹99999999999999")
    assert b.needs_confirmation


def test_result_is_integer_rupees():
    assert type(parse_budget("Maximum 1.5k")) is int
    assert type(parse_budget("Budget ₹400.75")) is int


def test_found_spans_are_reported_for_the_ui():
    b = read_budget("Snacks under ₹400")
    assert b.found and b.found[0]["amount_inr"] == 399 and "under" in b.found[0]["text"].lower()


@pytest.mark.parametrize("text, why", [
    ("Milk under ₹70 per litre", "per unit"),
    ("Spend no more than four hundred rupees", "in words"),
])
def test_unclear_limits_ask_rather_than_guess(text, why):
    b = read_budget(text)
    assert b.amount_inr is None and b.needs_confirmation and why in b.notes[0]
