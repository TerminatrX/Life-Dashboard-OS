import { describe, expect, it } from "vitest";
import { isActive, liveItems, NAV } from "./nav";

describe("navigation model", () => {
  it("gives every live item a route and no planned item one", () => {
    for (const section of NAV) {
      for (const item of section.items) {
        if (item.status === "live") {
          expect(item.href, `${item.label} is live but has no route`).toBeTruthy();
        } else {
          // A planned destination must not be clickable: no href, and a note
          // explaining what has to happen first.
          expect(item.href, `${item.label} is planned but routes somewhere`).toBeUndefined();
          expect(item.note).toBeTruthy();
        }
      }
    }
  });

  it("has no duplicate labels or routes", () => {
    const items = NAV.flatMap((section) => section.items);
    const labels = items.map((item) => item.label);
    const hrefs = liveItems().map((item) => item.href);
    expect(new Set(labels).size).toBe(labels.length);
    expect(new Set(hrefs).size).toBe(hrefs.length);
  });

  it("covers the four permanent sections in order", () => {
    expect(NAV.map((section) => section.label)).toEqual(["Primary", "Plan", "Life", "System"]);
  });

  it("marks Today active only on the root path", () => {
    expect(isActive("/", "/")).toBe(true);
    expect(isActive("/tasks", "/")).toBe(false);
  });

  it("keeps a section active for its nested routes", () => {
    expect(isActive("/calendar", "/calendar")).toBe(true);
    expect(isActive("/calendar/2026-08-19", "/calendar")).toBe(true);
    expect(isActive("/calendars", "/calendar")).toBe(false);
  });
});
