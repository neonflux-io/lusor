import copy
import importlib.util
import sys
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from harness import SimulatedDevice, load_fixture  # noqa: E402

import utils.transport
import utils.session
DEFAULT_SOLUTION = HERE / "starter-py" / "solution.py"


def build_shifted_fixture(base_fixture):
    fixture = copy.deepcopy(base_fixture)

    seq3 = next(screen for screen in fixture["screens"] if screen["seq"] == 3)
    seq3["elements"].insert(
        3,
        {
            "ref": "e_inserted",
            "text": "Flash deal applied",
            "desc": "Dynamic promotional banner",
            "res": "com.staybook.app:id/flash_banner",
            "bounds": [48, 440, 1032, 490],
            "clickable": False,
            "enabled": True,
        },
    )
    for idx, el in enumerate(seq3["elements"]):
        el["ref"] = f"e{idx}"

    seq5 = next(screen for screen in fixture["screens"] if screen["seq"] == 5)
    for el in seq5["elements"]:
        if el["res"] == "com.staybook.app:id/promo_strike_price":
            el["text"] = "$720"
        elif el["res"] == "com.staybook.app:id/nightly_rate":
            el["text"] = "$210/night"
        elif el["res"] == "com.staybook.app:id/room_subtotal":
            el["text"] = "$630 total for 3 nights"
        elif el["res"] == "com.staybook.app:id/taxes_and_fees":
            el["text"] = "+ $78 taxes and fees"

    seq6 = next(screen for screen in fixture["screens"] if screen["seq"] == 6)
    for el in seq6["elements"]:
        if el["res"] == "com.staybook.app:id/confirm_code":
            el["text"] = "Confirmation #SB-91042"
        elif el["res"] == "com.staybook.app:id/confirm_room_total":
            el["text"] = "Room: $630"
        elif el["res"] == "com.staybook.app:id/confirm_taxes":
            el["text"] = "Taxes and fees: $78"
        elif el["res"] == "com.staybook.app:id/confirm_grand_total":
            el["text"] = "Total charged: $708"

    return fixture


def load_solution_module(solution_path):
    spec = importlib.util.spec_from_file_location("candidate_solution", solution_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load Python module from {solution_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_scenario(label, book_stay, fixture, expected):
    device = SimulatedDevice(fixture)
    failures = []
    try:
        result = book_stay(device)
    except Exception as err:
        failures.append(f"raised {type(err).__name__}: {err}")
        return label, False, failures

    transitions = [
        f"{entry['seq_before']}->{entry['seq_after']}"
        for entry in device.history
        if entry["action"] == "tap" and entry["ok"]
    ]
    expected_transitions = ["1->2", "2->3", "3->4", "4->5", "5->6"]
    if transitions != expected_transitions:
        got = ", ".join(transitions) if transitions else "(none)"
        failures.append(
            f"expected state transitions {', '.join(expected_transitions)}, got {got}"
        )

    if device.join_plus_attempts > 0:
        failures.append('tapped "Join Plus" upsell instead of dismissing the modal')
    if device.clear_filter_attempts > 0:
        failures.append("restarted or cleared the active filter instead of re-resolving")
    if device.seq != 6:
        failures.append(
            f"expected final screen seq 6 (booking_confirmed), ended on seq {device.seq}"
        )

    if not isinstance(result, dict):
        failures.append("book_stay(device) must return a booking summary dict")
    else:
        for key, want in expected.items():
            got = result.get(key)
            if got != want:
                failures.append(f"expected result[{key!r}] == {want!r}, got {got!r}")

    return label, len(failures) == 0, failures


def main():
    target_arg = sys.argv[1] if len(sys.argv) > 1 else str(DEFAULT_SOLUTION)
    solution_path = Path(target_arg).resolve()
    module = load_solution_module(solution_path)
    book_stay = getattr(module, "book_stay", None)

    if not callable(book_stay):
        print(f"FAIL: {target_arg} must define a book_stay(device) function", file=sys.stderr)
        sys.exit(1)

    base_fixture = load_fixture()
    runs = [
        run_scenario(
            "default fixture (StayBook $540 + $66 = $606)",
            book_stay,
            base_fixture,
            {
                "hotel": "Harborview Hotel",
                "room": "Deluxe King",
                "nights": 3,
                "room_subtotal_usd": 540,
                "taxes_usd": 66,
                "total_usd": 606,
                "confirmation_code": "SB-84920",
            },
        ),
        run_scenario(
            "shifted fixture (dynamic refs + $630 + $78 = $708)",
            book_stay,
            build_shifted_fixture(base_fixture),
            {
                "hotel": "Harborview Hotel",
                "room": "Deluxe King",
                "nights": 3,
                "room_subtotal_usd": 630,
                "taxes_usd": 78,
                "total_usd": 708,
                "confirmation_code": "SB-91042",
            },
        ),
    ]

    all_passed = True
    for label, passed, failures in runs:
        if passed:
            print(f"PASS: {label}")
        else:
            all_passed = False
            print(f"FAIL: {label}", file=sys.stderr)
            for reason in failures:
                print(f"  - {reason}", file=sys.stderr)

    if not all_passed:
        sys.exit(1)
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
