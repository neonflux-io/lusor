"""Starter solution for the StayBook mobile-agent debugging challenge.

This file intentionally contains four bugs so check.py fails out of the box.
Copy this file to challenges/submissions/<your-github-handle>/solution.py
and fix all four bugs without changing harness.py or fixtures/screens.json.
"""

import re


def _parse_first_dollar_amount(screen):
    for el in screen["elements"]:
        match = re.search(r"\$(\d+)", el["text"])
        if match:
            return int(match.group(1))
    return 0


def book_stay(device):
    screen = device.snapshot()

    # TODO (Bug 2): On seq 1, a StayBook Plus promo modal intercepts taps until
    # "Not now" is tapped. This starter ignores the modal and taps directly.
    filter_chip = next(el for el in screen["elements"] if el["text"] == "Free cancellation")
    cached_hotel = next(el for el in screen["elements"] if el["text"] == "Harborview Hotel")

    device.tap({"ref": filter_chip["ref"], "seq": screen["seq"]})

    # TODO (Bug 3): Tapping the filter chip advances seq and shifts element refs.
    # Reusing cached_hotel["ref"] with the old seq raises StaleRefError. Catch
    # StaleRefError (or read the fresh screen) and re-resolve without restarting.
    device.tap({"ref": cached_hotel["ref"], "seq": screen["seq"]})

    # TODO (Bug 4): There are two "Book" buttons on seq 4. Index 0 is sold out
    # (disabled) and index 1 is available (enabled). Select the available room.
    rooms_screen = device.snapshot()
    first_book = next((el for el in rooms_screen["elements"] if el["text"] == "Book"), None)
    if first_book is not None:
        device.tap({"ref": first_book["ref"], "seq": rooms_screen["seq"]})

    # TODO (Bug 1): Parse the 3-night room subtotal and taxes (not the crossed-out
    # promo price or nightly rate) and return the confirmed booking summary.
    checkout_screen = device.snapshot()
    wrong_total = _parse_first_dollar_amount(checkout_screen)
    device.tap({"text": "Confirm booking"})

    confirmed_screen = device.snapshot()
    code_el = next(
        (el for el in confirmed_screen["elements"] if el["res"] == "com.staybook.app:id/confirm_code"),
        None,
    )
    code_match = re.search(r"#([A-Z0-9-]+)", code_el["text"]) if code_el else None

    return {
        "hotel": "Harborview Hotel",
        "room": "Deluxe King",
        "nights": 3,
        "room_subtotal_usd": wrong_total,
        "taxes_usd": 0,
        "total_usd": wrong_total,
        "confirmation_code": code_match.group(1) if code_match else "",
    }
