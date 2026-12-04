# UpWoof Listings Python Client

A Python wrapper for the UpWoof Listings API.

## Installation

Install the package via pip:

```bash
pip install upwoof-listings-python-client
```

## Usage

```python
import upwoof_listings

# Set your API key
upwoof_listings.api_key = 'your_api_key'

# Get the client
client = upwoof_listings.get_client()

# List all listings
listings = client.get_listings()
```

### Errors

Every non-2xx response raises a `upwoof_listings.errors.ClientError` carrying the `response`, its parsed JSON
`body` (None when there is none) and the API's messages in `errors`: the body's `errors` list (a dict of
messages keyed by field gives its values), else its single `message`, else an empty list. Two subclasses
narrow it:

* `ResourceNotFoundError` (HTTP 404). `redeem_gift_card` answers 404 for any code that isn't a usable gift
  card for the order's listing (unknown, expired, used up or another listing's), the same for each.
* `ValidationError` (HTTP 422): the API refused the request. Changing a reservation's dates through
  `update_reservation`/`patch_reservation` runs the availability check, rebuilds the order and fires
  `reservation.duration_changed`; a date change it refuses raises this, with the reasons in `errors`.

A staff member's token whose permission group doesn't allow the matching page at the listing gets `ClientError`
(HTTP 403, "Your permission group doesn't allow this at this listing"). A collection read without `listing_id`
(reservations, customers, pets, invoices, orders, accommodations, credit notes, pet evaluations, training courses,
store credit) answers 403 when the group denies it at any of the caller's listings; pass a `listing_id` it allows.

A refused custom field answer (`update_customer_custom_fields`/`update_pet_custom_fields`/
`update_reservation_custom_fields`) raises `ValidationError` with `body['unknown_custom_field_ids']` and
`body['errors']` (messages keyed by field definition id); nothing is saved.

```python
from upwoof_listings.errors import ValidationError

try:
    client.patch_reservation(resource_id='42', params={'when_reservation_finish': '2026-12-20'})
except ValidationError as error:
    print(error.errors)
```

### Refunding an invoice that was paid in parts (changed in 0.14.0)

An invoice can be paid in parts: cash, a check, a card reader, store credit, or online (`get_invoice_payments`).
**Creating a credit note on a paid invoice that was taken in parts now needs `invoice_payment_id`**, the part the
refund goes back through: a card reader part is refunded to its card, cash or a check is recorded as refunded out
of band, and store credit is credited back to the customer. `create_credit_note` without it raises
`ValidationError` (HTTP 422, "Payment to refund must be chosen: ..."), as does naming more than the part has left to
refund; a part that isn't the invoice's own raises `ResourceNotFoundError`. Code that created credit notes on such
an invoice before 0.14.0 must now pass the part. An invoice paid in one go online is unchanged.

### Pagination

List methods take `page` and `per_page` params. The API returns at most 100 records a page (default 20),
so the client never asks for more: a larger `per_page` is sent as 100 (`Client.MAX_PER_PAGE`).

### Resources

Besides the CRUD methods for each core resource (`get_<resources>`, `get_<resource>`, `create_<resource>`,
`update_<resource>`, `patch_<resource>`, `delete_<resource>`), the client wraps:

* Pet evaluations: `get_pet_evaluations`, `get_pet_evaluation`, `create_reservation_pet_evaluation`.
* Pet deactivation: `deactivate_pet` (`passed_away`, `rehomed` or `other`), `reactivate_pet`. Booking an inactive
  pet (`create_reservation`, or `update_reservation` when every pet is inactive) raises `ValidationError`.
  `delete_pet` raises `ValidationError` (`body['error']` `pet_has_history`) for a pet with any stay or listing
  record; deactivate such a pet instead.
* Recurring bookings: `get_recurring_reservation_schedules` (filter by `active`, `customer_id`, `listing_id`),
  `get_recurring_reservation_schedule`, `create_recurring_reservation_schedule` (books the first four weeks of
  dates at once, awaiting review, and emails the customer) and `patch_recurring_reservation_schedule` (`weekdays`,
  `interval`, `pet_ids`, `end_date`; dates no longer booked that still await review, or confirmed themselves and
  haven't started, are cancelled). `weekdays` are `monday` to `sunday`, `interval` 1 to 4 weeks. A schedule set up
  over the API confirms its dates itself when they fit. `deactivate_recurring_reservation_schedule` stops one
  (cancelling its stays still awaiting review, or confirmed themselves and not started, free of charge);
  `skip_recurring_reservation_schedule_date` skips one upcoming date (within 90 days) and
  `restore_recurring_reservation_schedule_date` restores a skipped one. A stopped schedule raises `ValidationError`.
* Physical units (runs and kennels): an accommodation's `units` lists them (`id`, `name`, `sort`, `active`,
  `needs_cleaning`); a reservation's `accommodation_assignments` (`id`, `accommodation_id`, `accommodation_unit`)
  says which unit each booked accommodation is placed in. `update_reservation_unit_assignment` moves an
  assignment to another active unit (or out of its unit, with no `accommodation_unit_id`); a unit another stay
  holds raises `ValidationError`.
* Care plans (any team member, `listing_id` required): `get_pet_feeding_plans`, `get_pet_feeding_plan`,
  `create_pet_feeding_plan`, `patch_pet_feeding_plan`, `delete_pet_feeding_plan`, and the same five for
  `..._pet_medication_plan...` (`frequency` `once_daily`, `twice_daily`, `three_times_daily` or `as_needed`;
  `dose_times` "HH:MM"). They are copied onto each stay at check-in.
* Care log: `get_reservation_care_log_entries` (filter by `date`, `entry_type`, `status`) and
  `complete_care_log_entry` (`outcome` `ate_all`, `ate_some`, `ate_none`, `given` or `refused`; a medication's
  `dose_given` and `administration_notes`, required when refused).
* Credit notes: their amount fields now include any tax Stripe credits back with them (values only; no new
  fields).
* Accommodations: `create_accommodation` and `delete_accommodation` are owner/manager only (a staff member's
  token raises `ClientError`, HTTP 403).
* Store credit: `get_customer_store_credit`, `get_customer_store_credit_transactions`,
  `adjust_customer_store_credit` (owner/manager with two-factor authentication on). Credit added is
  `complimentary` (goodwill, a discount when spent) unless you send `complimentary: False` for credit the customer
  paid for; each transaction says `complimentary` (0.24.0).
* Customer balances (0.24.0): `get_customer_balance(customer_id=, listing_id=)` (any team member) gives what a
  customer owes the listing on unpaid invoices, aged by due date (`balance_cents`, `current_cents`,
  `days_1_30_cents`, `days_31_60_cents`, `days_61_90_cents`, `days_over_90_cents`, `overdue_cents`,
  `open_invoice_count`, `oldest_due_on`, `currency`) and their payment terms there (`payment_terms_days`: 0 for due
  on receipt, 7, 14 or 30; `payment_terms_source`: `customer` or `listing`).
  `update_customer_payment_terms(customer_id=, listing_id=, days=None)` (owner/manager) sets the customer's own
  terms for invoices raised from then on, or, with no `days`, puts them back on the listing's.
* Pricing rules (owner/manager): `get_listing_pricing_rules`, `get_listing_pricing_rule`,
  `create_listing_pricing_rule`, `patch_listing_pricing_rule`, `delete_listing_pricing_rule`.
* Membership plans (read only): `get_listing_membership_plans`, `get_listing_membership_plan`. A plan's
  `credit_uses` lists what a credit pays for (`stays`, `classes`, `lessons`, `grooming`); `credit_use` and
  `credits_cover_lessons` are deprecated, derived from it. Invoice line items carry `discount` and
  `order_line_item_type` (e.g. `MembershipDiscountOrderLineItem`).
* Custom fields: `get_listing_custom_field_definitions`, `update_customer_custom_fields`,
  `update_pet_custom_fields`, `update_reservation_custom_fields`. Customers, pets and reservations carry their
  answers in `custom_fields`.
* Special opening hours: `get_listing_special_opening_hours`.
* Notification wording (owner/manager): `get_listing_notification_templates`,
  `update_listing_notification_template`, `delete_listing_notification_template`. `notification_key` may be
  `appointment_reminder` (the day-before appointment reminder; email and `any_type` only).
* Training: `get_training_courses`, `get_training_course`, `get_training_course_sessions`,
  `get_training_course_enrollments`, `create_training_course_enrollment`, `get_training_course_waitlist_entries`,
  `get_training_enrollment`, `cancel_training_enrollment`.
* Review page links: `update_listing`/`patch_listing` accept `google_review_url`, `yelp_review_url` and
  `facebook_review_url` (owner/manager), which listings return.
* `get_order` also returns the order a standalone grooming appointment or private lesson is billed on, and any
  order `get_orders` lists that has nothing behind it (such as one made with `create_order`).
* Card readers: `get_listing_card_readers`, `create_listing_card_reader`, `delete_listing_card_reader` (registering
  or removing one needs owner/manager with two-factor authentication on). In-person payments on a reader:
  `create_invoice_terminal_payment`, `get_invoice_terminal_payment`, `cancel_invoice_terminal_payment`, and the
  same three for a shop sale (`create_retail_sale_terminal_payment`, ...). Poll the `get_` method until `status`
  leaves `processing` (`succeeded`, `failed` or `canceled`).
* Online appointment booking, for grooms, private lessons, facility tours and pet transport trips:
  `get_listing_grooming_services`, `get_listing_groomers`, `get_listing_grooming_open_times`,
  `create_listing_grooming_appointments`, `get_listing_grooming_appointments`, and the same five for lessons
  (`get_listing_lesson_services`, `get_listing_trainers`, `get_listing_lesson_open_times`,
  `create_listing_lesson_appointments`, `get_listing_lesson_appointments`), tours (`..._tour_...`,
  `get_listing_tour_hosts`; a tour takes no `pet_ids`) and transport (`..._transport_...`,
  `get_listing_transport_drivers`; a trip takes a pickup and optional drop-off address). A booking that takes a
  deposit comes back `pending_payment` with a `checkout_url` to send the customer to (also for a customer with no
  UpWoof account); pass `success_url`/`cancel_url` (https) for where they return to. Grooms and lessons take
  `pay_with_membership_credits` (one household membership credit an appointment, no deposit). An appointment's
  `status` may be `no_show`; `mark_grooming_appointment_no_show`, `mark_lesson_no_show`, `mark_tour_no_show` and
  `mark_transport_no_show` mark one whose start has passed (a held deposit is kept, owner/manager only; else the
  listing's no-show fee is billed). `reminder_sent_at` says when its day-before reminder went out.
* **Behaviour change (340):** `redeem_gift_card` now holds the card as a payment: the order's `price_cents` and
  `order_line_items` no longer change, and the hold is listed in the order's `gift_card_holds` (`amount_cents`,
  `currency`, `gift_card_id`, `invoice_payment_id`, `settled_at`, `reversed_at`).
* Authorized pickups (any team member, `listing_id` required): `get_customer_authorized_pickups`,
  `get_customer_authorized_pickup`, `create_customer_authorized_pickup`, `patch_customer_authorized_pickup`,
  `delete_customer_authorized_pickup`.
* Customer tags (owner/manager): `get_listing_customer_tags`, `create_listing_customer_tag`,
  `patch_listing_customer_tag`, `delete_listing_customer_tag`, `tag_listing_customer`, `untag_listing_customer`.
  Customers carry `customer_tags`, `get_customers` takes `customer_tag_id`, and pricing rules take
  `customer_tag_ids`.
* Pricing rules also take stay conditions `minimum_nights`, `minimum_pets`, `minimum_weight_lbs`, and
  `stacking_mode` `exclusive_stay_adjustment`.
* Shop products on a stay: `get_listing_stay_products`, `get_reservation_retail_items`,
  `create_reservation_retail_item`, `patch_reservation_retail_item` (changes the `quantity`, 1-99, at the price
  it was added at, while the stay's order is still open; the customer isn't told), `delete_reservation_retail_item`.
  Adding a product already on the stay raises `ValidationError`; change its quantity instead.
* Split payments: `get_invoice_payments` (any team member), `create_invoice_payment` (records part of an open
  invoice taken in `cash` or by `check`; `amount_cents` defaults to everything still owed) and
  `refund_invoice_payment` (refunds one part while the invoice is still open; what is refunded is owed again).
  Recording and refunding need owner/manager with two-factor authentication on. A part's `tender` is
  `card_online`, `card_reader`, `cash`, `check`, `store_credit`, `gift_card` (refunding a gift card part puts the
  value back on the card), `membership_credit` or `deposit` (the stay's paid deposit paying its main invoice;
  `deposit_invoice_id` names the deposit invoice, and it is never refundable here) (0.24.0); `refundable_cents`, `refunded_cents` and `net_amount_cents` say what is left. See "Refunding an invoice that was paid in parts" above.
* Attendance confirmations ("still coming?" requests, read only): `get_reservation_attendance_confirmations`,
  `get_listing_attendance_confirmations` (filter by `date` and `status`: `pending`, `confirmed`, `declined`).
  `visit_on` is the daycare day asked about (None for the whole stay); `visit_date` is that day or the stay's
  first day.
* A customer's `billing_address`, `email`, `phone_number` and `physical_address`, and an order's
  `order_line_items`, `price_cents` and `uw_fee_amount_cents`, are None for a staff member whose permission
  group hides customers' contact details or a stay's charges.
* Playgroups: `get_listing_play_yards`, `get_listing_play_yard`, `create_listing_play_yard`,
  `patch_listing_play_yard`, `delete_listing_play_yard`, `get_listing_playgroup_assignments`,
  `create_listing_playgroup_assignment`, `patch_listing_playgroup_assignment` (moves a dog to another yard),
  `delete_listing_playgroup_assignment`. Placements carry the board's `warnings`.
* Report cards for a whole day: `get_listing_report_cards`, `start_listing_report_cards`,
  `publish_listing_report_cards`; a card's photos: `get_report_card_photos`, `share_report_card_photo`,
  `unshare_report_card_photo` (the listing's website photo stream). Report cards carry `reservation_id`.
* Email addresses (`<role_key>+<listing id>@upwoof.net`): `get_listing_email_addresses` (always includes
  `bookings`), `get_listing_email_address`, and, for an owner/manager, `create_listing_email_address` (`name` and
  `role_key` required; `recipient_scope` `owners_and_managers`, `all_team` or `selected` with
  `selected_user_ids`; `active`, `show_on_profile`), `patch_listing_email_address` and
  `delete_listing_email_address`. The bookings address can't be deleted or have its `role_key` changed
  (`ValidationError`). `get_listing_inbound_emails` lists the emails received, newest first (filter by
  `outcome` and `since`); each says its `outcome`, `reason`, sender and the `conversation_id` or `lead_id` it
  went to.
* A customer's `upwoof_email_address` is their own UpWoof address (`<first-name>+<token>@upwoof.net`), None when
  the caller's permission group hides customers' contact details.
* AI assistants: an email address's `ai_role` (`front_desk`, `bookings`, `billing`, `grooming`, `training`,
  `pet_care`; None switches it off) puts an AI assistant on its email, set with `create_listing_email_address` or
  `patch_listing_email_address` alongside `ai_instructions` (at most 2,000 characters) and `ai_review_required`
  (false lets it act on its own when sure, and needs `ai_automatic_confirmation: true` in the same request). An
  address also says `ai_active`, `ai_automatic_since` and `ai_automatic_enabled_by_user_id`. What the assistant
  read and recommends are AI tasks: `get_listing_ai_tasks` (newest first; filter by `listing_email_address_id`
  and `status`), `get_listing_ai_task` (adds `body_text` and `recommendation`), and for a task awaiting review
  `approve_listing_ai_task` (an optional `params` key amends the recommended action's params),
  `decline_listing_ai_task` (optional `note`) and `handle_listing_ai_task` (a task that needs a person). A
  refusal is a `ValidationError` (`ai_task_refused` or `unknown_params`). A team member sees only the tasks of
  the addresses they receive unless they are an owner or manager.
* Listing websites (owner/manager): `get_listing_website` (its `subdomain`, `primary_host`, `public_url`,
  `admin_url`, `status`, `theme`, `palette`, `bookings_enabled`, `custom_domain`, `custom_domain_status`,
  `monthly_price` and billing fields; never its secrets) and `update_listing_website` (`theme` `classic`, `modern`
  or `playful`; `palette` `primary`, `secondary`, `accent` as `#rrggbb`, blank for the theme's own; `bookings_enabled`;
  `custom_domain`, blank to detach). A listing with no website raises `ResourceNotFoundError`; a refused domain
  raises `ValidationError` (`custom_domain_refused`).
* **Removed in 0.21.0:** the Heroku listing CMS app methods (`get_uw_listing_cms_apps` and the rest) and the
  `UwListingCmsApp` resource. The listing website replaces them.
* **Changed in 0.25.0:** a reservation carries `review_deadline`: when a request still awaiting review is cancelled
  without charge unless the listing answers it (72 hours at a listing nobody has claimed, otherwise the listing's own
  setting, and never past the stay's start). It is null in every other state.
* **Changed in 0.24.0:**
  * `create_reservation` takes `pet_ids` (several pets on one stay) in place of `pet_id` (send exactly one of
    them, else `ValueError`), and optional `drop_off_window_id`/`pick_up_window_id` (windows the listing offers
    on the check-in/check-out day). The dates are calendar days; times come from the windows. New refusal codes:
    `window_not_offered`, `too_many_pets`.
  * `update_reservation`/`patch_reservation` take `pet_ids` to change a stay's pets (with `override` and
    `acknowledged`); a refusal is a `ValidationError` with `body['error']` `pets_not_changed`, `body['errors']` and
    `body['issues']` (`key`, `message`, `overridable`).
  * `update_listing`/`patch_listing` take `stay_billing_basis` (`per_night` or `per_calendar_day`), which listings
    return; it and `currency` need an owner/manager, and a listing that has transacted refuses a new `currency`.
  * Orders carry `store_credit_holds` and `membership_credit_holds` (store credit and membership credits held to
    pay the main invoice, like `gift_card_holds`); using them no longer lowers `price_cents`. Line item types may
    be `StayWindowChargeOrderLineItem`, `EstimatePriceLockOrderLineItem` or `MembershipPackageDiscountOrderLineItem`.
  * `create_reservation_review` updates the customer's earlier review of the listing (HTTP 200, same id) instead
    of adding a second one. Reviews carry `stay_kind` and `stay_month`; `reviewer_name` is "Ana H." or "Former
    guest".
  * `create_reservation_pet_evaluation` takes `never_expires`; vaccine names include `civ` and `leptospirosis`;
    medication plans take and return `max_doses_per_day` and `min_hours_between_doses`, and care log entries say
    `dose_limit_overridden_by_user_id`; training waitlist entries carry `offer_expires_at` and may be `expired`.
* Conversations: `get_listing_conversations` lists a listing's conversations, most recently active first (filter
  by `customer_id` and `updated_since`), each with its `participants` (`customer_id`, `name`, `kind`:
  `team_member` or `customer`) and the `listing_email_address` it started at; `get_listing_conversation` adds every
  message, oldest first (`body`, `origin`: `web`, `email`, `automated`, `ai` or `api`, and the sender's id, name
  and kind). `create_listing_conversation_message` replies to everyone in it as you (`params={'body': '...'}`,
  at most 20,000 characters, origin `api`); you must take part in the conversation (else a `ClientError`, HTTP
  403 `not_a_participant`), and 30 replies per 10 minutes per token are allowed. Any team member may read.

A list value in a `get_` method's params is sent as `key[]=...` for each item, which is how the API reads a list.

### The site API (listing websites)

A listing's UpWoof website talks to `/api/v1/site` with its own site token (`UPWOOF_SITE_TOKEN`), not an API key.
`SiteClient` sends it as `Authorization: Bearer <token>` (never in the URL):

```python
import os
from upwoof_listings.site_client import SiteClient

site = SiteClient(os.environ['UPWOOF_SITE_TOKEN'])
site.get_site_config()          # theme, palette, hosts, status, bookings_enabled
site.get_site_listing()         # name, contact details, address, opening hours, special hours, photos, rating
site.get_site_accommodations()
site.get_site_offerings()       # services, training classes, memberships, gift cards, store credit, shop, cameras
site.get_site_reviews(page=2)
site.get_site_availability(params={'check_in': '2026-12-07', 'check_out': '2026-12-09', 'dogs': 1, 'cats': 0})
site.create_site_booking_request(params={
    'check_in': '2026-12-07', 'check_out': '2026-12-09', 'accommodation_id': 3,
    'drop_off_window_id': 11, 'pick_up_window_id': 12,
    'owner': {'first_name': 'Ana', 'last_name': 'Hika', 'email': 'ana@example.com', 'phone': '+64 21 555 0100'},
    'pets': [{'name': 'Tama', 'species': 'dog', 'breed': 'Huntaway', 'weight_kg': 20}],
    'accepted_terms': True}, visitor_ip=visitor_ip)
site.create_site_inquiry(params={'first_name': 'Ana', 'last_name': 'Hika', 'email': 'ana@example.com',
                                 'phone': '+64 21 555 0100', 'message': 'Do you take puppies?'})
```

`get_site_listing()` also gives the logo as a small PNG (`favicon_url`), the listing's public UpWoof email addresses
(`email_addresses`), its announcements from the last 30 days (`announcements`) and whether a temperament evaluation
comes first (`evaluation`: `required`, `visits_offered`) (0.23.0). `get_site_offerings()` (0.23.0) lists `services`
(grooming, private lessons, tours and transport bookable online: `kind`, `name`, `duration_minutes`, `price`,
`per_km_price`, `book_url`), `training_courses`, `memberships`, `shop_products`, `webcams`, and whether `gift_cards`,
`store_credit` and the `shop` are sold online (`offered`, `url`); each URL is the UpWoof page that books or buys it.
Each review from `get_site_reviews()` gives `reviewer_name`, `stay_kind` (`boarding` or `daycare`) and `stay_month`
(`YYYY-MM`) (0.24.0).

A booking request makes a reservation awaiting the listing's review. A refusal raises `ValidationError`, its
`body['error']` one of `bookings_disabled`, `invalid`, `unavailable`, `breed_not_accepted`, `evaluation_required`,
`customer_refused` or `terms_not_accepted` (inquiries: `inquiries_disabled` or `invalid`). A bad token raises
`ClientError` (401), and too many requests `ClientError` (429, `rate_limited`). Pass the visitor's address as
`visitor_ip`: booking requests and inquiries are limited to 10 a minute per token and visitor.

### Verifying webhooks

Each webhook delivery carries `X-Upwoof-Timestamp` (Unix seconds) and `X-Upwoof-Timestamped-Signature`
(`Base64(HMAC-SHA256(secret, "<timestamp>.<body>"))`) alongside the body-only `X-Upwoof-Signature`.
Verify the timestamped one against the raw request body; it also rejects a delivery more than five minutes
old (or ahead), so a captured request can't be replayed:

```python
from upwoof_listings import webhooks

if not webhooks.verify_timestamped_signature(
        raw_body, headers[webhooks.TIMESTAMP_HEADER],
        headers[webhooks.TIMESTAMPED_SIGNATURE_HEADER], secret):  # tolerance=300 by default
    return 400
```

`webhooks.verify_signature(raw_body, headers[webhooks.SIGNATURE_HEADER], secret)` still checks the
body-only signature.

A `store_credit.balance_changed` event (one delivery per store credit ledger movement, `data` the store credit
transaction) joins the reservation, invoice and credit note events a subscription can choose.

An `inbound_email.received` event is sent for each email received at one of the listing's addresses; its
`data` is the inbound email record `get_listing_inbound_emails` returns. Its `conversation_id` (and `message_id`)
lead into `get_listing_conversation` and `create_listing_conversation_message`, to read the thread and answer it.

`ai_task.awaiting_review`, `ai_task.needs_attention` and `ai_task.completed` are sent each time an AI task moves
into that status; `data` is the task as `get_listing_ai_tasks` lists it (no `body_text` or `recommendation`).

## Documentation

https://www.upwoof.com/api-docs/v1

## Contributing

1. Fork it ( https://github.com/dior001/upwoof-listings-python-client/fork )
2. Create your feature branch (`git checkout -b my-new-feature`)
3. Commit your changes (`git commit -am 'Add some feature'`)
4. Push to the branch (`git push origin my-new-feature`)
5. Create a new Pull Request

## License

The library is available as open source under the terms of the [MIT License](LICENSE).
