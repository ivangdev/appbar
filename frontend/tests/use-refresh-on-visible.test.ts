// @vitest-environment jsdom
import { cleanup, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useRefreshOnVisible } from "@/hooks/use-refresh-on-visible";

function setVisibility(state: "visible" | "hidden"): void {
  Object.defineProperty(document, "visibilityState", {
    configurable: true,
    get: () => state,
  });
}

afterEach(() => {
  cleanup();
  setVisibility("visible");
});

describe("useRefreshOnVisible", () => {
  it("no llama al montar ni cuando se oculta la pestana", () => {
    const refresh = vi.fn();
    renderHook(() => useRefreshOnVisible(refresh));

    setVisibility("hidden");
    document.dispatchEvent(new Event("visibilitychange"));

    expect(refresh).not.toHaveBeenCalled();
  });

  it("llama el callback al volver la pestana visible", () => {
    const refresh = vi.fn();
    renderHook(() => useRefreshOnVisible(refresh));

    setVisibility("hidden");
    document.dispatchEvent(new Event("visibilitychange"));
    setVisibility("visible");
    document.dispatchEvent(new Event("visibilitychange"));

    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("deja de escuchar al desmontar", () => {
    const refresh = vi.fn();
    const { unmount } = renderHook(() => useRefreshOnVisible(refresh));
    unmount();

    document.dispatchEvent(new Event("visibilitychange"));

    expect(refresh).not.toHaveBeenCalled();
  });
});
