// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

function setMatchMedia(matches: boolean) {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches,
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
}

beforeEach(() => {
  vi.clearAllMocks();
  document.documentElement.className = "";
  document.documentElement.style.colorScheme = "";
  setMatchMedia(false);
  window.localStorage.clear();
  // zustand persist guarda referencia a localStorage en import; forzamos reimport
  vi.resetModules();
});

afterEach(() => {
  cleanup();
});

async function loadToggle() {
  const mod = await import("@/components/theme-toggle");
  return mod.ThemeToggle;
}

describe("ThemeToggle", () => {
  it("empieza en claro y anuncia el cambio a oscuro", async () => {
    const ThemeToggleComponent = await loadToggle();
    render(<ThemeToggleComponent />);

    const button = screen.getByRole("button", {
      name: /cambiar a modo oscuro/i,
    });
    expect(button.getAttribute("aria-pressed")).toBe("false");
  });

  it("al hacer click aplica .dark y cambia el aria", async () => {
    const user = userEvent.setup();
    const ThemeToggleComponent = await loadToggle();
    render(<ThemeToggleComponent />);

    const button = screen.getByRole("button", {
      name: /cambiar a modo oscuro/i,
    });
    await user.click(button);

    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(document.documentElement.style.colorScheme).toBe("dark");
    expect(
      screen
        .getByRole("button", { name: /cambiar a modo claro/i })
        .getAttribute("aria-pressed"),
    ).toBe("true");
  });

  it("un segundo click vuelve a claro", async () => {
    const user = userEvent.setup();
    const ThemeToggleComponent = await loadToggle();
    render(<ThemeToggleComponent />);

    await user.click(
      screen.getByRole("button", { name: /cambiar a modo oscuro/i }),
    );
    await user.click(
      screen.getByRole("button", { name: /cambiar a modo claro/i }),
    );

    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(document.documentElement.style.colorScheme).toBe("light");
  });
});
