export { cn } from "cn"

export function formatCOP(value: number): string {
  return new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP" }).format(value)
}

const BOGOTA_TZ = "America/Bogota"

/** Fecha (YYYY-MM-DD) del dia en curso en America/Bogota, no en la TZ del equipo. */
export function todayBogota(now: Date = new Date()): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: BOGOTA_TZ,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(now)
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? ""
  return `${get("year")}-${get("month")}-${get("day")}`
}

/** Hora de corte automatico del dia operativo (espejo de BUSINESS_DAY_CUTOFF_HOUR). */
export const BUSINESS_DAY_CUTOFF_HOUR = 6;

/**
 * Fecha (YYYY-MM-DD) del DIA OPERATIVO en curso en America/Bogota: antes de
 * la hora de corte (06:00) manda la noche anterior. Usar para los cortes.
 */
export function businessTodayBogota(
  now: Date = new Date(),
  cutoffHour: number = BUSINESS_DAY_CUTOFF_HOUR,
): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: BOGOTA_TZ,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    hourCycle: "h23",
  }).formatToParts(now)
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? ""
  const base = Date.UTC(Number(get("year")), Number(get("month")) - 1, Number(get("day")))
  const shifted = Number(get("hour")) < cutoffHour ? base - 86_400_000 : base
  return new Date(shifted).toISOString().slice(0, 10)
}

/**
 * El cierre manual desde la UI solo se ofrece para el dia operativo en curso,
 * abierto y con actividad (ventas pagadas o mesas pendientes). Evita cerrar
 * una tarde sin ventas y correr la noche siguiente al dia siguiente.
 */
export function canCloseBusinessDay(
  report:
    | {
        total: number;
        pending_orders?: unknown[];
        closed_at?: string | null;
      }
    | undefined,
  isCurrentBusinessDay: boolean,
): boolean {
  if (!report || !isCurrentBusinessDay || report.closed_at) return false;
  return report.total > 0 || (report.pending_orders?.length ?? 0) > 0;
}
