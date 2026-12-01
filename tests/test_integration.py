import json
import os
import re

import pytest
import vcr
from upwoof_listings.client import Client

# These tests replay the responses recorded in tests/cassettes from UpWoof's staging API, so they run offline, with
# no API key, on every test run. The access token is filtered out of each recorded request, so the placeholder key
# below matches them as well as a real one does. To record them again against staging, set UPWOOF_API_KEY to a staging
# API key and UPWOOF_RECORD=1: each request then goes to staging and its cassette is rewritten. Without UPWOOF_RECORD a
# request with no recording fails instead of reaching the network, so a test never depends on staging being up.
API_KEY = os.environ.get('UPWOOF_API_KEY') or 'recorded-cassettes-need-no-key'
RECORD = os.environ.get('UPWOOF_RECORD') == '1'

CASSETTES = os.path.join(os.path.dirname(__file__), 'cassettes')

if RECORD and not os.environ.get('UPWOOF_API_KEY'):
    raise RuntimeError('UPWOOF_RECORD=1 needs UPWOOF_API_KEY set to a staging API key')

# Staging holds UpWoof's demo data beside copies of real pet hotels' listings, and this repository is public, so a
# recording keeps only the demo records: a list keeps the items whose email addresses are all demo ones, and a single
# record with any other address is refused. Only the response headers the client reads are kept.
# Each demo customer also has an UpWoof email address on (staging.)upwoof.net.
DEMO_EMAIL_DOMAINS = ('test.com', 'tahi.co.nz', 'rua.co.nz', 'example.com', 'example.test', 'upwoof.test', 'upwoof.net')
KEPT_RESPONSE_HEADERS = ('Content-Type', 'Date')
EMAIL = re.compile(r'[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})')


def demo_only(value):
    """Whether every email address in a JSON value belongs to the demo data."""
    return all(demo_domain(domain) for domain in EMAIL.findall(json.dumps(value)))


def demo_domain(domain):
    """Whether an email address's domain is one of the demo data's, or a subdomain of one."""
    domain = domain.lower()
    return any(domain == demo or domain.endswith('.' + demo) for demo in DEMO_EMAIL_DOMAINS)


def keep_demo_records(response):
    """VCR before_record_response hook: strips a staging response down to its demo records and plain headers."""
    response['headers'] = {name: value for name, value in response['headers'].items()
                           if name in KEPT_RESPONSE_HEADERS}
    body = response['body']['string']
    if isinstance(body, bytes):
        body = body.decode('utf-8')
    data = json.loads(body)
    if isinstance(data, list):
        kept = [item for item in data if demo_only(item)]
        if len(kept) < len(data):
            dropped = {d for item in data for d in EMAIL.findall(json.dumps(item)) if not demo_domain(d)}
            print(f'Left {len(data) - len(kept)} non-demo records out of the recording ({", ".join(sorted(dropped))})')
        data = kept
    elif not demo_only(data):
        raise ValueError('A recorded record holds a non-demo email address; record with a demo account')
    # VCR also runs this hook on each response it loads for replay, and replays the body as bytes.
    response['body']['string'] = json.dumps(data, separators=(',', ':')).encode('utf-8')
    return response


my_vcr = vcr.VCR(
    cassette_library_dir=CASSETTES,
    record_mode='all' if RECORD else 'none',
    before_record_response=keep_demo_records,
    decode_compressed_response=True,
    filter_query_parameters=['access_token'],
    match_on=['method', 'scheme', 'host', 'port', 'path', 'query'],
)

@pytest.fixture(autouse=True)
def fresh_cassette(request):
    """When recording, deletes the test's cassette first: VCR's 'all' mode appends to an existing one."""
    if RECORD:
        path = os.path.join(CASSETTES, request.node.name.removeprefix('test_') + '.yaml')
        if os.path.exists(path):
            os.remove(path)


@pytest.fixture
def client():
    return Client(api_key=API_KEY, url='https://staging.upwoof.com/api/v1/')

class TestIntegration:
    @my_vcr.use_cassette('get_listings.yaml')
    def test_get_listings(self, client):
        listings = client.get_listings()
        assert isinstance(listings, list)
        assert listings, 'the recording holds at least one record'
        assert all(hasattr(item, 'id') for item in listings)

    @my_vcr.use_cassette('get_pets.yaml')
    def test_get_pets(self, client):
        pets = client.get_pets()
        assert isinstance(pets, list)
        assert pets, 'the recording holds at least one record'
        assert all(hasattr(item, 'id') for item in pets)

    @my_vcr.use_cassette('get_accommodations.yaml')
    def test_get_accommodations(self, client):
        accommodations = client.get_accommodations()
        assert isinstance(accommodations, list)
        assert accommodations, 'the recording holds at least one record'
        assert all(hasattr(item, 'id') for item in accommodations)

    @my_vcr.use_cassette('get_customers.yaml')
    def test_get_customers(self, client):
        customers = client.get_customers()
        assert isinstance(customers, list)
        assert customers, 'the recording holds at least one record'
        assert all(hasattr(item, 'id') for item in customers)

    @my_vcr.use_cassette('get_invoices.yaml')
    def test_get_invoices(self, client):
        invoices = client.get_invoices()
        assert isinstance(invoices, list)
        assert invoices, 'the recording holds at least one record'
        assert all(hasattr(item, 'id') for item in invoices)

    @my_vcr.use_cassette('get_orders.yaml')
    def test_get_orders(self, client):
        orders = client.get_orders()
        assert isinstance(orders, list)
        assert orders, 'the recording holds at least one record'
        assert all(hasattr(item, 'id') for item in orders)

    @my_vcr.use_cassette('get_reservations.yaml')
    def test_get_reservations(self, client):
        reservations = client.get_reservations()
        assert isinstance(reservations, list)
        assert reservations, 'the recording holds at least one record'
        assert all(hasattr(item, 'id') for item in reservations)

    @my_vcr.use_cassette('get_users.yaml')
    def test_get_users(self, client):
        users = client.get_users()
        assert isinstance(users, list)
        assert users, 'the recording holds at least one record'
        assert all(hasattr(item, 'id') for item in users)

    @my_vcr.use_cassette('get_user_me.yaml')
    def test_get_user_me(self, client):
        user = client.get_user_me()
        assert hasattr(user, 'id')

    @my_vcr.use_cassette('get_animal_types.yaml')
    def test_get_animal_types(self, client):
        animal_types = client.get_animal_types()
        assert isinstance(animal_types, list)
        assert animal_types, 'the recording holds at least one record'
        assert all(hasattr(item, 'id') for item in animal_types)

    @my_vcr.use_cassette('get_accommodation_types.yaml')
    def test_get_accommodation_types(self, client):
        accommodation_types = client.get_accommodation_types()
        assert isinstance(accommodation_types, list)
        assert accommodation_types, 'the recording holds at least one record'
        assert all(hasattr(item, 'id') for item in accommodation_types)

    @my_vcr.use_cassette('get_breeds.yaml')
    def test_get_breeds(self, client):
        breeds = client.get_breeds()
        assert isinstance(breeds, list)
        assert breeds, 'the recording holds at least one record'
        assert all(hasattr(item, 'id') for item in breeds)
