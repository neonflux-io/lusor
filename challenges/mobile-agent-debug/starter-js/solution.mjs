/**
 * Starter solution for the StayBook mobile-agent debugging challenge.
 *
 * This file intentionally contains four bugs so check.mjs fails out of the box.
 * Copy this file to challenges/submissions/<your-github-handle>/solution.mjs
 * and fix all four bugs without changing harness.mjs or fixtures/screens.json.
 */

function parseFirstDollarAmount(screen) {
  for (const el of screen.elements) {
    const match = el.text.match(/\$(\d+)/);
    if (match) return Number(match[1]);
  }
  return 0;
}

export function bookStay(device) {
  const screen = device.snapshot();

  // TODO (Bug 2): On seq 1, a StayBook Plus promo modal intercepts taps until
  // "Not now" is tapped. This starter ignores the modal and taps directly.
  const filterChip = screen.elements.find((el) => el.text === "Free cancellation");
  const cachedHotel = screen.elements.find((el) => el.text === "Harborview Hotel");

  device.tap({ ref: filterChip.ref, seq: screen.seq });

  // TODO (Bug 3): Tapping the filter chip advances seq and shifts element refs.
  // Reusing cachedHotel.ref with the old seq throws StaleRefError. Catch
  // StaleRefError (or read the fresh screen) and re-resolve without restarting.
  device.tap({ ref: cachedHotel.ref, seq: screen.seq });

  // TODO (Bug 4): There are two "Book" buttons on seq 4. Index 0 is sold out
  // (disabled) and index 1 is available (enabled). Select the available room.
  const roomsScreen = device.snapshot();
  const firstBook = roomsScreen.elements.find((el) => el.text === "Book");
  if (firstBook) {
    device.tap({ ref: firstBook.ref, seq: roomsScreen.seq });
  }

  // TODO (Bug 1): Parse the 3-night room subtotal and taxes (not the crossed-out
  // promo price or nightly rate) and return the confirmed booking summary.
  const checkoutScreen = device.snapshot();
  const wrongTotal = parseFirstDollarAmount(checkoutScreen);
  device.tap({ text: "Confirm booking" });

  const confirmedScreen = device.snapshot();
  const codeEl = confirmedScreen.elements.find((el) =>
    el.res === "com.staybook.app:id/confirm_code"
  );
  const codeMatch = codeEl?.text.match(/#([A-Z0-9-]+)/);

  return {
    hotel: "Harborview Hotel",
    room: "Deluxe King",
    nights: 3,
    roomSubtotalUsd: wrongTotal,
    taxesUsd: 0,
    totalUsd: wrongTotal,
    confirmationCode: codeMatch ? codeMatch[1] : "",
  };
}
