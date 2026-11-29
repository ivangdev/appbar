// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from "vitest";

const setItem = vi.fn();
const getItem = vi.fn();
const removeItem = vi.fn();
const addEventListener = vi.fn();
const removeEventListener = vi.fn();

function setMatchMedia(matches: boolean) {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches,
      media: query,
      addEventListener,
      removeEventListener,
      dispatchEvent: vi.fn(),
    })),
  });
}

beforeEach(() => {
  vi.clearAllMocks();
  document.documentElement.className = "";
  document.documentElement.style.colorScheme = "";

  const store: Record<string, string> = {};
  getItem.mockImplementation((key: string) => store[key] ?? null);
  setItem.mockImplementation((key: string, value: string) => {
    store[key] = value;
  });
  removeItem.mockImplementation((key: string) => {
    delete store[key];
  });
  Object.defineProperty(window, "localStorage", {
    writable: true,
    value: { getItem, setItem, removeItem },
  });

  setMatchMedia(false);

  // zustand persist guarda referencia a localStorage en import; forzamos reimport
  vi.resetModules();
});

async function loadStore() {
  const mod = await import("@/stores/theme");
  return mod;
}

describe("theme store", () => {
  it("default es system y resuelve a light cuando no hay preferencia", async () => {
    const { useThemeStore } = await loadStore();
    expect(useThemeStore.getState().theme).toBe("system");
    expect(useThemeStore.getState().resolved).toBe("light");
  });

  it("resuelve a dark cuando el sistema prefiere oscuro", async () => {
    setMatchMedia(true);
    const { useThemeStore } = await loadStore();
    expect(useThemeStore.getState().resolved).toBe("dark");
  });

  it("setTheme(light) actualiza resolved y aplica clase", async () => {
    const { useThemeStore } = await loadStore();
    useThemeStore.getState().setTheme("dark");
    expect(useThemeStore.getState().resolved).toBe("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(document.documentElement.style.colorScheme).toBe("dark");

    useThemeStore.getState().setTheme("light");
    expect(useThemeStore.getState().resolved).toBe("light");
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(document.documentElement.style.colorScheme).toBe("light");
  });

  it("toggle alterna entre light y dark", async () => {
    const { useThemeStore } = await loadStore();
    useThemeStore.getState().setTheme("light");
    useThemeStore.getState().toggle();
    expect(useThemeStore.getState().resolved).toBe("dark");
    useThemeStore.getState().toggle();
    expect(useThemeStore.getState().resolved).toBe("light");
  });

  it("persiste el tema en localStorage", async () => {
    const { useThemeStore, STORAGE_KEY } = await loadStore();
    useThemeStore.getState().setTheme("dark");
    // zustand persist escribe asíncronamente; esperamos un tick
    await new Promise((r) => setTimeout(r, 10));
    const saved = JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? "{}");
    expect(saved.state.theme).toBe("dark");
  });
});
