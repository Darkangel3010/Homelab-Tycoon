import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import "../src/i18n";
import { App } from "../src/App";

describe("App", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ status: "healthy", api_version: "v1" }),
      }),
    );
  });

  it("renders a localized API status", async () => {
    render(<App />);
    expect(await screen.findByText("API is ready (v1).")).toBeInTheDocument();
  });
});

