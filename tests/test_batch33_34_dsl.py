import pytest
import responses
from responses import matchers
from upwoof_listings.client import Client
from upwoof_listings.errors import ClientError, ResourceNotFoundError, ValidationError

BASE = "https://www.upwoof.com/api/v1/"

# pylint: disable=redefined-outer-name

BALANCE = {'customer_id': 2, 'listing_id': 1, 'currency': 'NZD', 'balance_cents': 9000, 'current_cents': 4000,
           'days_1_30_cents': 5000, 'days_31_60_cents': 0, 'days_61_90_cents': 0, 'days_over_90_cents': 0,
           'overdue_cents': 5000, 'open_invoice_count': 2, 'oldest_due_on': '2026-11-20',
           'payment_terms_days': 14, 'payment_terms_source': 'customer'}
STAY = {'listing_id': 1, 'customer_id': 2, 'when_reservation_start': '2026-12-07',
        'when_reservation_finish': '2026-12-09'}


@pytest.fixture
def client():
    return Client(api_key="test_key")


class TestCustomerBalances:
    @responses.activate
    def test_get_customer_balance(self, client):
        responses.add(responses.GET, f"{BASE}customers/2/balance", status=200,
                      match=[matchers.query_param_matcher({'access_token': 'test_key', 'listing_id': '1'})],
                      json=BALANCE)
        balance = client.get_customer_balance(customer_id='2', listing_id='1')
        assert balance.overdue_cents == 5000
        assert balance.payment_terms_source == 'customer'

    @responses.activate
    def test_get_customer_balance_not_found(self, client):
        responses.add(responses.GET, f"{BASE}customers/2/balance", status=404, json={'error': 'Not found'})
        with pytest.raises(ResourceNotFoundError):
            client.get_customer_balance(customer_id='2', listing_id='1')

    def test_get_customer_balance_blank_ids(self, client):
        with pytest.raises(ValueError, match="ID cannot be blank"):
            client.get_customer_balance(customer_id='', listing_id='1')
        with pytest.raises(ValueError, match="Listing ID cannot be blank"):
            client.get_customer_balance(customer_id='2', listing_id='')

    @pytest.mark.parametrize('days', [0, 7, 14, 30])
    @responses.activate
    def test_update_customer_payment_terms(self, client, days):
        responses.add(responses.PUT, f"{BASE}customers/2/payment_terms", status=200,
                      match=[matchers.json_params_matcher({'listing_id': '1', 'days': days})],
                      json={**BALANCE, 'payment_terms_days': days})
        balance = client.update_customer_payment_terms(customer_id='2', listing_id='1', days=days)
        assert balance.payment_terms_days == days

    @responses.activate
    def test_update_customer_payment_terms_back_to_the_listings(self, client):
        responses.add(responses.PUT, f"{BASE}customers/2/payment_terms", status=200,
                      match=[matchers.json_params_matcher({'listing_id': '1'})],
                      json={**BALANCE, 'payment_terms_source': 'listing'})
        balance = client.update_customer_payment_terms(customer_id='2', listing_id='1')
        assert balance.payment_terms_source == 'listing'

    @responses.activate
    def test_update_customer_payment_terms_staff(self, client):
        responses.add(responses.PUT, f"{BASE}customers/2/payment_terms", status=403, json={'error': 'Forbidden'})
        with pytest.raises(ClientError):
            client.update_customer_payment_terms(customer_id='2', listing_id='1', days=7)

    def test_update_customer_payment_terms_blank_ids(self, client):
        with pytest.raises(ValueError, match="ID cannot be blank"):
            client.update_customer_payment_terms(customer_id=None, listing_id='1')
        with pytest.raises(ValueError, match="Listing ID cannot be blank"):
            client.update_customer_payment_terms(customer_id='2', listing_id=None)


class TestCreateReservation:
    @responses.activate
    def test_books_several_pets_with_windows(self, client):
        params = {**STAY, 'pet_ids': [3, 4], 'drop_off_window_id': 7, 'pick_up_window_id': 8}
        responses.add(responses.POST, f"{BASE}reservations/", status=201,
                      match=[matchers.json_params_matcher(params)], json={'id': 5})
        assert client.create_reservation(params=params).id == 5

    def test_refuses_both_or_neither_pet_param(self, client):
        with pytest.raises(ValueError, match="Send exactly one of pet_id and pet_ids"):
            client.create_reservation(params={**STAY, 'pet_id': 3, 'pet_ids': [3]})
        with pytest.raises(ValueError, match="Send exactly one of pet_id and pet_ids"):
            client.create_reservation(params=STAY)

    @pytest.mark.parametrize('code', ['window_not_offered', 'too_many_pets'])
    @responses.activate
    def test_new_refusal_codes(self, client, code):
        responses.add(responses.POST, f"{BASE}reservations/", status=422, json={'error': code, 'message': 'No'})
        with pytest.raises(ValidationError) as error:
            client.create_reservation(params={**STAY, 'pet_ids': [3]})
        assert error.value.body['error'] == code


class TestChangingPets:
    @responses.activate
    def test_sends_pet_ids_override_and_acknowledged(self, client):
        params = {'pet_ids': [3, 4], 'override': True, 'acknowledged': True}
        responses.add(responses.PATCH, f"{BASE}reservations/5", status=200,
                      match=[matchers.json_params_matcher(params)], json={'id': 5})
        assert client.patch_reservation(resource_id='5', params=params).id == 5

    @responses.activate
    def test_refusal_carries_the_issues(self, client):
        body = {'error': 'pets_not_changed', 'errors': [],
                'issues': [{'key': 'evaluation', 'message': 'Rex needs an evaluation', 'overridable': True}]}
        responses.add(responses.PUT, f"{BASE}reservations/5", status=422, json=body)
        with pytest.raises(ValidationError) as error:
            client.update_reservation(resource_id='5', params={'pet_ids': [3]})
        assert error.value.body['error'] == 'pets_not_changed'
        assert error.value.body['issues'][0]['overridable'] is True


class TestEntityChanges:
    @responses.activate
    def test_listing_stay_billing_basis(self, client):
        responses.add(responses.PATCH, f"{BASE}listings/1", status=200,
                      match=[matchers.json_params_matcher({'stay_billing_basis': 'per_calendar_day'})],
                      json={'id': 1, 'stay_billing_basis': 'per_calendar_day'})
        listing = client.patch_listing(resource_id='1', params={'stay_billing_basis': 'per_calendar_day'})
        assert listing.stay_billing_basis == 'per_calendar_day'

    @responses.activate
    def test_order_holds(self, client):
        responses.add(responses.GET, f"{BASE}orders/3", status=200,
                      json={'id': 3, 'store_credit_holds': [{'id': 1, 'store_credit_account_id': 4}],
                            'membership_credit_holds': [{'id': 2, 'credits_used': 2}]})
        order = client.get_order(resource_id='3')
        assert order.store_credit_holds[0]['store_credit_account_id'] == 4
        assert order.membership_credit_holds[0]['credits_used'] == 2

    @responses.activate
    def test_deposit_invoice_payment(self, client):
        responses.add(responses.GET, f"{BASE}invoices/9/payments", status=200,
                      json=[{'id': 1, 'tender': 'deposit', 'deposit_invoice_id': 8, 'refundable_cents': 0}])
        part = client.get_invoice_payments(invoice_id='9')[0]
        assert part.tender == 'deposit'
        assert part.deposit_invoice_id == 8

    @responses.activate
    def test_complimentary_store_credit(self, client):
        params = {'listing_id': 1, 'amount_cents': 500, 'reason': 'Paid at the desk', 'complimentary': False}
        responses.add(responses.POST, f"{BASE}customers/2/store_credit/adjustments", status=201,
                      match=[matchers.json_params_matcher(params)], json={'id': 3, 'complimentary': False})
        assert client.adjust_customer_store_credit(customer_id='2', params=params).complimentary is False

    @responses.activate
    def test_review_updated_in_place(self, client):
        responses.add(responses.POST, f"{BASE}reservations/5/review", status=200,
                      json={'id': 1, 'reviewer_name': 'Ana H.', 'stay_kind': 'daycare', 'stay_month': '2026-03'})
        review = client.create_reservation_review(reservation_id='5', params={'rating': 5, 'body': 'Great'})
        assert review.id == 1
        assert review.stay_month == '2026-03'

    @responses.activate
    def test_evaluation_that_never_expires(self, client):
        params = {'pet_id': 3, 'result': 'passed', 'never_expires': True}
        responses.add(responses.POST, f"{BASE}reservations/5/pet_evaluations", status=201,
                      match=[matchers.json_params_matcher(params)], json={'id': 2, 'expires_on': None})
        assert client.create_reservation_pet_evaluation(reservation_id='5', params=params).expires_on is None

    @responses.activate
    def test_medication_plan_limits(self, client):
        params = {'listing_id': 1, 'medication_name': 'Gabapentin', 'frequency': 'as_needed',
                  'max_doses_per_day': 3, 'min_hours_between_doses': 4.5}
        responses.add(responses.POST, f"{BASE}pets/2/medication_plans", status=201,
                      match=[matchers.json_params_matcher(params)],
                      json={'id': 6, 'max_doses_per_day': 3, 'min_hours_between_doses': 4.5})
        plan = client.create_pet_medication_plan(pet_id='2', params=params)
        assert plan.min_hours_between_doses == 4.5

    @responses.activate
    def test_expired_waitlist_entries(self, client):
        responses.add(responses.GET, f"{BASE}training_courses/4/waitlist_entries", status=200,
                      match=[matchers.query_param_matcher({'access_token': 'test_key', 'status': 'expired'})],
                      json=[{'id': 1, 'status': 'expired', 'offer_expires_at': '2026-12-01T10:00:00Z'}])
        entries = client.get_training_course_waitlist_entries(training_course_id='4', params={'status': 'expired'})
        assert entries[0].status == 'expired'
