import { describe, expect, it } from "vitest";

import { businessTodayBogota, formatCOP, todayBogota } from "@/lib/utils";

describe("formatCOP", () => {
  it("formatea pesos enteros sin decimales", () => {
    const out = formatCOP(15000);
    expect(out).toContain("15");
    expect(out).not.toContain(",00");
  });

  it("todayBogota retorna yyyy-mm-dd", () => {
    expect(todayBogota()).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  it("businessTodayBogota: la madrugada pertenece a la noche anterior", () => {
    // 02:30 Bogota del sabado -> dia operativo viernes
    expect(businessTodayBogota(new Date("2026-12-12T07:30:00Z"))).toBe("2026-12-11");
    // 07:00 Bogota del sabado -> ya es sabado
    expect(businessTodayBogota(new Date("2026-12-12T12:00:00Z"))).toBe("2026-12-12");
    // borde de mes: 01:00 Bogota del 1 dic -> 30 nov
    expect(businessTodayBogota(new Date("2026-12-01T06:00:00Z"))).toBe("2026-11-30");
  });
});
