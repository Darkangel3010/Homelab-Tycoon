import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import i18n from "../src/i18n";
import { App } from "../src/App";

describe("App", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (path: string) =>
        path === "/api/v1/auth/me"
          ? { ok: false, status: 401 }
          : { ok: true, json: async () => ({ status: "healthy", api_version: "v1" }) },
      ),
    );
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("renders a localized API status", async () => {
    render(<App />);
    expect(await screen.findByText("API is ready (v1).")).toBeInTheDocument();
  });

  it("uses a translation key for browser network failures", async () => {
    await i18n.changeLanguage("de");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (path: string) => {
        if (path === "/api/v1/auth/me") return { ok: false, status: 401 };
        throw new Error("network diagnostics");
      }),
    );
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Die API ist nicht verfügbar.");
  });

  it("falls back to English for a missing key in a partial locale", async () => {
    i18n.addResource("fr", "common", "settings.language", "Langue");
    try {
      await i18n.changeLanguage("fr");
      render(<App />);
      expect(await screen.findByText("API is ready (v1).")).toBeInTheDocument();
    } finally {
      cleanup();
      i18n.removeResourceBundle("fr", "common");
    }
  });
});
