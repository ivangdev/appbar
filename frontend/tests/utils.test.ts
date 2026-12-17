import { describe, expect, it } from "vitest";

import {
  businessTodayBogota,
  canCloseBusinessDay,
  formatCOP,
  todayBogota,
} from "@/lib/utils";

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

  it("canCloseBusinessDay: solo el dia actual, abierto y con actividad", () => {
    const openEmpty = { total: 0, pending_orders: [], closed_at: null };
    const withPending = {
      total: 0,
      pending_orders: [{ table_number: 1, amount_due: 5000 }],
      closed_at: null,
    };
    const withSales = { total: 5000, pending_orders: [], closed_at: null };
    expect(canCloseBusinessDay(openEmpty, true)).toBe(false);
    expect(canCloseBusinessDay(withPending, true)).toBe(true);
    expect(canCloseBusinessDay(withSales, true)).toBe(true);
    // Dia pasado, futuro o ya cerrado no se puede cerrar desde la UI.
    expect(canCloseBusinessDay(withSales, false)).toBe(false);
    expect(
      canCloseBusinessDay(
        { ...withSales, closed_at: "2026-12-17T12:00:00Z" },
        true,
      ),
    ).toBe(false);
    expect(canCloseBusinessDay(undefined, true)).toBe(false);
  });
});
