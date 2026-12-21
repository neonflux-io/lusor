# Mobile agent debugging challenge

Debug a broken booking agent on a simulated hotel app called StayBook (`com.staybook.app`).

The challenge runs completely offline with zero external dependencies. It requires only Node 18+ or Python 3.9+, with no phone, emulator, or API key. Plan for about 30 minutes.

## Goal

Fix the starter agent so it completes a 3-night stay booking at **Harborview Hotel** (Oct 12 to Oct 15) with the **Free cancellation** filter active, books the available room, confirms the reservation, and returns the exact booking summary including taxes.

## Simulated device contract

The offline harness models Lusor's generational snapshot ref addressing across six screens (`seq` 1 to 6):

- `device.snapshot()` returns the active UI tree: `{ seq, name, app, width, height, elements }`.
- Each element has `{ ref, text, desc, res, bounds, clickable, enabled }`, where `ref` is a 0-based generational ref (`e0`, `e1`, ...) scoped to that `seq`.
- `device.tap(target)` accepts either:
  - A generational snapshot ref: `{ ref: "e5", seq: 3 }`. Passing an outdated `seq` or reusing a ref after a state-changing tap throws `StaleRefError` (`err.code === "stale_ref"`, with `err.currentSeq` / `err.current_seq` and a fresh `err.screen`).
  - A 0-based declarative selector: `{ text, desc, res, index }` (any subset of `text`, `desc`, `res`, plus optional 0-based `index`).
- `device.tap(target)` returns `{ ok, seq, ref?, intercepted?, reason? }` when the tap is rejected without a stale-ref error (for example, when a modal intercepts the tap, a button is disabled, or a selector matches more than one element without an `index`).

## The four bugs to fix

1. **Wrong stay total:** The checkout screen displays a crossed-out promo price (`$645`), a nightly rate (`$180/night`), a 3-night room subtotal (`$540 total for 3 nights`), and taxes (`+ $66 taxes and fees`). The starter parses the wrong dollar figure instead of the 3-night total with taxes (`$540 + $66 = $606`).
2. **Promo modal intercepts taps:** On `seq 1`, a StayBook Plus promotional sheet intercepts taps to underlying search controls until `"Not now"` is tapped.
3. **StaleRefError after filter chip tap:** Tapping `"Free cancellation"` advances `seq` from `2` to `3` and shifts element refs (`Harborview Hotel` moves from `e6` to `e5`). Reusing the cached ref from `seq 2` throws `StaleRefError`. Re-resolve the target against the fresh screen without restarting the flow.
4. **Two `"Book"` buttons:** On `seq 4`, `"Standard Queen"` has a disabled `"Book"` button at index `0` (sold out) and `"Deluxe King"` has an enabled `"Book"` button at index `1` (available). The starter targets index `0`.

## Running the verifier

Run the verifier on the starter first to confirm it fails:

```bash
# JavaScript (Node 18+)
node challenges/mobile-agent-debug/check.mjs

# Python (Python 3.9+)
python3 challenges/mobile-agent-debug/check.py
```

Copy a starter to `challenges/submissions/<your-github-handle>/` and verify your solution:

```bash
HANDLE="your-github-handle"
node challenges/mobile-agent-debug/check.mjs "challenges/submissions/$HANDLE/solution.mjs"
python3 challenges/mobile-agent-debug/check.py "challenges/submissions/$HANDLE/solution.py"
```

The verifier runs your agent twice: once against `fixtures/screens.json` and once against a shifted fixture with different prices, element positions, and confirmation code so hardcoded refs and totals fail.

## Expected return shape

JavaScript (`export function bookStay(device)`):

```json
{
  "hotel": "Harborview Hotel",
  "room": "Deluxe King",
  "nights": 3,
  "roomSubtotalUsd": 540,
  "taxesUsd": 66,
  "totalUsd": 606,
  "confirmationCode": "SB-84920"
}
```

Python (`def book_stay(device):`):

```json
{
  "hotel": "Harborview Hotel",
  "room": "Deluxe King",
  "nights": 3,
  "room_subtotal_usd": 540,
  "taxes_usd": 66,
  "total_usd": 606,
  "confirmation_code": "SB-84920"
}
```
