"""Zaim MCP server (FastMCP).

Exposes the Zaim household-account API as MCP tools so it can be used from
Claude Desktop, Cursor, or any other MCP-compatible client.

Tools:
    verify, list_categories, list_genres, list_accounts,
    list_transactions, create_payment, create_income, create_transfer,
    delete_record, monthly_summary, yearly_summary
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP

from .client import ZaimClient, ZaimError


mcp = FastMCP("zaim")


def _client() -> ZaimClient:
    try:
        return ZaimClient()
    except ZaimError as exc:
        raise RuntimeError(str(exc)) from exc


@mcp.tool()
def verify() -> Dict[str, Any]:
    """Verify Zaim credentials by calling /home/user/verify.

    Returns the authenticated Zaim user object on success.
    """
    return _client().verify()


@mcp.tool()
def list_categories() -> List[Dict[str, Any]]:
    """List all Zaim categories (id / name / mode / parent_category_id).

    Call this once per session so the assistant can map natural-language
    categories to their numeric IDs.
    """
    return _client().categories()


@mcp.tool()
def list_genres() -> List[Dict[str, Any]]:
    """List all Zaim genres (sub-categories) for payment records."""
    return _client().genres()


@mcp.tool()
def list_accounts() -> List[Dict[str, Any]]:
    """List all Zaim accounts (cash, bank, e-money, etc)."""
    return _client().accounts()


@mcp.tool()
def list_transactions(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    mode: Optional[str] = None,
    category_id: Optional[int] = None,
    genre_id: Optional[int] = None,
    page: Optional[int] = None,
    limit: Optional[int] = 50,
    order: Optional[str] = "date",
) -> List[Dict[str, Any]]:
    """List money records.

    Args:
        start_date: ISO date (YYYY-MM-DD), inclusive.
        end_date:   ISO date (YYYY-MM-DD), inclusive.
        mode:       'payment' / 'income' / 'transfer'. Optional.
        category_id / genre_id: Filter by master.
        page:  1-indexed page (default 1).
        limit: Records per page (max 100, default 50).
        order: 'date' or 'id'.
    """
    return _client().money(
        start_date=start_date,
        end_date=end_date,
        mode=mode,
        category_id=category_id,
        genre_id=genre_id,
        page=page,
        limit=limit,
        order=order,
    )


@mcp.tool()
def create_payment(
    category_id: int,
    genre_id: int,
    amount: int,
    from_account_id: Optional[int] = None,
    place: Optional[str] = None,
    comment: Optional[str] = None,
    name: Optional[str] = None,
    date_str: Optional[str] = None,
) -> Dict[str, Any]:
    """Create a payment (expense) record.

    Args:
        category_id / genre_id: Master IDs (use list_categories / list_genres first).
        amount: Yen, integer.
        from_account_id: Optional account to debit.
        place / comment / name: Optional metadata.
        date_str: ISO date (YYYY-MM-DD). Defaults to today.
    """
    return _client().create_payment(
        category_id=category_id,
        genre_id=genre_id,
        amount=amount,
        from_account_id=from_account_id,
        place=place,
        comment=comment,
        name=name,
        date_str=date_str,
    )


@mcp.tool()
def create_income(
    category_id: int,
    amount: int,
    to_account_id: Optional[int] = None,
    place: Optional[str] = None,
    comment: Optional[str] = None,
    date_str: Optional[str] = None,
) -> Dict[str, Any]:
    """Create an income record."""
    return _client().create_income(
        category_id=category_id,
        amount=amount,
        to_account_id=to_account_id,
        place=place,
        comment=comment,
        date_str=date_str,
    )


@mcp.tool()
def create_transfer(
    amount: int,
    from_account_id: int,
    to_account_id: int,
    comment: Optional[str] = None,
    date_str: Optional[str] = None,
) -> Dict[str, Any]:
    """Create a transfer record between two accounts."""
    return _client().create_transfer(
        amount=amount,
        from_account_id=from_account_id,
        to_account_id=to_account_id,
        comment=comment,
        date_str=date_str,
    )


@mcp.tool()
def delete_record(mode: str, record_id: int) -> Dict[str, Any]:
    """Delete a money record.

    Args:
        mode: 'payment' / 'income' / 'transfer'.
        record_id: The Zaim record id to delete.
    """
    return _client().delete_record(mode=mode, record_id=record_id)


@mcp.tool()
def monthly_summary(
    year: Optional[int] = None,
    month: Optional[int] = None,
    group_by: str = "category",
) -> Dict[str, Any]:
    """Aggregate income / payment for a single month.

    Args:
        year / month: Defaults to the current month if omitted.
        group_by: 'category' | 'genre' | 'account' | 'mode'.
    """
    today = date.today()
    return _client().monthly_summary(
        year=year or today.year,
        month=month or today.month,
        group_by=group_by,
    )


@mcp.tool()
def yearly_summary(
    year: Optional[int] = None,
    group_by: str = "category",
) -> Dict[str, Any]:
    """Aggregate income / payment for a single year (paginated internally).

    Args:
        year: Defaults to the current year.
        group_by: 'category' | 'genre' | 'account' | 'mode'.
    """
    return _client().yearly_summary(
        year=year or date.today().year,
        group_by=group_by,
    )


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
