from typing import Optional
from .. import resources

class CustomerBalancesDSL:
    """What a customer owes one of the caller's listings, aged by due date, and their payment terms there. The
    customer is found among the listing's own or its group's customers; a listing that isn't the caller's, or a
    customer that isn't one of its customers, raises ResourceNotFoundError."""

    def get_customer_balance(self, *, customer_id: str, listing_id: str) -> resources.CustomerBalance:
        """Any team member of the listing (a permission group denying Invoices raises ClientError, HTTP 403).
        All amounts are cents of the listing's currency."""
        if not customer_id:
            raise ValueError("ID cannot be blank")
        if not listing_id:
            raise ValueError("Listing ID cannot be blank")
        path = f"customers/{customer_id}/balance"
        return resources.CustomerBalance.parse(self.request('get', path, query={'listing_id': listing_id}))

    def update_customer_payment_terms(self, *, customer_id: str, listing_id: str,
                                      days: Optional[int] = None) -> resources.CustomerBalance:
        """Sets the customer's own payment terms at the listing (`days`: 0 for due on receipt, the day after the
        stay, or 7, 14 or 30), or, with `days` None, puts them back on the listing's own. Applies to invoices
        raised from then on. Owner/manager of the listing only (else ClientError, HTTP 403); any other `days` is
        refused (HTTP 400). Returns the balance with the terms now in force."""
        if not customer_id:
            raise ValueError("ID cannot be blank")
        if not listing_id:
            raise ValueError("Listing ID cannot be blank")
        params = {'listing_id': listing_id}
        if days is not None:
            params['days'] = days
        path = f"customers/{customer_id}/payment_terms"
        return resources.CustomerBalance.parse(self.request('put', path, query=params))
