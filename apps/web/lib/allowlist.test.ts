import { describe, expect, it } from "vitest";
import { isOwnerEmail } from "./allowlist";

describe("isOwnerEmail", () => {
  it("accepts the exact owner email", () => {
    expect(isOwnerEmail("owner@example.com", "owner@example.com")).toBe(true);
  });

  it("is case-insensitive and trims whitespace", () => {
    expect(isOwnerEmail("OWNER@Example.com", "owner@example.com")).toBe(true);
    expect(isOwnerEmail(" owner@example.com ", "owner@example.com")).toBe(true);
  });

  it("rejects any other email", () => {
    expect(isOwnerEmail("intruder@example.com", "owner@example.com")).toBe(false);
  });

  it("fails closed when the session has no email claim", () => {
    expect(isOwnerEmail(undefined, "owner@example.com")).toBe(false);
    expect(isOwnerEmail(null, "owner@example.com")).toBe(false);
    expect(isOwnerEmail("", "owner@example.com")).toBe(false);
  });

  it("fails closed when OWNER_EMAIL is unset", () => {
    expect(isOwnerEmail("owner@example.com", undefined)).toBe(false);
    expect(isOwnerEmail("owner@example.com", "")).toBe(false);
  });
});
