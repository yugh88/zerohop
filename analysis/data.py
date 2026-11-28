"""The case-study table, verbatim. Single source of truth for every calculation."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Category:
    key: str
    name: str
    weekly_volume: int
    misroute_pct: float  # % of tickets filed under this category that were routed incorrectly
    avg_resolution_h: float
    repeat_contact_pct: float
    privileged: str  # "No" | "Yes" | "Depends"

    @property
    def misroutes(self) -> float:
        return self.weekly_volume * self.misroute_pct / 100

    @property
    def ticket_hours(self) -> float:
        return self.weekly_volume * self.avg_resolution_h

    @property
    def repeats(self) -> float:
        return self.weekly_volume * self.repeat_contact_pct / 100

    def hours_above(self, target_h: float) -> float:
        return self.weekly_volume * max(0.0, self.avg_resolution_h - target_h)


CATEGORIES: list[Category] = [
    Category("password_reset", "Password reset", 2200, 8, 5, 6, "No"),
    Category("vpn_access", "VPN access", 1600, 32, 20, 18, "Yes"),
    Category("laptop_performance", "Laptop performance", 1400, 24, 22, 21, "No"),
    Category("software_installation", "Software installation", 1200, 28, 18, 14, "Yes"),
    Category("travel_expense", "Travel expense", 1800, 18, 16, 12, "No"),
    Category("finance_system_access", "Finance system access", 600, 35, 30, 20, "Yes"),
    Category("email_issue", "Email issue", 1300, 12, 10, 9, "No"),
    Category("other_unclear", "Other / unclear", 1900, 46, 26, 28, "Depends"),
]

BY_KEY = {c.key: c for c in CATEGORIES}
TARGET_RESOLUTION_H = 10.0
STATED_BASELINE_H = 18.0
