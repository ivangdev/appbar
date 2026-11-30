"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import MetricsTab from "./metrics";
import DailyReportTab from "./daily-report";

type Tab = "daily" | "metrics";

const tabs: { id: Tab; label: string }[] = [
  { id: "daily", label: "Corte" },
  { id: "metrics", label: "Metricas" },
];

export default function ReportPage() {
  const [tab, setTab] = useState<Tab>("daily");

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
        <h1 className="text-lg font-semibold">Reportes</h1>
        <div className="flex gap-1">
          {tabs.map((t) => (
            <Button
              key={t.id}
              size="sm"
              variant={tab === t.id ? "default" : "outline"}
              onClick={() => setTab(t.id)}
            >
              {t.label}
            </Button>
          ))}
        </div>
      </div>

      {tab === "daily" && <DailyReportTab />}
      {tab === "metrics" && <MetricsTab />}
    </div>
  );
}
