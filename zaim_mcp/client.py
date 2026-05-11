"""Zaim API client using OAuth 1.0a."""
from __future__ import annotations

import os
from collections import defaultdict
from calendar import monthrange
from datetime import date
from typing import Any, Dict, List, Optional

import requests
from requests_oauthlib import OAuth1


API_BASE = "https://api.zaim.net/v2"
REQUEST_TOKEN_URL = f"{API_BASE}/auth/request"
ACCESS_TOKEN_URL = f"{API_BASE}/auth/access"
AUTHORIZE_URL = "https://auth.zaim.net/users/auth"


class ZaimError(RuntimeError):
    """Raised when the Zaim API returns an error response."""


class ZaimClient:
    def __init__(
        self,
        consumer_key: Optional[str] = None,
        consumer_secret: Optional[str] = None,
        access_token: Optional[str] = None,
        access_token_secret: Optional[str] = None,
    ) -> None:
        self.consumer_key = consumer_key or os.getenv("ZAIM_CONSUMER_KEY", "")
        self.consumer_secret = consumer_secret or os.getenv("ZAIM_CONSUMER_SECRET", "")
        self.access_token = access_token or os.getenv("ZAIM_ACCESS_TOKEN", "")
        self.access_token_secret = (
            access_token_secret or os.getenv("ZAIM_ACCESS_TOKEN_SECRET", "")
        )

        if not self.consumer_key or not self.consumer_secret:
            raise ZaimError(
                "ZAIM_CONSUMER_KEY / ZAIM_CONSUMER_SECRET are not set. "
                "Pass them via the MCP client's `env` block or your shell."
            )
        if not self.access_token or not self.access_token_secret:
            raise ZaimError(
                "ZAIM_ACCESS_TOKEN / ZAIM_ACCESS_TOKEN_SECRET are not set. "
                "Run `zaim-mcp-auth --oob` first to obtain them."
            )

        self._auth = OAuth1(
            self.consumer_key,
            client_secret=self.consumer_secret,
            resource_owner_key=self.access_token,
            resource_owner_secret=self.access_token_secret,
            signature_type="auth_header",
        )

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        url = f"{API_BASE}{path}"
        try:
            resp = requests.request(
                method=method,
                url=url,
                auth=self._auth,
                params=params,
                data=data,
                timeout=30,
            )
        except requests.RequestException as exc:
            raise ZaimError(f"Network error calling {url}: {exc}") from exc

        if resp.status_code >= 400:
            raise ZaimError(
                f"Zaim API {resp.status_code} on {method} {path}: {resp.text}"
            )
        try:
            return resp.json()
        except ValueError as exc:
            raise ZaimError(
                f"Non-JSON response from {path}: {resp.text[:200]}"
            ) from exc

    def verify(self) -> Dict[str, Any]:
        return self._request("GET", "/home/user/verify")

    def categories(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/home/category").get("categories", [])

    def genres(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/home/genre").get("genres", [])

    def accounts(self) -> List[Dict[str, Any]]:
        return self._request("GET", "/home/account").get("accounts", [])

    def money(
        self,
        mapping: Optional[int] = 1,
        category_id: Optional[int] = None,
        genre_id: Optional[int] = None,
        mode: Optional[str] = None,
        order: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        page: Optional[int] = None,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        params = {
            "mapping": mapping,
            "category_id": category_id,
            "genre_id": genre_id,
            "mode": mode,
            "order": order,
            "start_date": start_date,
            "end_date": end_date,
            "page": page,
            "limit": limit,
        }
        params = {k: v for k, v in params.items() if v is not None}
        return self._request("GET", "/home/money", params=params).get("money", [])

    def create_payment(
        self,
        category_id: int,
        genre_id: int,
        amount: int,
        from_account_id: Optional[int] = None,
        place: Optional[str] = None,
        comment: Optional[str] = None,
        name: Optional[str] = None,
        date_str: Optional[str] = None,
    ) -> Dict[str, Any]:
        data = {
            "mapping": 1,
            "category_id": category_id,
            "genre_id": genre_id,
            "amount": amount,
            "from_account_id": from_account_id,
            "place": place,
            "comment": comment,
            "name": name,
            "date": date_str or date.today().isoformat(),
        }
        data = {k: v for k, v in data.items() if v is not None}
        return self._request("POST", "/home/money/payment", data=data)

    def create_income(
        self,
        category_id: int,
        amount: int,
        to_account_id: Optional[int] = None,
        place: Optional[str] = None,
        comment: Optional[str] = None,
        date_str: Optional[str] = None,
    ) -> Dict[str, Any]:
        data = {
            "mapping": 1,
            "category_id": category_id,
            "amount": amount,
            "to_account_id": to_account_id,
            "place": place,
            "comment": comment,
            "date": date_str or date.today().isoformat(),
        }
        data = {k: v for k, v in data.items() if v is not None}
        return self._request("POST", "/home/money/income", data=data)

    def create_transfer(
        self,
        amount: int,
        from_account_id: int,
        to_account_id: int,
        comment: Optional[str] = None,
        date_str: Optional[str] = None,
    ) -> Dict[str, Any]:
        data = {
            "mapping": 1,
            "amount": amount,
            "from_account_id": from_account_id,
            "to_account_id": to_account_id,
            "comment": comment,
            "date": date_str or date.today().isoformat(),
        }
        data = {k: v for k, v in data.items() if v is not None}
        return self._request("POST", "/home/money/transfer", data=data)

    def delete_record(self, mode: str, record_id: int) -> Dict[str, Any]:
        if mode not in {"payment", "income", "transfer"}:
            raise ZaimError(f"Invalid mode: {mode}")
        return self._request("DELETE", f"/home/money/{mode}/{record_id}")

    def monthly_summary(
        self, year: int, month: int, group_by: str = "category"
    ) -> Dict[str, Any]:
        first = date(year, month, 1)
        last = date(year, month, monthrange(year, month)[1])
        records = self.money(
            start_date=first.isoformat(),
            end_date=last.isoformat(),
            limit=100,
        )
        return self._aggregate(records, group_by=group_by, period=f"{year}-{month:02d}")

    def yearly_summary(self, year: int, group_by: str = "category") -> Dict[str, Any]:
        first = date(year, 1, 1)
        last = date(year, 12, 31)
        records: List[Dict[str, Any]] = []
        page = 1
        while True:
            chunk = self.money(
                start_date=first.isoformat(),
                end_date=last.isoformat(),
                page=page,
                limit=100,
            )
            if not chunk:
                break
            records.extend(chunk)
            if len(chunk) < 100:
                break
            page += 1
            if page > 60:
                break
        return self._aggregate(records, group_by=group_by, period=str(year))

    @staticmethod
    def _aggregate(
        records: List[Dict[str, Any]], group_by: str, period: str
    ) -> Dict[str, Any]:
        valid_keys = {"category", "genre", "account", "mode"}
        if group_by not in valid_keys:
            raise ZaimError(f"group_by must be one of {valid_keys}")
        key_map = {
            "category": "category_id",
            "genre": "genre_id",
            "account": "from_account_id",
            "mode": "mode",
        }
        key = key_map[group_by]

        totals: Dict[Any, Dict[str, int]] = defaultdict(
            lambda: {"income": 0, "payment": 0, "count": 0}
        )
        for r in records:
            mode = r.get("mode")
            amount = int(r.get("amount", 0) or 0)
            bucket = totals[r.get(key, "unknown")]
            bucket["count"] += 1
            if mode == "income":
                bucket["income"] += amount
            elif mode == "payment":
                bucket["payment"] += amount

        total_income = sum(v["income"] for v in totals.values())
        total_payment = sum(v["payment"] for v in totals.values())
        return {
            "period": period,
            "group_by": group_by,
            "total_income": total_income,
            "total_payment": total_payment,
            "net": total_income - total_payment,
            "record_count": sum(v["count"] for v in totals.values()),
            "buckets": [
                {"key": k, **v} for k, v in sorted(
                    totals.items(),
                    key=lambda kv: kv[1]["payment"] + kv[1]["income"],
                    reverse=True,
                )
            ],
        }
