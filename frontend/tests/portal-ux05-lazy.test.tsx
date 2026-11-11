import { describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { App } from "../src/app/App";
import { createQueryClient } from "../src/app/context";
import { overview } from "./fixtures";

// Simula o chunk de Execuções indisponível (por exemplo, substituído por um
// novo build com a aba aberta). As demais páginas carregam normalmente.
vi.mock("../src/features/Runs", () => {
  throw new Error("falha simulada ao carregar o chunk");
});

function mount(path: string) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => Promise.resolve(new Response(JSON.stringify(overview())))),
  );
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("UX-05 deferred pages", () => {
  it("contains a failed page chunk, keeps navigation and recovers on the next route", async () => {
    const logged = vi.spyOn(console, "error").mockImplementation(() => {});
    mount("/runs");
    const alert = await screen.findByRole("alert");
    expect(
      within(alert).getByRole("heading", { name: "Página indisponível" }),
    ).toBeTruthy();
    expect(
      within(alert).getByRole("button", { name: "Recarregar o portal" }),
    ).toBeTruthy();
    expect(within(alert).queryByText(/Consulta indisponível/)).toBeNull();
    const nav = within(
      screen.getAllByRole("navigation", { name: "Navegação principal" })[0]!,
    );
    await userEvent.click(nav.getByRole("link", { name: "Visão geral" }));
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Panorama da origem consultada",
      }),
    ).toBeTruthy();
    expect(screen.queryByText("Página indisponível")).toBeNull();
    logged.mockRestore();
  });
  it("moves focus to the main region when entering a deferred page", async () => {
    mount("/");
    await screen.findByRole("heading", {
      level: 1,
      name: "Panorama da origem consultada",
    });
    const nav = within(
      screen.getAllByRole("navigation", { name: "Navegação principal" })[0]!,
    );
    await userEvent.click(nav.getByRole("link", { name: "Triagem" }));
    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Triagem consultiva",
      }),
    ).toBeTruthy();
    expect(document.activeElement?.id).toBe("main-content");
  });
});
