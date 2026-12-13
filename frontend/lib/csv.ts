import type { DailyReport } from "@/lib/types";

/** Caracteres que, al inicio de una celda, Excel/LibreOffice interpretan como formula. */
const FORMULA_START_RE = /^[=+\-@\t\r]/;

/** Escapa un campo CSV y neutraliza inyeccion de formulas. */
function escapeField(value: string | number): string {
  const text = String(value);
  // Si empieza como formula, anteponemos apostrofo para forzar texto plano.
  const sanitized =
    typeof value === "string" && FORMULA_START_RE.test(text)
      ? `'${text}`
      : text;
  return /[",\n]/.test(sanitized)
    ? `"${sanitized.replace(/"/g, '""')}"`
    : sanitized;
}

/** Convierte el corte del dia en CSV (montos en pesos enteros). */
export function dailyReportToCsv(report: DailyReport): string {
  const rows: (string | number)[][] = [
    ["Dia operativo", report.date],
    ["Total vendido", report.total],
    ...(report.period_start ? [["Periodo desde", report.period_start]] : []),
    ...(report.period_end ? [["Periodo hasta", report.period_end]] : []),
    [
      "Cierre",
      report.closed_at
        ? `Manual ${report.closed_at} por ${report.closed_by_name ?? ""}`
        : "Automatico 06:00",
    ],
    [],
    ["Por mesa", ""],
    ["Mesa", "Total"],
    ...report.by_table.map((row) => [`Mesa ${row.table_number}`, row.total]),
    [],
    ["Por producto", "", ""],
    ["Producto", "Cantidad", "Ingresos"],
    ...report.by_product.map((row) => [row.name, row.qty, row.revenue]),
    ...(report.pending_orders && report.pending_orders.length > 0
      ? [
          [],
          ["Mesas pendientes (no suman)", ""],
          ["Mesa", "Monto pendiente"],
          ...report.pending_orders.map(
            (row) => [`Mesa ${row.table_number}`, row.amount_due] as (string | number)[],
          ),
        ]
      : []),
  ];
  return rows.map((row) => row.map(escapeField).join(",")).join("\n");
}

/** Descarga un CSV con BOM para que Excel respete los acentos. */
export function downloadCsv(filename: string, csv: string): void {
  const blob = new Blob([`\uFEFF${csv}`], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
