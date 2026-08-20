import { describe, expect, it } from "vitest";
import {
  formatClock,
  formatDayLabel,
  formatDuration,
  formatTimeRange,
  isSameDay,
  minutesBetween,
} from "./time";

// Dates are built from local components so the assertions hold in any timezone.
const at = (y: number, m: number, d: number, h = 0, min = 0) => new Date(y, m - 1, d, h, min);

describe("time formatting", () => {
  it("pads clock times", () => {
    expect(formatClock(at(2026, 8, 19, 9, 5))).toBe("09:05");
    expect(formatTimeRange(at(2026, 8, 19, 9, 0), at(2026, 8, 19, 10, 30))).toBe("09:00–10:30");
  });

  it("labels days relative to now, by calendar day not 24h", () => {
    const now = at(2026, 8, 19, 23, 30);
    expect(formatDayLabel(at(2026, 8, 19, 8, 0), now)).toBe("Today");
    expect(formatDayLabel(at(2026, 8, 20, 0, 30), now)).toBe("Tomorrow");
    expect(formatDayLabel(at(2026, 8, 18, 12, 0), now)).toBe("Yesterday");
    expect(formatDayLabel(at(2026, 8, 25, 12, 0), now)).toBe("Aug 25");
  });

  it("compares calendar days", () => {
    expect(isSameDay(at(2026, 8, 19, 1, 0), at(2026, 8, 19, 23, 0))).toBe(true);
    expect(isSameDay(at(2026, 8, 19, 23, 0), at(2026, 8, 20, 0, 30))).toBe(false);
  });

  it("measures and formats durations", () => {
    expect(minutesBetween(at(2026, 8, 19, 9, 0), at(2026, 8, 19, 10, 45))).toBe(105);
    expect(formatDuration(45)).toBe("45m");
    expect(formatDuration(60)).toBe("1h");
    expect(formatDuration(135)).toBe("2h 15m");
    expect(formatDuration(-10)).toBe("0m");
  });
});
