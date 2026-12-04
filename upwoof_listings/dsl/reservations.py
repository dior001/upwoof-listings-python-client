from typing import Any, Dict, List, Optional
from .. import resources

class ReservationsDSL:
    def get_reservations(self, params: Optional[Dict[str, Any]] = None) -> List[resources.Reservation]:
        return resources.Reservation.parse(self.request('get', 'reservations/', query=params))

    def get_reservation(self, *, resource_id: str) -> resources.Reservation:
        """Get a reservation. Its `review_deadline` says when a request awaiting review is cancelled unless it is
        answered."""
        if not resource_id:
            raise ValueError("ID cannot be blank")
        return resources.Reservation.parse(self.request('get', f"reservations/{resource_id}"))

    def create_reservation(self, *, params: Dict[str, Any]) -> resources.Reservation:
        """Book a confirmed stay, as a team member booking it would: the optional `accommodation_id`
        (else the best fit for the pets), the drop-off and pick-up windows asked for (`drop_off_window_id`,
        `pick_up_window_id`; else the check-in day's first drop-off and the check-out day's last pick-up window;
        ignored for a daycare unit), and its order. `when_reservation_start` and `when_reservation_finish` are the
        check-in and check-out calendar days (any time of day is ignored; arrival and departure times are chosen
        by window id). Send exactly one of `pet_id` (one pet) or `pet_ids` (several pets on one stay), each the
        customer's household's and known to the listing (else ResourceNotFoundError); otherwise ValueError. A
        stay that can't be booked raises ValidationError (HTTP 422) and nothing is created: inactive pets (every
        one named), or `body['error']` one of accommodation_not_found, no_accommodation, no_window,
        window_not_offered, too_many_pets, no_capacity, over_species_cap, breed_not_accepted,
        acknowledgement_required, evaluation_required or invalid_stay, with a message saying why."""
        if sum(1 for key in ('pet_id', 'pet_ids') if key in params) != 1:
            raise ValueError("Send exactly one of pet_id and pet_ids")
        return resources.Reservation.parse(self.request('post', 'reservations/', query=params))

    def update_reservation(self, *, resource_id: str, params: Dict[str, Any]) -> resources.Reservation:
        """Update a reservation. Changing `when_reservation_start`/`when_reservation_finish` runs the
        same availability check as the listing manager, rebuilds the order and fires
        `reservation.duration_changed` (and its webhook). A refused change raises ValidationError
        (HTTP 422) with the API's reasons in `errors`. So does a reservation whose every pet is inactive
        (deactivated); its dates are left unchanged.
        `pet_ids` (every pet the stay should carry: its own and the customer household's pets its accommodation
        takes) changes the stay's pets and rebuilds the order while the stay is awaiting review, confirmed or
        checked in and not yet invoiced, before any date change in the same request. With `pet_ids`,
        `override: True` goes past a missing evaluation or the daily dog or cat limit (owner/manager only) and
        missing vaccinations on a checked-in stay (recorded on the stay), and `acknowledged: True` acknowledges the
        breed policy of a breed being added that needs it. Pets that can't be changed raise ValidationError with
        `body['error']` `pets_not_changed`, `body['errors']` (hard refusals) and `body['issues']` (each `key`,
        `message` and `overridable`; key one of breed_not_accepted, breed_acknowledgement, evaluation, species_cap,
        vaccinations, vaccinations_warning). A caller who may not change the stay's pets raises ClientError
        (HTTP 403)."""
        if not resource_id:
            raise ValueError("ID cannot be blank")
        return resources.Reservation.parse(self.request('put', f"reservations/{resource_id}", query=params))

    def patch_reservation(self, *, resource_id: str, params: Dict[str, Any]) -> resources.Reservation:
        """Partially update a reservation. Changing `when_reservation_start`/`when_reservation_finish` runs the
        same availability check as the listing manager, rebuilds the order and fires
        `reservation.duration_changed` (and its webhook). A refused change raises ValidationError
        (HTTP 422) with the API's reasons in `errors`. So does a reservation whose every pet is inactive
        (deactivated); its dates are left unchanged.
        `pet_ids` (every pet the stay should carry: its own and the customer household's pets its accommodation
        takes) changes the stay's pets and rebuilds the order while the stay is awaiting review, confirmed or
        checked in and not yet invoiced, before any date change in the same request. With `pet_ids`,
        `override: True` goes past a missing evaluation or the daily dog or cat limit (owner/manager only) and
        missing vaccinations on a checked-in stay (recorded on the stay), and `acknowledged: True` acknowledges the
        breed policy of a breed being added that needs it. Pets that can't be changed raise ValidationError with
        `body['error']` `pets_not_changed`, `body['errors']` (hard refusals) and `body['issues']` (each `key`,
        `message` and `overridable`; key one of breed_not_accepted, breed_acknowledgement, evaluation, species_cap,
        vaccinations, vaccinations_warning). A caller who may not change the stay's pets raises ClientError
        (HTTP 403)."""
        if not resource_id:
            raise ValueError("ID cannot be blank")
        return resources.Reservation.parse(self.request('patch', f"reservations/{resource_id}", query=params))

    def update_reservation_unit_assignment(self, *, reservation_id: str, unit_assignment_id: str,
                                           accommodation_unit_id: Optional[str] = None
                                           ) -> resources.ReservationAccommodationAssignment:
        """Place one of a stay's `accommodation_assignments` in a physical unit (run or kennel) of its
        accommodation, or, with no `accommodation_unit_id`, take it out of its unit. Any team member of the
        stay's listing. Raises ResourceNotFoundError for a stay that isn't at the caller's listings, an assignment
        that isn't the stay's, or a unit that isn't an active unit of its accommodation, and ValidationError
        (HTTP 422, "The unit is taken by another stay on some of these nights") when another stay holds the unit
        on any of this stay's nights."""
        if not reservation_id or not unit_assignment_id:
            raise ValueError("ID cannot be blank")
        path = f"reservations/{reservation_id}/unit_assignments/{unit_assignment_id}"
        return resources.ReservationAccommodationAssignment.parse(
            self.request('patch', path, query={'accommodation_unit_id': accommodation_unit_id}))

    def cancel_reservation(self, *, resource_id: str, reason: str, mode: Optional[str] = None) -> resources.Reservation:
        """Cancel an awaiting_review or confirmed reservation on the listing's own behalf: a phone
        cancellation, or an off-platform booking with no customer login to cancel it themselves. `mode`
        apply_policy (the default) applies the listing's own cancellation policy, exactly as a customer
        self-cancelling would; `mode` full_refund (owner/manager only) overrides it and refunds any
        deposit paid in full, regardless of the cancellation window. Raises ValidationError (HTTP 422) if
        the cancellation itself is refused (e.g. an unrefunded payment blocks it), with the API's reasons
        in `errors`."""
        if not resource_id:
            raise ValueError("ID cannot be blank")
        if not reason:
            raise ValueError("Reason cannot be blank")
        params: Dict[str, Any] = {'reason': reason}
        if mode:
            params['mode'] = mode
        return resources.Reservation.parse(self.request('post', f"reservations/{resource_id}/cancel", query=params))
