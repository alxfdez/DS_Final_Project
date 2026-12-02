"""Same-day change request: gift orders.

Covers the four layers the change touched (ordering service, persistence,
storefront checkout, order presentation) and proves the marketplace and
older databases keep placing / showing regular orders.
"""

import sqlite3

import pytest
from sqlalchemy import select

from store import create_app
from store.db import get_session
from store.models import Order, Product
from store.ordering import (
    GIFT_MESSAGE_MAX_LENGTH,
    AlreadyPaid,
    InvalidOrder,
    OrderLine,
    PlaceOrder,
    place_order,
)

CHECKOUT_FORM = {
    "customer_name": "Ada Lovelace",
    "customer_email": "ada@example.com",
    "shipping_address": "123 Analytical Engine Way",
    "payment_token": "tok_success",
    "fulfillment_method": "standard",
}


def _command(**overrides) -> PlaceOrder:
    data = dict(
        customer_name="Ada Lovelace",
        customer_email="ada@example.com",
        shipping_address="123 Analytical Engine Way",
        lines=(OrderLine(sku="TEST-1", quantity=1),),
    )
    data.update(overrides)
    return PlaceOrder(**data)


def _place(app, **overrides) -> Order:
    with app.app_context():
        return place_order(get_session(), _command(**overrides), AlreadyPaid("pay_test")).order


def _checkout(client, product_id, **extra):
    client.post(f"/cart/add/{product_id}")
    return client.post("/checkout", data={**CHECKOUT_FORM, **extra}, follow_redirects=True)


def _only_order(app) -> Order:
    with app.app_context():
        return get_session().scalar(select(Order))


# --------------------------------------------------------------------------- #
# Ordering service: gift rules
# --------------------------------------------------------------------------- #
def test_orders_are_regular_by_default(app):
    order = _place(app)
    assert (order.is_gift, order.gift_message) == (False, None)


def test_gift_order_keeps_trimmed_message(app):
    order = _place(app, is_gift=True, gift_message="  ¡Feliz cumpleaños!  ")
    assert (order.is_gift, order.gift_message) == (True, "¡Feliz cumpleaños!")


@pytest.mark.parametrize("message", [None, "", "   "])
def test_gift_without_message_stores_none(app, message):
    order = _place(app, is_gift=True, gift_message=message)
    assert (order.is_gift, order.gift_message) == (True, None)


def test_message_is_dropped_when_order_is_not_a_gift(app):
    order = _place(app, is_gift=False, gift_message="should not be saved")
    assert (order.is_gift, order.gift_message) == (False, None)


def test_message_at_the_limit_is_accepted(app):
    message = "x" * GIFT_MESSAGE_MAX_LENGTH
    assert _place(app, is_gift=True, gift_message=message).gift_message == message


def test_message_over_the_limit_is_rejected_without_side_effects(app):
    with app.app_context():
        db = get_session()
        with pytest.raises(InvalidOrder):
            place_order(
                db,
                _command(is_gift=True, gift_message="x" * (GIFT_MESSAGE_MAX_LENGTH + 1)),
                AlreadyPaid("pay_test"),
            )
        assert db.scalars(select(Order)).all() == []
        stock = db.scalar(select(Product.stock_quantity).where(Product.sku == "TEST-1"))
        assert stock == 5


# --------------------------------------------------------------------------- #
# Persistence
# --------------------------------------------------------------------------- #
def test_gift_fields_persist_when_read_from_a_new_session(app):
    order_id = _place(app, is_gift=True, gift_message="Con cariño").id

    fresh_session = app.extensions["store_session_factory"]()
    try:
        order = fresh_session.get(Order, order_id)
        assert (order.is_gift, order.gift_message) == (True, "Con cariño")
    finally:
        fresh_session.close()


def test_old_database_gets_gift_columns_and_keeps_orders_regular(tmp_path):
    db_path = tmp_path / "old.db"
    connection = sqlite3.connect(db_path)
    connection.execute(
        "CREATE TABLE orders (id INTEGER NOT NULL PRIMARY KEY, customer_name VARCHAR(120) NOT NULL, "
        "customer_email VARCHAR(160) NOT NULL, shipping_address TEXT NOT NULL, "
        "subtotal_cents INTEGER NOT NULL, shipping_cents INTEGER NOT NULL, "
        "total_cents INTEGER NOT NULL, payment_reference VARCHAR(80) NOT NULL, "
        "status VARCHAR(30) NOT NULL, created_at DATETIME NOT NULL)"
    )
    connection.execute(
        "INSERT INTO orders (customer_name, customer_email, shipping_address, subtotal_cents, "
        "shipping_cents, total_cents, payment_reference, status, created_at) VALUES "
        "('Old Customer', 'old@example.com', 'Calle Vieja 1', 10000, 250000, 260000, "
        "'pay_old', 'confirmed', '2026-01-01 00:00:00.000000')"
    )
    connection.commit()
    connection.close()

    app = create_app({"TESTING": True, "DATABASE": str(db_path)})

    with app.app_context():
        order = get_session().scalar(select(Order))
        assert order.customer_name == "Old Customer"
        assert (order.is_gift, order.gift_message) == (False, None)


# --------------------------------------------------------------------------- #
# Storefront checkout + presentation
# --------------------------------------------------------------------------- #
def test_checkout_form_offers_gift_option(client, first_product_id):
    client.post(f"/cart/add/{first_product_id}")
    html = client.get("/checkout").get_data(as_text=True)
    assert 'name="is_gift"' in html
    assert 'name="gift_message"' in html
    assert f'maxlength="{GIFT_MESSAGE_MAX_LENGTH}"' in html


def test_gift_checkout_is_saved_and_shown_on_confirmation(client, app, first_product_id):
    response = _checkout(client, first_product_id, is_gift="1", gift_message="Feliz aniversario")
    html = response.get_data(as_text=True)

    assert "Regalo" in html
    assert "Mensaje de regalo:" in html
    assert "Feliz aniversario" in html
    order = _only_order(app)
    assert (order.is_gift, order.gift_message) == (True, "Feliz aniversario")


def test_regular_checkout_is_not_marked_as_gift(client, app, first_product_id):
    html = _checkout(client, first_product_id).get_data(as_text=True)

    assert "Regalo" not in html
    assert "Mensaje de regalo:" not in html
    order = _only_order(app)
    assert (order.is_gift, order.gift_message) == (False, None)


def test_checkout_rejects_long_gift_message(client, app, first_product_id):
    response = _checkout(
        client, first_product_id, is_gift="1", gift_message="x" * (GIFT_MESSAGE_MAX_LENGTH + 1)
    )

    assert "no puede exceder" in response.get_data(as_text=True)
    assert _only_order(app) is None


def test_order_history_identifies_gift_orders_and_messages(client, app):
    _place(app, is_gift=True, gift_message="Sorpresa")
    _place(app)
    _place(app, is_gift=True)

    html = client.get("/orders").get_data(as_text=True)

    assert html.count("🎁 Regalo") == 2
    assert html.count("Mensaje de regalo:") == 1
    assert "Sorpresa" in html


def test_gift_message_is_html_escaped(client, app):
    order = _place(app, is_gift=True, gift_message="<script>alert(1)</script>")

    html = client.get(f"/orders/{order.id}").get_data(as_text=True)

    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


# --------------------------------------------------------------------------- #
# Marketplace: unchanged, still places regular orders
# --------------------------------------------------------------------------- #
def test_marketplace_orders_remain_regular(client, app):
    app.config["MARKETPLACE_API_KEY"] = "test-marketplace-key"
    response = client.post(
        "/api/marketplace/orders",
        json={
            "marketplace_order_id": "MKT-GIFT-1",
            "buyer": {"name": "Grace Hopper", "email": "grace@example.com"},
            "shipping": {"method": "standard", "address": "Av. Vallarta 123"},
            "items": [{"sku": "TEST-1", "quantity": 1}],
        },
        headers={"X-Marketplace-Key": "test-marketplace-key"},
    )

    assert response.status_code == 201
    order = _only_order(app)
    assert (order.source, order.is_gift, order.gift_message) == ("marketplace", False, None)
