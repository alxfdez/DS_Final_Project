# Same-Day Change Request — Gift Orders

> **Change the system safely by understanding it first.**

## 1. Team & Repository

- **Team members:**
  - Andres Juarez
  - Alejandro Fernández Arias
  - Allison Briseyda Ávila Moctezuma
  - Isaac Alejandro García Ruiz
  - Alejandro Amarillas Coronado
  - Ever Zaragoza Cerpas
- **Store:** Semiusados.com, an online marketplace for inspected used cars.
- **Repository:** https://github.com/alxfdez/DS_Final_Project
- **Pull requests:**
  - [#15 — feat: gift-orders (same-day change request)](https://github.com/alxfdez/DS_Final_Project/pull/15) — code and tests
  - [#16 — docs: same-day change request document and evidence](https://github.com/alxfdez/DS_Final_Project/pull/16) — this document

## 2. Change Request Summary

The business wants customers to buy products as gifts.

| # | Requirement | Where it is satisfied |
|---|---|---|
| R1 | Mark an order as a gift during checkout | Gift checkbox in `checkout.html`, read in `routes/checkout.py` |
| R2 | Optional gift message, max. 200 characters | `maxlength=200` in the form **and** `_gift_message()` rule in `ordering.py` |
| R3 | Persist the gift flag and message with the order | `Order.is_gift`, `Order.gift_message` + column upgrade in `db.py` |
| R4 | Confirmation and history identify gift orders and show the message | `order_confirmation.html`, `orders.html` |
| R5 | Existing orders stay regular; purchasing, payment, inventory, fulfillment and marketplace keep working | Defaults on the model and on `PlaceOrder`; untouched components (§4) |

## 3. Implemented Behaviour

- Checkout shows an **“Es un regalo”** option. When checked, an optional message field appears with a live `0/200` counter.
- The ordering service:
  - trims the message and stores `None` when it is blank;
  - drops the message when the order is not a gift;
  - rejects messages longer than 200 characters **before payment**, so no order is created and no stock is decremented.
- `is_gift` and `gift_message` are stored on the `orders` row. Databases created by older versions get both columns on startup, and their orders read as regular orders.
- The confirmation and the order history show a **“🎁 Regalo”** badge and **“Mensaje de regalo:”** when a message was given. The message is HTML-escaped.
- Marketplace orders are unchanged and are stored as regular orders.

## 4. Design Change

A gift is **data on the order**, not different behaviour: it changes neither price, payment, inventory nor fulfillment. So the smallest appropriate change is two new fields that travel through the **existing shared ordering service** (`store.ordering.place_order`, introduced in Milestone 3 — see [ADR 0001](adr/0001-shared-ordering-service.md)).

No design pattern was introduced and the ordering workflow was not duplicated. A `GiftOrder` subclass, a Decorator or a new Strategy would all add structure without any behaviour to vary.

```text
checkout form ──► routes/checkout.py ──► PlaceOrder(is_gift, gift_message) ──► ordering.place_order ──► Order row
marketplace JSON ─► routes/marketplace.py ─► PlaceOrder(defaults: False / None) ─┘   (unchanged)
```

### Components that changed

| Layer | File | Change |
|---|---|---|
| Model | `src/store/models.py` | `Order.is_gift` (default `False`), `Order.gift_message` (nullable, 200) |
| Persistence | `src/store/db.py` | 2 entries in `_ORDERS_ADDED_COLUMNS` (same upgrade mechanism as M2/M3) |
| Service | `src/store/ordering.py` | `PlaceOrder.is_gift=False`, `gift_message=None`; `GIFT_MESSAGE_MAX_LENGTH`; `_gift_message()` rule |
| Storefront adapter | `src/store/routes/checkout.py`, `templates/checkout.html` | Read checkbox + message; form UI |
| Presentation | `templates/order_confirmation.html`, `templates/orders.html`, `static/css/store.css` | Gift badge and message |

### Components that stayed unchanged — and why

| Component | Why it did not need to change |
|---|---|
| `fulfillment.py` (Strategy) | A gift does not change how a car is delivered or what delivery costs |
| `payments.py` | A gift does not change the amount or how it is charged |
| `routes/marketplace.py` | `PlaceOrder` defaults keep marketplace orders regular with no edits |
| `cart.py`, `catalog.py` | Gift is chosen at checkout, not per product or per cart line |

The 200-character rule lives in the **service**, not only in HTML, so it holds for any client that bypasses the form.

## 5. Execution Evidence

The app was started with `flask --app store run` on a freshly seeded database. A gift order (#1) and a regular order (#2) were placed through the real storefront checkout over HTTP, plus a marketplace order (#3) through `POST /api/marketplace/orders`.

**Gift order — confirmation shows the badge and the message**

![Gift order confirmation](sdc-gift-confirmation.png)

**Regular order — no badge, no message (unchanged behaviour)**

![Regular order confirmation](sdc-regular-confirmation.png)

**Order history — gift order identified; regular and marketplace orders unchanged**

![Order history](sdc-order-history.png)

### Persistence

Rows read directly from the SQLite file by a separate process (not from the app's session):

```text
sqlite> SELECT id, source, is_gift, gift_message FROM orders;
(1, 'storefront', 1, '¡Feliz graduación, Sofía! Que este auto te lleve a donde sueñes. Con cariño, mamá y papá.')
(2, 'storefront', 0, None)
(3, 'marketplace', 0, None)
```

## 6. Tests Added

New file [`tests/test_gift_orders.py`](../tests/test_gift_orders.py) — **17 focused tests**. No existing test was modified.

| Area | Tests |
|---|---|
| Service rules | regular by default · message trimmed · blank/`None` message → `None` · message dropped when not a gift · 200 chars accepted · 201 chars rejected with no order and no stock change |
| Persistence | gift fields read back from a fresh session · old database gets the columns and keeps orders regular |
| Storefront | form offers the gift option · gift checkout saved and shown · regular checkout not marked · long message shows an error |
| Presentation | history shows badges and messages · message is HTML-escaped |
| Marketplace | marketplace orders remain regular (201) |

**Full suite:** 146 passed (129 existing + 17 new). `ordering.py` coverage: 100%.

## 7. GitHub Actions

The `tests` workflow runs pytest with coverage on Python 3.11, 3.12 and 3.13. It passed on every push to `feat/gift-orders` and on `main` after merging PR #15 ([run 46787090209](https://github.com/alxfdez/DS_Final_Project/actions/runs/46787090209)).

![GitHub Actions on main](sdc-actions-main.png)

## 8. Commits & Pull Request

| Commit | Author | Message |
|---|---|---|
| [`b3a92f3`](https://github.com/alxfdez/DS_Final_Project/commit/b3a92f3) | Andres Juarez | feat: add gift flag and message to orders in the shared ordering service |
| [`9568499`](https://github.com/alxfdez/DS_Final_Project/commit/9568499) | Alejandro Fernández Arias | feat: let customers mark checkout orders as gifts with an optional message |
| [`bf05696`](https://github.com/alxfdez/DS_Final_Project/commit/bf05696) | Allison Briseyda Ávila Moctezuma | feat: show gift badge and gift message on order confirmation and history |
| [`fa11875`](https://github.com/alxfdez/DS_Final_Project/commit/fa11875) | Isaac Alejandro García Ruiz | test: gift orders across ordering, persistence, UI and marketplace |
| [`103ca85`](https://github.com/alxfdez/DS_Final_Project/commit/103ca85) | Alejandro Amarillas Coronado | Merge pull request #15 from alxfdez/feat/gift-orders |
| [`6f03223`](https://github.com/alxfdez/DS_Final_Project/commit/6f03223) | Ever Zaragoza Cerpas | docs: add same-day change request (gift orders) document and evidence |

### Participation by pull request

| Pull request | Contributed commits | Opened by | Approved by | Merged by |
|---|---|---|---|---|
| [#15](https://github.com/alxfdez/DS_Final_Project/pull/15) — code and tests (`feat/gift-orders` → `main`) | Andres Juarez (model, persistence, ordering service) · Alejandro Fernández Arias (checkout) · Allison Briseyda Ávila Moctezuma (confirmation and history) · Isaac Alejandro García Ruiz (tests) | Alejandro Amarillas Coronado | Ever Zaragoza Cerpas | Alejandro Amarillas Coronado |
| [#16](https://github.com/alxfdez/DS_Final_Project/pull/16) — docs only (`docs/same-day-change` → `main`) | Ever Zaragoza Cerpas (document and evidence) · Andres Juarez (trade-off and PR details) | Ever Zaragoza Cerpas | Alejandro Fernández Arias | Alejandro Fernández Arias |

CI was green on every push of both branches and on `main` after merging #15.

## 9. Trade-off / Limitation

**We stored the gift data as two columns on `orders` (`is_gift`, `gift_message`) instead of a separate gift table.**

- **What we gained:** the smallest change that fits the existing design. There are no joins, no new queries and no change to how an order is created. The column upgrade mechanism from M2/M3 is reused, and old orders read as regular orders through the column defaults.
- **What we accepted:** the `orders` table now carries two fields that are empty for most orders, and the gift concept is spread across one flag and one text column. If gift features grow (gift wrapping, a different recipient and address, a delivery date, hiding prices on the receipt), this would no longer fit in two columns. We would then extract a dedicated gift record and migrate the existing rows.
- **Why it is the right call now:** the requirement is exactly one flag and one optional message. A separate table would add structure the requirement does not justify, which goes against "keep the solution proportional to the change".
