import { expect, it } from "vitest";
import { allowedRequest, backendTarget } from "../dev/security";
const valid = {
  method: "GET",
  url: "/api/overview?kind=PROSPECTIVE_S37",
  headers: {
    host: "127.0.0.1:5173",
    origin: "http://127.0.0.1:5173",
    "sec-fetch-site": "same-origin",
  },
};
it("allows only local same-origin read paths", () => {
  expect(allowedRequest(valid, 5173)).toBe(true);
  expect(allowedRequest({ ...valid, method: "HEAD" }, 5173)).toBe(true);
});
it.each([
  { method: "POST" },
  { url: "/api/private.json" },
  { url: "//attacker.invalid/api" },
  { headers: { ...valid.headers, origin: "https://attacker.invalid" } },
  { headers: { ...valid.headers, host: "attacker.invalid:5173" } },
  { headers: { ...valid.headers, "sec-fetch-site": "cross-site" } },
])("rejects unsafe request %j", (change) => {
  expect(allowedRequest({ ...valid, ...change }, 5173)).toBe(false);
});
it.each([
  "https://127.0.0.1:8766",
  "http://localhost:8766",
  "http://127.0.0.1:8766/private",
  "http://user:pass@127.0.0.1:8766",
  "http://10.0.0.1:8766",
])("rejects unsafe backend %s", (target) => {
  expect(() => backendTarget(target)).toThrow();
});
it("accepts explicit existing loopback backend", () => {
  expect(backendTarget()).toBe("http://127.0.0.1:8766");
});
