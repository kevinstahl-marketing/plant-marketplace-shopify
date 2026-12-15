"""Shared Shopify Admin GraphQL transport."""

import json
import os
import re
import time

from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class ShopifyAdminError(RuntimeError):
    pass


class ShopifyAdmin:
    def __init__(self, store=None, version="2026-07"):
        self.store = (
            store or os.environ.get("SHOPIFY_FLAG_STORE", "")
        ).strip()

        self.version = version

        if not re.fullmatch(
            r"[a-zA-Z0-9-]+\.myshopify\.com",
            self.store,
        ):
            raise ShopifyAdminError("Invalid store domain")

        self.client_id = os.environ.get(
            "SHOPIFY_CLIENT_ID", ""
        ).strip()

        self.client_secret = os.environ.get(
            "SHOPIFY_CLIENT_SECRET", ""
        ).strip()

        self._token = None
        self._expires_at = 0

    def _redact(self, message):
        for value in (
            self.client_id,
            self.client_secret,
            self._token,
        ):
            if value:
                message = message.replace(value, "[REDACTED]")
        return message

    def _request(self, url, body, headers):
        request = Request(
            url,
            data=body,
            headers=headers,
            method="POST",
        )

        try:
            with urlopen(request, timeout=60) as response:
                return json.loads(response.read())

        except HTTPError as exc:
            detail = exc.read().decode(errors="replace")

            raise ShopifyAdminError(
                self._redact(
                    f"HTTP {exc.code}: {detail}"
                )
            ) from None

        except URLError as exc:
            raise ShopifyAdminError(
                f"Connection failed: {exc.reason}"
            ) from None

        except ValueError:
            raise ShopifyAdminError(
                "Invalid JSON response"
            ) from None

    def access_token(self):
        if self._token and time.time() < self._expires_at:
            return self._token

        if not self.client_id or not self.client_secret:
            raise ShopifyAdminError(
                "Shopify credentials are missing"
            )

        payload = self._request(
            f"https://{self.store}/admin/oauth/access_token",
            urlencode({
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            }).encode(),
            {
                "Content-Type":
                    "application/x-www-form-urlencoded",
                "Accept": "application/json",
            },
        )

        if not payload.get("access_token"):
            raise ShopifyAdminError(
                "No access token returned"
            )

        self._token = payload["access_token"]

        self._expires_at = (
            time.time()
            + int(payload.get("expires_in", 86400))
            - 300
        )

        return self._token

    def graphql(self, query, variables=None):
        for attempt in range(5):
            payload = self._request(
                f"https://{self.store}/admin/api/"
                f"{self.version}/graphql.json",
                json.dumps({
                    "query": query,
                    "variables": variables or {},
                }).encode(),
                {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "X-Shopify-Access-Token":
                        self.access_token(),
                },
            )

            errors = payload.get("errors", [])

            if errors:
                throttled = all(
                    error.get("extensions", {}).get("code")
                    == "THROTTLED"
                    for error in errors
                )

                if throttled and attempt < 4:
                    time.sleep(2 ** attempt)
                    continue

                raise ShopifyAdminError(
                    self._redact(
                        json.dumps(errors, indent=2)
                    )
                )

            if "data" not in payload:
                raise ShopifyAdminError(
                    "Unexpected GraphQL response"
                )

            return payload["data"]

        raise ShopifyAdminError("Retry limit exceeded")
