# AlienX Orders for Home Assistant

A Home Assistant integration for AlienX Orders, the ordering system that runs
AlienX Breakfast Burritos. It shows:

- the next sale day's kitchen totals and prep list
- the orders, with each customer's display name
- alerts when an order is placed, changed or cancelled

It also has **Mark made** and **Mark delivered** buttons.

## Install

### HACS (recommended)

1. In Home Assistant open **HACS → ⋮ → Custom repositories**.
2. Add `https://github.com/AlienX420710/alienx-burritos-ha` with the type
   **Integration**.
3. Search for **AlienX Orders**, download it, then restart Home
   Assistant.

### Manual

Copy `custom_components/alienx_burritos` into your Home Assistant
`config/custom_components/` folder, then restart Home Assistant.

The integration shows its burrito icon in **Settings → Devices & services**
on Home Assistant 2026.3 or newer, which reads it from the integration's own
`brand/` folder. Older versions show a placeholder icon; everything else
works the same. After updating, refresh the browser (or clear the app's cache)
if the old placeholder still shows.

## Set up

1. On the ordering site, open **Admin → Home Assistant**.
2. Make a key. Leave **Can mark orders made and delivered** ticked if you want
   the buttons. The key is shown once.
3. In Home Assistant open **Settings → Devices & services → Add integration →
   AlienX Orders**.
4. Keep the site address (`https://orders.alienxsmarthome.com`) and paste the
   key.

If the key is revoked, **Settings → Devices & services** shows the integration
needs attention; tap **Reconfigure** and paste a new key.

The integration is called **AlienX Orders**. The service and device it adds are
named after the ordering site, such as **AlienX Breakfast Burritos**. Up to
1.2.0 the integration used the site's name too. Its internal ID is still
`alienx_burritos`, so existing entities, actions and automations keep working.

## What you get

Everything describes the **next sale day** (today, if today is a sale day). It
refreshes every minute.

| Entity                | What it shows                                                      |
| --------------------- | ------------------------------------------------------------------ |
| Next sale day         | Date; attributes `title`, `discount_percent`                       |
| Order cutoff          | When ordering closes                                               |
| Ordering open         | On until the cutoff                                                |
| Orders                | Live orders; attribute `orders` lists each one                     |
| Items ordered         | Burritos and drinks in total                                       |
| Still to make         | Items not made yet; attributes `prep` and `ingredients`            |
| Waiting to be made    | Orders still new                                                   |
| Made, not delivered   | Orders made but not yet delivered                                  |
| Order total           | Dollars, after any discount                                        |
| Order (select)        | Pick one of the day's open orders                                  |
| Mark made / delivered | Buttons that act on the order picked in **Order**                  |

The `orders` attribute lists each order with its `id`, `customer`,
`drop_off`, `status`, `items`, `total`, `note` and `reward` (such as "Free
burrito (punch card)" or "Free birthday burrito", or `null`). The `prep` attribute has
one `{item, total, left}` entry per build.

The **Order** select and the two buttons only appear when the key can change
status.

### Actions

- `alienx_burritos.mark_made`
- `alienx_burritos.mark_delivered`
- `alienx_burritos.mark_new` (undo)

Each takes `order_id`, the order number shown on the kitchen board, in the
event and in the `orders` attribute. A cancelled order stays cancelled.

- `alienx_burritos.mark_drop_off_made` (customers are told it's on the way)
- `alienx_burritos.mark_drop_off_delivered`

These move a whole drop-off at once, for automations that run when the
driver leaves and arrives. Give `shift: morning` or `shift: night` (or a
`drop_off_id` from the Orders sensor's `drop_offs` attribute). They only
touch today's sale day and only move orders forward, so a trip on a day off,
a repeat run or a day without that drop-off changes nothing. With no shift,
_made_ takes the next drop-off that still has new orders and _delivered_
takes every made order. Each customer whose order moved gets a push ("On the
way", then "Delivered") if they turned order notifications on. The response
gives `changed` (how many orders moved) and `drop_offs`.

Needs version 1.2.0 of this integration and an ordering site from December
2026 or later.

#### Example: one automation per driver

Create a zone for the drop-off (**Settings → Areas, labels & zones →
Zones**), then:

```yaml
alias: Morning burritos
triggers:
  - trigger: zone
    entity_id: person.morning_driver
    zone: zone.home
    event: leave
    id: leave
  - trigger: zone
    entity_id: person.morning_driver
    zone: zone.drop_off
    event: enter
    id: arrive
actions:
  - choose:
      - conditions:
          - condition: trigger
            id: leave
        sequence:
          - action: alienx_burritos.mark_drop_off_made
            data:
              shift: morning
      - conditions:
          - condition: trigger
            id: arrive
        sequence:
          - action: alienx_burritos.mark_drop_off_delivered
            data:
              shift: morning
```

Copy it for the night run with the other driver's `person` and
`shift: night`.

### Event

`alienx_burritos_order` fires when something changes between refreshes. The
first refresh after Home Assistant starts never fires it.

The event data has:

- `change`: `placed`, `status_changed`, `cancelled` or `updated`
- `order_id`, `day_id`, `date` and `day`
- `customer` and `drop_off`
- `status` and `previous_status`
- `items`, a list such as `["2 × Bacon burrito"]`
- `total`, `note` and `reward` (as above; `null` when there is none)

Example: a phone notification for each new order.

```yaml
automation:
  - alias: New burrito order
    triggers:
      - trigger: event
        event_type: alienx_burritos_order
        event_data:
          change: placed
    actions:
      - action: notify.mobile_app_my_phone
        data:
          title: "New order from {{ trigger.event.data.customer }}"
          message: >-
            {{ trigger.event.data.items | join(', ') }} ·
            {{ trigger.event.data.drop_off }}
```

## Privacy and security

- The key goes only in the `Authorization: Bearer` header over https. Home
  Assistant stores it in its config entry.
- Revoking the key on the site cuts off access on the next refresh.
- Customer display names and order notes appear in Home Assistant's states
  and history. Emails and phone numbers are never sent.
- Diagnostics downloads remove the key, names, notes and items.

## Something wrong?

- **It doesn't work as described:**
  [report a problem](https://github.com/AlienX420710/alienx-burritos-ha/issues/new/choose).
  Issues are public, so never paste your key or anyone's order.
- **A security problem:** keep it private and use
  [GitHub's private report form](https://github.com/AlienX420710/alienx-burritos-ha/security/advisories/new).
  [SECURITY.md](SECURITY.md) has the details.

## Develop

```sh
python3.13 -m venv .venv && . .venv/bin/activate
pip install -r requirements_test.txt
ruff check . && ruff format --check . && pytest -q
```

CI runs the same checks plus hassfest and HACS validation.

## Releases

To release, change `version` in
`custom_components/alienx_burritos/manifest.json` in a pull request. Once it
merges and the checks pass on `main`, the Release workflow publishes a
`vX.Y.Z` GitHub release with generated notes, and HACS offers it as an
update. A push that keeps the same version releases nothing. You can also
run the workflow from the Actions tab.

## License

MIT. See [LICENSE](LICENSE).
