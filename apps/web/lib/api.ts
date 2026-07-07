// Typed FastAPI client — the generated-contracts path (architecture §2):
// never hand-write a fetch type against the API. Server-side only.
import createClient from "openapi-fetch";
import type { paths } from "@lifedash/contracts";

const API_URL = process.env.API_URL ?? "http://localhost:8000";

export const api = createClient<paths>({ baseUrl: API_URL });
