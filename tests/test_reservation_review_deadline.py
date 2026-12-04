import pytest
import responses
from upwoof_listings.client import Client

BASE = "https://www.upwoof.com/api/v1/"


@pytest.mark.parametrize("state,deadline", [("awaiting_review", "2027-01-06T21:00:00.000Z"), ("confirmed", None)])
@responses.activate
def test_review_deadline_is_passed_through(state, deadline):
    responses.add(responses.GET, f"{BASE}reservations/1", status=200,
                  json={"id": 1, "workflow_state": state, "review_deadline": deadline})
    reservation = Client(api_key="test_key").get_reservation(resource_id="1")
    assert reservation.review_deadline == deadline
