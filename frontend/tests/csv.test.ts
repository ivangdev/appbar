import { describe, expect, it } from "vitest";

import { dailyReportToCsv } from "@/lib/csv";
import type { DailyReport } from "@/lib/types";

const baseReport: DailyReport = {
  date: "2026-11-30",
  total: 10000,
  by_table: [{ table_number: 1, total: 10000 }],
  by_product: [{ name: "Poker", qty: 2, revenue: 7000 }],
};

describe("dailyReportToCsv", () => {
  it("neutraliza celdas que empiezan como formula (CWE-1236)", () => {
    const report: DailyReport = {
      ...baseReport,
      by_product: [
        { name: "=cmd|'/c calc'!A0", qty: 1, revenue: 1000 },
        { name: "+sum(A1)", qty: 1, revenue: 1000 },
        { name: "-resta(B1)", qty: 1, revenue: 1000 },
        { name: "@invocar()", qty: 1, revenue: 1000 },
      ],
    };

    const csv = dailyReportToCsv(report);

    expect(csv).toContain("'=cmd|'/c calc'!A0");
    expect(csv).toContain("'+sum(A1)");
    expect(csv).toContain("'-resta(B1)");
    expect(csv).toContain("'@invocar()");
    // Ninguna celda debe empezar directamente como formula.
    expect(csv).not.toMatch(/^=cmd/m);
  });

  it("escapa comillas y comas correctamente", () => {
    const report: DailyReport = {
      ...baseReport,
      by_product: [
        { name: 'Poker " especial', qty: 1, revenue: 1000 },
      ],
    };

    const csv = dailyReportToCsv(report);

    expect(csv).toContain('"Poker "" especial"');
  });

  it("incluye rango del periodo, cierre y mesas pendientes", () => {
    const report: DailyReport = {
      ...baseReport,
      period_start: "2026-11-30T11:00:00Z",
      period_end: "2026-12-01T10:12:00Z",
      closed_at: "2026-12-01T10:12:00Z",
      closed_by_name: "Mesero",
      pending_orders: [{ table_number: 4, amount_due: 15000 }],
    };

    const csv = dailyReportToCsv(report);

    expect(csv).toContain("Periodo desde");
    expect(csv).toContain("2026-12-01T10:12:00Z");
    expect(csv).toContain("Mesero");
    expect(csv).toContain("Mesa 4,15000");
  });
});
