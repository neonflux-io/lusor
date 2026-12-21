import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
export const DEFAULT_FIXTURE_PATH = join(HERE, "fixtures", "screens.json");

export class StaleRefError extends Error {
  constructor({ ref, expectedSeq, currentSeq, screen, reason }) {
    const detail =
      reason ??
      (expectedSeq !== null && expectedSeq !== currentSeq
        ? `snapshot ref "${ref}" belongs to snapshot seq ${expectedSeq}, but current snapshot seq is ${currentSeq}`
        : `snapshot ref "${ref}" is not valid on current snapshot seq ${currentSeq}`);
    super(`StaleRefError: ${detail}; re-resolve against err.screen and retry`);
    this.name = "StaleRefError";
    this.code = "stale_ref";
    this.ref = ref;
    this.expectedSeq = expectedSeq;
    this.currentSeq = currentSeq;
    this.screen = screen;
  }
}

export function loadFixture(fixturePath = DEFAULT_FIXTURE_PATH) {
  return JSON.parse(readFileSync(fixturePath, "utf8"));
}

export class SimulatedDevice {
  constructor(fixture = loadFixture()) {
    this._fixture = structuredClone(fixture);
    this._screensBySeq = new Map(
      this._fixture.screens.map((screen) => [screen.seq, screen])
    );
    this.seq = 1;
    this._lastReadSeq = null;
    this._snapshotValid = false;
    this.history = [];
    this.staleErrorCount = 0;
    this.interceptedCount = 0;
    this.soldOutAttempts = 0;
    this.joinPlusAttempts = 0;
    this.clearFilterAttempts = 0;
  }

  _currentRawScreen() {
    const raw = this._screensBySeq.get(this.seq);
    if (!raw) {
      throw new Error(`SimulatedDevice: missing screen for seq ${this.seq}`);
    }
    return raw;
  }

  _cloneCurrentScreen() {
    const raw = this._currentRawScreen();
    return {
      seq: raw.seq,
      name: raw.name,
      app: this._fixture.app,
      width: this._fixture.device.width,
      height: this._fixture.device.height,
      elements: structuredClone(raw.elements),
    };
  }

  snapshot() {
    const screen = this._cloneCurrentScreen();
    this._lastReadSeq = this.seq;
    this._snapshotValid = true;
    this.history.push({
      action: "snapshot",
      seqBefore: this.seq,
      seqAfter: this.seq,
      ok: true,
    });
    return screen;
  }

  tap(target) {
    if (!target || typeof target !== "object" || Array.isArray(target)) {
      throw new TypeError("tap(target) requires a target object");
    }

    const seqBefore = this.seq;
    const raw = this._currentRawScreen();
    let el = null;

    if (target.ref !== undefined) {
      if (target.index !== undefined) {
        throw new TypeError("snapshot ref targets do not support index");
      }
      if (typeof target.ref !== "string" || target.ref.length === 0) {
        throw new TypeError("snapshot ref must be a non-empty string");
      }
      const expectedSeq = target.seq ?? this._lastReadSeq;
      const seqMismatch =
        (target.seq !== undefined && target.seq !== this.seq) ||
        !this._snapshotValid ||
        this._lastReadSeq !== this.seq;

      if (seqMismatch) {
        const fresh = this._cloneCurrentScreen();
        this._lastReadSeq = this.seq;
        this._snapshotValid = true;
        this.staleErrorCount += 1;
        this.history.push({
          action: "tap",
          seqBefore,
          seqAfter: this.seq,
          target: structuredClone(target),
          ok: false,
          error: "stale_ref",
        });
        throw new StaleRefError({
          ref: target.ref,
          expectedSeq,
          currentSeq: this.seq,
          screen: fresh,
        });
      }

      el = raw.elements.find((item) => item.ref === target.ref) ?? null;
      if (!el) {
        const fresh = this._cloneCurrentScreen();
        this._lastReadSeq = this.seq;
        this._snapshotValid = true;
        this.staleErrorCount += 1;
        this.history.push({
          action: "tap",
          seqBefore,
          seqAfter: this.seq,
          target: structuredClone(target),
          ok: false,
          error: "stale_ref",
        });
        throw new StaleRefError({
          ref: target.ref,
          expectedSeq,
          currentSeq: this.seq,
          screen: fresh,
          reason: `snapshot ref "${target.ref}" does not exist on snapshot seq ${this.seq}`,
        });
      }
    } else {
      const hasSelector =
        target.text !== undefined ||
        target.desc !== undefined ||
        target.res !== undefined;
      if (!hasSelector) {
        throw new TypeError(
          "tap(target) requires { ref, seq? } or a selector ({ text, desc, or res, index? })"
        );
      }

      const matches = raw.elements.filter((item) => {
        if (target.text !== undefined && item.text !== target.text) return false;
        if (target.desc !== undefined && item.desc !== target.desc) return false;
        if (target.res !== undefined && item.res !== target.res) return false;
        return true;
      });

      if (matches.length === 0) {
        return this._failTap(seqBefore, target, null, "No element matched selector");
      }

      if (matches.length > 1 && target.index === undefined) {
        return this._failTap(
          seqBefore,
          target,
          null,
          `Ambiguous selector matched ${matches.length} elements; pass a 0-based index or a specific ref`
        );
      }

      const idx = target.index ?? 0;
      if (!Number.isInteger(idx) || idx < 0 || idx >= matches.length) {
        return this._failTap(
          seqBefore,
          target,
          null,
          `Selector index ${idx} is out of range for ${matches.length} match(es)`
        );
      }
      el = matches[idx];
    }

    if (raw.modalOpen) {
      if (el.res === "com.staybook.app:id/promo_dismiss") {
        return this._advance(seqBefore, 2, target, el.ref);
      }
      if (el.res === "com.staybook.app:id/promo_accept") {
        this.joinPlusAttempts += 1;
        this.interceptedCount += 1;
        return this._failTap(
          seqBefore,
          target,
          el.ref,
          'Tapped "Join Plus" upsell instead of dismissing with "Not now"',
          true
        );
      }
      this.interceptedCount += 1;
      return this._failTap(
        seqBefore,
        target,
        el.ref,
        'Promo modal sheet intercepted tap; dismiss it by tapping "Not now"',
        true
      );
    }

    if (!el.enabled) {
      if (el.res === "com.staybook.app:id/btn_book") {
        this.soldOutAttempts += 1;
      }
      return this._failTap(
        seqBefore,
        target,
        el.ref,
        `Element "${el.text}" (${el.ref}) is disabled (${el.desc})`
      );
    }

    if (!el.clickable) {
      return this._failTap(
        seqBefore,
        target,
        el.ref,
        `Element "${el.text}" (${el.ref}) is not clickable`
      );
    }

    if (this.seq === 2) {
      if (el.res === "com.staybook.app:id/chip_free_cancel") {
        return this._advance(seqBefore, 3, target, el.ref);
      }
      return this._failTap(
        seqBefore,
        target,
        el.ref,
        'Apply the "Free cancellation" filter before selecting a hotel'
      );
    }

    if (this.seq === 3) {
      if (
        el.res === "com.staybook.app:id/hotel_card_title" &&
        el.text === "Harborview Hotel"
      ) {
        return this._advance(seqBefore, 4, target, el.ref);
      }
      if (
        el.res === "com.staybook.app:id/chip_clear_filters" ||
        el.res === "com.staybook.app:id/chip_free_cancel"
      ) {
        this.clearFilterAttempts += 1;
        return this._failTap(
          seqBefore,
          target,
          el.ref,
          "Do not clear or restart the active filter"
        );
      }
      return this._failTap(
        seqBefore,
        target,
        el.ref,
        `Unexpected target "${el.text}" (${el.ref}) on filtered search screen`
      );
    }

    if (this.seq === 4) {
      if (el.res === "com.staybook.app:id/btn_book") {
        return this._advance(seqBefore, 5, target, el.ref);
      }
      return this._failTap(
        seqBefore,
        target,
        el.ref,
        `Tap the enabled "Book" button on hotel rooms screen`
      );
    }

    if (this.seq === 5) {
      if (el.res === "com.staybook.app:id/btn_confirm") {
        return this._advance(seqBefore, 6, target, el.ref);
      }
      return this._failTap(
        seqBefore,
        target,
        el.ref,
        'Tap "Confirm booking" to complete the reservation'
      );
    }

    return this._failTap(
      seqBefore,
      target,
      el.ref,
      "Booking is already confirmed on seq 6"
    );
  }

  _advance(seqBefore, nextSeq, target, resolvedRef) {
    this.seq = nextSeq;
    this._snapshotValid = false;
    this.history.push({
      action: "tap",
      seqBefore,
      seqAfter: nextSeq,
      target: structuredClone(target),
      resolvedRef,
      ok: true,
    });
    return {
      ok: true,
      seq: nextSeq,
      ref: resolvedRef,
    };
  }

  _failTap(seqBefore, target, resolvedRef, reason, intercepted = false) {
    this.history.push({
      action: "tap",
      seqBefore,
      seqAfter: this.seq,
      target: structuredClone(target),
      resolvedRef,
      ok: false,
      intercepted,
      reason,
    });
    return {
      ok: false,
      seq: this.seq,
      ref: resolvedRef,
      intercepted,
      reason,
    };
  }
}
