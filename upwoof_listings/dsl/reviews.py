from typing import Any, Dict, List, Optional
from .. import resources

class ReviewsDSL:
    def get_listing_reviews(self, *, listing_id: str,
                            params: Optional[Dict[str, Any]] = None) -> List[resources.Review]:
        """The published reviews for a listing (each customer's latest review only)."""
        if not listing_id:
            raise ValueError("ID cannot be blank")
        return resources.Review.parse(self.request('get', f"listings/{listing_id}/reviews", query=params))

    def create_reservation_review(self, *, reservation_id: str, params: Dict[str, Any]) -> resources.Review:
        """Create or update a review for a completed reservation (`rating` 1-5, optional `body`). When the
        customer already has a published review of the listing from an earlier stay, that review (same id) is
        updated, moved onto this reservation and republished (HTTP 200); otherwise one is created (HTTP 201). An
        invalid update raises ValidationError. Reviews carry `reviewer_name` ("Ana H.", or "Former guest"),
        `stay_kind` (boarding or daycare) and `stay_month` ("YYYY-MM")."""
        if not reservation_id:
            raise ValueError("ID cannot be blank")
        return resources.Review.parse(self.request('post', f"reservations/{reservation_id}/review", query=params))

    def respond_to_review(self, *, listing_id: str, params: Dict[str, Any]) -> resources.Review:
        if not listing_id:
            raise ValueError("ID cannot be blank")
        return resources.Review.parse(self.request('post', f"listings/{listing_id}/review_response", query=params))
