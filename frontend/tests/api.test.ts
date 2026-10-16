import { describe, expect, it, vi } from "vitest";
import { api, apiBase, request } from "../src/services/api";
import { overviewSchema } from "../src/services/contracts";
import { overview } from "./fixtures";

describe("HTTP read-only client", () => {
  it("uses same-origin no-store without credentials and validates identity", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValue(new Response(JSON.stringify(overview())));
    vi.stubGlobal("fetch", fetcher);
    await api.overview("PROSPECTIVE_S37");
    expect(fetcher.mock.calls[0]?.[0]).toBe(
      "/api/overview?kind=PROSPECTIVE_S37",
    );
    expect(fetcher.mock.calls[0]?.[1]).toMatchObject({
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
    });
  });
  it.each([403, 404, 409, 503, 500])(
    "sanitizes HTTP %s, without retries",
    async (status) => {
      const fetcher = vi
        .fn()
        .mockResolvedValue(new Response("secret path/private", { status }));
      vi.stubGlobal("fetch", fetcher);
      await expect(api.overview("PROSPECTIVE_S37")).rejects.toMatchObject({
        code: `HTTP_${status}`,
      });
      expect(fetcher).toHaveBeenCalledTimes(1);
    },
  );
  it("rejects payload identity from a different source", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          new Response(JSON.stringify(overview([], "HISTORICAL_S35"))),
        ),
    );
    await expect(api.overview("PROSPECTIVE_S37")).rejects.toMatchObject({
      code: "IDENTITY_MISMATCH",
    });
  });
  it.each(["{}", "{"])("rejects invalid response %s", async (body) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body)));
    await expect(api.overview("PROSPECTIVE_S37")).rejects.toMatchObject({
      code: "INVALID_RESPONSE",
    });
  });
  it("reports network failure without private diagnostics", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new Error("private file path")),
    );
    await expect(api.overview("PROSPECTIVE_S37")).rejects.toMatchObject({
      code: "CONNECTION",
      message: "Não foi possível conectar à origem local.",
    });
  });
  const pendingFetch = () =>
    vi.fn(
      (_url, options: RequestInit) =>
        new Promise((_resolve, reject) => {
          if (options.signal?.aborted)
            reject(new DOMException("abort", "AbortError"));
          options.signal?.addEventListener("abort", () =>
            reject(new DOMException("abort", "AbortError")),
          );
        }),
    );
  it("aborts an obsolete request", async () => {
    vi.stubGlobal("fetch", pendingFetch());
    const c = new AbortController();
    const promise = api.overview("PROSPECTIVE_S37", c.signal);
    c.abort();
    await expect(promise).rejects.toMatchObject({ code: "CANCELLED" });
  });
  it("distinguishes timeout from cancellation", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("fetch", pendingFetch());
    const promise = request(
      "overview",
      { kind: "PROSPECTIVE_S37" },
      overviewSchema,
      undefined,
      10,
    );
    const assertion = expect(promise).rejects.toMatchObject({
      code: "TIMEOUT",
    });
    await vi.advanceTimersByTimeAsync(11);
    await assertion;
  });
  it.each(["https://example.invalid/api", "//example.invalid", "/private"])(
    "rejects alternative base %s",
    (value) => {
      expect(() => apiBase(value)).toThrow();
    },
  );
});
