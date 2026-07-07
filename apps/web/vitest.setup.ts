// Testing-library's auto-cleanup needs a global afterEach, which vitest only
// provides with `globals: true`; hook it explicitly instead.
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(() => {
  cleanup();
});
