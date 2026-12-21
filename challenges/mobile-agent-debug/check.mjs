import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { loadFixture, SimulatedDevice } from "./harness.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const DEFAULT_SOLUTION = join(HERE, "starter-js", "solution.mjs");

function buildShiftedFixture(baseFixture) {
  const fixture = structuredClone(baseFixture);

  const seq3 = fixture.screens.find((screen) => screen.seq === 3);
  seq3.elements.splice(3, 0, {
    ref: "e_inserted",
    text: "Flash deal applied",
    desc: "Dynamic promotional banner",
    res: "com.staybook.app:id/flash_banner",
    bounds: [48, 440, 1032, 490],
    clickable: false,
    enabled: true,
  });
  seq3.elements.forEach((el, idx) => {
    el.ref = `e${idx}`;
  });

  const seq5 = fixture.screens.find((screen) => screen.seq === 5);
  for (const el of seq5.elements) {
    if (el.res === "com.staybook.app:id/promo_strike_price") el.text = "$720";
    if (el.res === "com.staybook.app:id/nightly_rate") el.text = "$210/night";
    if (el.res === "com.staybook.app:id/room_subtotal") el.text = "$630 total for 3 nights";
    if (el.res === "com.staybook.app:id/taxes_and_fees") el.text = "+ $78 taxes and fees";
  }

  const seq6 = fixture.screens.find((screen) => screen.seq === 6);
  for (const el of seq6.elements) {
    if (el.res === "com.staybook.app:id/confirm_code") el.text = "Confirmation #SB-91042";
    if (el.res === "com.staybook.app:id/confirm_room_total") el.text = "Room: $630";
    if (el.res === "com.staybook.app:id/confirm_taxes") el.text = "Taxes and fees: $78";
    if (el.res === "com.staybook.app:id/confirm_grand_total") el.text = "Total charged: $708";
  }

  return fixture;
}

async function runScenario(label, bookStay, fixture, expected) {
  const device = new SimulatedDevice(fixture);
  const failures = [];
  let result = null;

  try {
    result = await bookStay(device);
  } catch (err) {
    failures.push(`threw ${err?.name ?? "Error"}: ${err?.message ?? String(err)}`);
    return { label, passed: false, failures };
  }

  const transitions = device.history
    .filter((entry) => entry.action === "tap" && entry.ok)
    .map((entry) => `${entry.seqBefore}->${entry.seqAfter}`);

  const expectedTransitions = ["1->2", "2->3", "3->4", "4->5", "5->6"];
  if (JSON.stringify(transitions) !== JSON.stringify(expectedTransitions)) {
    failures.push(
      `expected state transitions ${expectedTransitions.join(", ")}, got ${
        transitions.length > 0 ? transitions.join(", ") : "(none)"
      }`
    );
  }

  if (device.joinPlusAttempts > 0) {
    failures.push('tapped "Join Plus" upsell instead of dismissing the modal');
  }
  if (device.clearFilterAttempts > 0) {
    failures.push("restarted or cleared the active filter instead of re-resolving");
  }
  if (device.seq !== 6) {
    failures.push(`expected final screen seq 6 (booking_confirmed), ended on seq ${device.seq}`);
  }

  if (!result || typeof result !== "object" || Array.isArray(result)) {
    failures.push("bookStay(device) must return a booking summary object");
  } else {
    for (const [key, want] of Object.entries(expected)) {
      if (result[key] !== want) {
        failures.push(`expected result.${key} === ${JSON.stringify(want)}, got ${JSON.stringify(result[key])}`);
      }
    }
  }

  return { label, passed: failures.length === 0, failures };
}

async function main() {
  const targetArg = process.argv[2] ?? DEFAULT_SOLUTION;
  const solutionPath = resolve(targetArg);
  const mod = await import(pathToFileURL(solutionPath).href);
  const bookStay = mod.bookStay ?? mod.default;

  if (typeof bookStay !== "function") {
    console.error(`FAIL: ${targetArg} must export a bookStay(device) function`);
    process.exit(1);
  }

  const baseFixture = loadFixture();
  const runs = [
    await runScenario("default fixture (StayBook $540 + $66 = $606)", bookStay, baseFixture, {
      hotel: "Harborview Hotel",
      room: "Deluxe King",
      nights: 3,
      roomSubtotalUsd: 540,
      taxesUsd: 66,
      totalUsd: 606,
      confirmationCode: "SB-84920",
    }),
    await runScenario("shifted fixture (dynamic refs + $630 + $78 = $708)", bookStay, buildShiftedFixture(baseFixture), {
      hotel: "Harborview Hotel",
      room: "Deluxe King",
      nights: 3,
      roomSubtotalUsd: 630,
      taxesUsd: 78,
      totalUsd: 708,
      confirmationCode: "SB-91042",
    }),
  ];

  let allPassed = true;
  for (const run of runs) {
    if (run.passed) {
      console.log(`PASS: ${run.label}`);
    } else {
      allPassed = false;
      console.error(`FAIL: ${run.label}`);
      for (const reason of run.failures) {
        console.error(`  - ${reason}`);
      }
    }
  }

  if (!allPassed) {
    process.exit(1);
  }
  console.log("ALL CHECKS PASSED");
}

await main();
