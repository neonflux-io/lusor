import copy
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_FIXTURE_PATH = HERE / "fixtures" / "screens.json"


class StaleRefError(Exception):
    def __init__(self, ref, expected_seq, current_seq, screen, reason=None):
        if reason is not None:
            detail = reason
        elif expected_seq is not None and expected_seq != current_seq:
            detail = (
                f'snapshot ref "{ref}" belongs to snapshot seq {expected_seq}, '
                f"but current snapshot seq is {current_seq}"
            )
        else:
            detail = f'snapshot ref "{ref}" is not valid on current snapshot seq {current_seq}'
        super().__init__(
            f"StaleRefError: {detail}; re-resolve against err.screen and retry"
        )
        self.code = "stale_ref"
        self.ref = ref
        self.expected_seq = expected_seq
        self.current_seq = current_seq
        self.screen = screen


def load_fixture(fixture_path=DEFAULT_FIXTURE_PATH):
    return json.loads(Path(fixture_path).read_text(encoding="utf-8"))


class SimulatedDevice:
    def __init__(self, fixture=None):
        self._fixture = copy.deepcopy(fixture if fixture is not None else load_fixture())
        self._screens_by_seq = {
            screen["seq"]: screen for screen in self._fixture["screens"]
        }
        self.seq = 1
        self._last_read_seq = None
        self._snapshot_valid = False
        self.history = []
        self.stale_error_count = 0
        self.intercepted_count = 0
        self.sold_out_attempts = 0
        self.join_plus_attempts = 0
        self.clear_filter_attempts = 0

    def _current_raw_screen(self):
        if self.seq not in self._screens_by_seq:
            raise RuntimeError(f"SimulatedDevice: missing screen for seq {self.seq}")
        return self._screens_by_seq[self.seq]

    def _clone_current_screen(self):
        raw = self._current_raw_screen()
        return {
            "seq": raw["seq"],
            "name": raw["name"],
            "app": self._fixture["app"],
            "width": self._fixture["device"]["width"],
            "height": self._fixture["device"]["height"],
            "elements": copy.deepcopy(raw["elements"]),
        }

    def snapshot(self):
        screen = self._clone_current_screen()
        self._last_read_seq = self.seq
        self._snapshot_valid = True
        self.history.append(
            {
                "action": "snapshot",
                "seq_before": self.seq,
                "seq_after": self.seq,
                "ok": True,
            }
        )
        return screen

    def tap(self, target):
        if not isinstance(target, dict):
            raise TypeError("tap(target) requires a dict target")

        seq_before = self.seq
        raw = self._current_raw_screen()
        el = None

        if "ref" in target and target["ref"] is not None:
            if "index" in target and target["index"] is not None:
                raise TypeError("snapshot ref targets do not support index")
            ref = target["ref"]
            if not isinstance(ref, str) or not ref:
                raise TypeError("snapshot ref must be a non-empty string")

            target_seq = target.get("seq")
            expected_seq = target_seq if target_seq is not None else self._last_read_seq
            seq_mismatch = (
                (target_seq is not None and target_seq != self.seq)
                or not self._snapshot_valid
                or self._last_read_seq != self.seq
            )
            if seq_mismatch:
                fresh = self._clone_current_screen()
                self._last_read_seq = self.seq
                self._snapshot_valid = True
                self.stale_error_count += 1
                self.history.append(
                    {
                        "action": "tap",
                        "seq_before": seq_before,
                        "seq_after": self.seq,
                        "target": copy.deepcopy(target),
                        "ok": False,
                        "error": "stale_ref",
                    }
                )
                raise StaleRefError(
                    ref=ref,
                    expected_seq=expected_seq,
                    current_seq=self.seq,
                    screen=fresh,
                )

            el = next((item for item in raw["elements"] if item["ref"] == ref), None)
            if el is None:
                fresh = self._clone_current_screen()
                self._last_read_seq = self.seq
                self._snapshot_valid = True
                self.stale_error_count += 1
                self.history.append(
                    {
                        "action": "tap",
                        "seq_before": seq_before,
                        "seq_after": self.seq,
                        "target": copy.deepcopy(target),
                        "ok": False,
                        "error": "stale_ref",
                    }
                )
                raise StaleRefError(
                    ref=ref,
                    expected_seq=expected_seq,
                    current_seq=self.seq,
                    screen=fresh,
                    reason=f'snapshot ref "{ref}" does not exist on snapshot seq {self.seq}',
                )
        else:
            has_selector = any(
                target.get(field) is not None for field in ("text", "desc", "res")
            )
            if not has_selector:
                raise TypeError(
                    "tap(target) requires {ref, seq?} or a selector ({text, desc, or res, index?})"
                )

            matches = []
            for item in raw["elements"]:
                if target.get("text") is not None and item["text"] != target["text"]:
                    continue
                if target.get("desc") is not None and item["desc"] != target["desc"]:
                    continue
                if target.get("res") is not None and item["res"] != target["res"]:
                    continue
                matches.append(item)

            if not matches:
                return self._fail_tap(seq_before, target, None, "No element matched selector")

            if len(matches) > 1 and target.get("index") is None:
                return self._fail_tap(
                    seq_before,
                    target,
                    None,
                    f"Ambiguous selector matched {len(matches)} elements; pass a 0-based index or a specific ref",
                )

            idx = target.get("index", 0)
            if not isinstance(idx, int) or isinstance(idx, bool) or idx < 0 or idx >= len(matches):
                return self._fail_tap(
                    seq_before,
                    target,
                    None,
                    f"Selector index {idx} is out of range for {len(matches)} match(es)",
                )
            el = matches[idx]

        if raw.get("modalOpen"):
            if el["res"] == "com.staybook.app:id/promo_dismiss":
                return self._advance(seq_before, 2, target, el["ref"])
            if el["res"] == "com.staybook.app:id/promo_accept":
                self.join_plus_attempts += 1
                self.intercepted_count += 1
                return self._fail_tap(
                    seq_before,
                    target,
                    el["ref"],
                    'Tapped "Join Plus" upsell instead of dismissing with "Not now"',
                    intercepted=True,
                )
            self.intercepted_count += 1
            return self._fail_tap(
                seq_before,
                target,
                el["ref"],
                'Promo modal sheet intercepted tap; dismiss it by tapping "Not now"',
                intercepted=True,
            )

        if not el["enabled"]:
            if el["res"] == "com.staybook.app:id/btn_book":
                self.sold_out_attempts += 1
            return self._fail_tap(
                seq_before,
                target,
                el["ref"],
                f'Element "{el["text"]}" ({el["ref"]}) is disabled ({el["desc"]})',
            )

        if not el["clickable"]:
            return self._fail_tap(
                seq_before,
                target,
                el["ref"],
                f'Element "{el["text"]}" ({el["ref"]}) is not clickable',
            )

        if self.seq == 2:
            if el["res"] == "com.staybook.app:id/chip_free_cancel":
                return self._advance(seq_before, 3, target, el["ref"])
            return self._fail_tap(
                seq_before,
                target,
                el["ref"],
                'Apply the "Free cancellation" filter before selecting a hotel',
            )

        if self.seq == 3:
            if (
                el["res"] == "com.staybook.app:id/hotel_card_title"
                and el["text"] == "Harborview Hotel"
            ):
                return self._advance(seq_before, 4, target, el["ref"])
            if el["res"] in (
                "com.staybook.app:id/chip_clear_filters",
                "com.staybook.app:id/chip_free_cancel",
            ):
                self.clear_filter_attempts += 1
                return self._fail_tap(
                    seq_before,
                    target,
                    el["ref"],
                    "Do not clear or restart the active filter",
                )
            return self._fail_tap(
                seq_before,
                target,
                el["ref"],
                f'Unexpected target "{el["text"]}" ({el["ref"]}) on filtered search screen',
            )

        if self.seq == 4:
            if el["res"] == "com.staybook.app:id/btn_book":
                return self._advance(seq_before, 5, target, el["ref"])
            return self._fail_tap(
                seq_before,
                target,
                el["ref"],
                'Tap the enabled "Book" button on hotel rooms screen',
            )

        if self.seq == 5:
            if el["res"] == "com.staybook.app:id/btn_confirm":
                return self._advance(seq_before, 6, target, el["ref"])
            return self._fail_tap(
                seq_before,
                target,
                el["ref"],
                'Tap "Confirm booking" to complete the reservation',
            )

        return self._fail_tap(
            seq_before,
            target,
            el["ref"],
            "Booking is already confirmed on seq 6",
        )

    def _advance(self, seq_before, next_seq, target, resolved_ref):
        self.seq = next_seq
        self._snapshot_valid = False
        self.history.append(
            {
                "action": "tap",
                "seq_before": seq_before,
                "seq_after": next_seq,
                "target": copy.deepcopy(target),
                "resolved_ref": resolved_ref,
                "ok": True,
            }
        )
        return {
            "ok": True,
            "seq": next_seq,
            "ref": resolved_ref,
        }

    def _fail_tap(self, seq_before, target, resolved_ref, reason, intercepted=False):
        self.history.append(
            {
                "action": "tap",
                "seq_before": seq_before,
                "seq_after": self.seq,
                "target": copy.deepcopy(target),
                "resolved_ref": resolved_ref,
                "ok": False,
                "intercepted": intercepted,
                "reason": reason,
            }
        )
        return {
            "ok": False,
            "seq": self.seq,
            "ref": resolved_ref,
            "intercepted": intercepted,
            "reason": reason,
        }
