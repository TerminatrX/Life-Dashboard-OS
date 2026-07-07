// Type-only package: everything here is erased at build time, so consumers
// need no transpilation step. `schema.ts` is GENERATED from openapi.json —
// never edit it by hand; run `pnpm contracts` at the repo root instead.
export type { components, operations, paths } from "./schema";
