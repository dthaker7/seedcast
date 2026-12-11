"""Plaid SANDBOX client. Never route requests to production environments."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "https://sandbox.plaid.com"


class PlaidSandboxError(Exception):
    pass


def configured():
    return (
        os.getenv("PLAID_SANDBOX_ENABLED", "").lower() == "true"
        and bool(os.getenv("PLAID_CLIENT_ID"))
        and bool(os.getenv("PLAID_SANDBOX_SECRET"))
        and bool(os.getenv("PLAID_TOKEN_ENCRYPTION_KEY"))
        and os.getenv("PLAID_ENV", "sandbox").lower() == "sandbox"
    )


def request(endpoint, payload):
    if not configured():
        raise PlaidSandboxError("Plaid Sandbox has not been configured.")
    if endpoint not in (
        "/link/token/create", "/item/public_token/exchange",
        "/transactions/sync", "/item/remove",
    ):
        raise PlaidSandboxError("Unsupported sandbox operation.")
    body = {"client_id": os.environ["PLAID_CLIENT_ID"],
            "secret": os.environ["PLAID_SANDBOX_SECRET"], **payload}
    data = json.dumps(body).encode("utf-8")
    req = Request(BASE + endpoint, data=data,
                  headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(req, timeout=12) as response:
            return json.load(response)
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        # Avoid logging provider response bodies, secrets, or credentials.
        raise PlaidSandboxError("Sandbox request failed; check server configuration and Plaid dashboard.") from exc


def create_link_token(user_id):
    result = request("/link/token/create", {
        "user": {"client_user_id": str(user_id)},
        "client_name": "Seedcast Sandbox Demo",
        "products": ["transactions"],
        "country_codes": ["US"],
        "language": "en",
        "transactions": {"days_requested": 90},
    })
    return result["link_token"]


def exchange_public_token(public_token):
    return request("/item/public_token/exchange", {"public_token": public_token})


def transaction_updates(access_token, cursor):
    """Gather a bounded full sync batch before any local mutation."""
    added, modified, removed = [], [], []
    next_cursor = cursor or ""
    for _ in range(20):
        result = request("/transactions/sync", {
            "access_token": access_token, "cursor": next_cursor, "count": 500
        })
        added.extend(result.get("added", []))
        modified.extend(result.get("modified", []))
        removed.extend(result.get("removed", []))
        next_cursor = result["next_cursor"]
        if not result.get("has_more", False):
            return added, modified, removed, next_cursor
    raise PlaidSandboxError("Sandbox returned too many pages; no local changes were saved.")


def remove_item(access_token):
    return request("/item/remove", {"access_token": access_token})
