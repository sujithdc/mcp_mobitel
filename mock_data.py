"""Dummy data used when DB_BACKEND=mock (demo/testing without Informix).

All numbers, names and accounts below are fictional.
"""
from __future__ import annotations

from typing import Any

SUBSCRIBERS: dict[str, dict[str, Any]] = {
    "0771234567": {
        "info": {"msisdn": "0771234567", "account_no": "ACC-100001", "connection_type": "PREPAID",
                 "status": "ACTIVE", "activated_on": "2021-03-14T09:20:00"},
        "balance": {"msisdn": "0771234567", "current_balance": 245.75, "currency": "LKR",
                    "balance_expiry": "2027-01-15T23:59:59", "last_updated": "2026-12-17T18:40:12"},
        "packages": [
            {"package_code": "D30", "package_name": "Data 30GB Monthly", "activated_on": "2026-12-01T10:02:00",
             "expires_on": "2026-12-31T23:59:59", "remaining_data_mb": 18432,
             "remaining_voice_min": None, "remaining_sms": None},
            {"package_code": "V100", "package_name": "Any Net 100 Min", "activated_on": "2026-12-10T08:15:00",
             "expires_on": "2027-01-09T23:59:59", "remaining_data_mb": None,
             "remaining_voice_min": 62, "remaining_sms": None},
        ],
        "recharges": [
            {"recharge_date": "2026-12-15T19:05:33", "amount": 500.0, "channel": "APP", "reference_no": "RC88213"},
            {"recharge_date": "2026-12-01T09:58:10", "amount": 1500.0, "channel": "RETAIL", "reference_no": "RC87011"},
            {"recharge_date": "2026-11-18T21:12:47", "amount": 200.0, "channel": "USSD", "reference_no": "RC85540"},
        ],
    },
    "0719876543": {
        "info": {"msisdn": "0719876543", "account_no": "ACC-200045", "connection_type": "POSTPAID",
                 "status": "ACTIVE", "activated_on": "2018-07-02T14:00:00"},
        "balance": {"msisdn": "0719876543", "current_balance": 0.0, "currency": "LKR",
                    "balance_expiry": None, "last_updated": "2026-12-17T07:00:00"},
        "packages": [
            {"package_code": "PP2490", "package_name": "Postpaid Unlimited 2490", "activated_on": "2025-01-01T00:00:00",
             "expires_on": None, "remaining_data_mb": 51200, "remaining_voice_min": 1200, "remaining_sms": 500},
        ],
        "recharges": [],
    },
    "0765550123": {
        "info": {"msisdn": "0765550123", "account_no": "ACC-100078", "connection_type": "PREPAID",
                 "status": "SUSPENDED", "activated_on": "2023-11-20T11:45:00"},
        "balance": {"msisdn": "0765550123", "current_balance": 3.2, "currency": "LKR",
                    "balance_expiry": "2026-12-20T23:59:59", "last_updated": "2026-12-12T16:22:09"},
        "packages": [],
        "recharges": [
            {"recharge_date": "2026-10-02T12:30:00", "amount": 100.0, "channel": "RETAIL", "reference_no": "RC79002"},
        ],
    },
}

ACCOUNTS: dict[str, dict[str, Any]] = {
    "ACC-100001": {"account_no": "ACC-100001", "account_name": "Nimal Perera", "outstanding_amount": 0.0,
                   "credit_limit": 0.0, "last_bill_date": None, "due_date": None, "account_status": "ACTIVE"},
    "ACC-200045": {"account_no": "ACC-200045", "account_name": "Lanka Traders (Pvt) Ltd", "outstanding_amount": 7845.5,
                   "credit_limit": 25000.0, "last_bill_date": "2026-12-01", "due_date": "2026-12-21",
                   "account_status": "ACTIVE"},
    "ACC-100078": {"account_no": "ACC-100078", "account_name": "Kamala Silva", "outstanding_amount": 1250.0,
                   "credit_limit": 0.0, "last_bill_date": "2026-11-01", "due_date": "2026-11-21",
                   "account_status": "OVERDUE"},
}


def run_mock(name: str, key: str) -> Any:
    if name == "get_acc_balance":
        return ACCOUNTS.get(key)
    sub = SUBSCRIBERS.get(key)
    if name == "get_current_balance":
        return sub["balance"] if sub else None
    if name == "get_subscriber_info":
        return sub["info"] if sub else None
    if name == "get_active_pkg":
        return sub["packages"] if sub else []
    if name == "get_last_recharges":
        return sub["recharges"][:10] if sub else []
    raise KeyError(f"No mock data for query '{name}'")
