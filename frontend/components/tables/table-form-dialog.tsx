"use client";

// Formulario unificado del tablero de mesas: crear, reutilizar y editar
// etiqueta (PDR ux_ui.table_management_ux). Targets >= 44 px, foco visible,
// etiquetas en espanol y error 409 visible dentro del dialogo.
import { useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input, Label } from "@/components/ui/input";

export type TableFormMode = "create" | "edit";

export interface TableFormValues {
  table_number: number;
  label: string | null;
}

interface TableFormDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  mode: TableFormMode;
  title: string;
  description?: string;
  submitLabel: string;
  initialNumber?: string;
  initialLabel?: string;
  pending?: boolean;
  error?: string | null;
  onSubmit: (values: TableFormValues) => void | Promise<void>;
}

const MIN_H_44 = "min-h-11"; // target tactil 44 px (HIG/Material)

export function TableFormDialog({
  open,
  onOpenChange,
  mode,
  title,
  description,
  submitLabel,
  initialNumber = "",
  initialLabel = "",
  pending = false,
  error = null,
  onSubmit,
}: TableFormDialogProps) {
  const [number, setNumber] = useState(initialNumber);
  const [label, setLabel] = useState(initialLabel);
  // El estado inicial viene de props: el padre remonta el dialogo (key de
  // sesion) cada vez que lo abre, asi no hace falta resetear con efectos.

  const parsed = Number(number);
  const isValidNumber =
    number.trim() !== "" &&
    Number.isInteger(parsed) &&
    parsed >= 1 &&
    parsed <= 999;
  const canSubmit = isValidNumber && !pending;

  const submit = async () => {
    if (!canSubmit) return;
    await onSubmit({ table_number: parsed, label: label.trim() || null });
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          {description && <DialogDescription>{description}</DialogDescription>}
        </DialogHeader>
        <div className="flex flex-col gap-3">
          <div className="flex flex-col gap-1">
            <Label htmlFor="table-form-number">Número de mesa</Label>
            <Input
              id="table-form-number"
              aria-label="Número de mesa"
              type="number"
              min={1}
              max={999}
              inputMode="numeric"
              placeholder="Ej. 5"
              value={number}
              disabled={mode === "edit"}
              onChange={(e) => setNumber(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") void submit();
              }}
            />
          </div>
          <div className="flex flex-col gap-1">
            <Label htmlFor="table-form-label">Etiqueta de la mesa</Label>
            <Input
              id="table-form-label"
              aria-label="Etiqueta de la mesa"
              placeholder="Ej. Terraza 3 (opcional)"
              maxLength={80}
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") void submit();
              }}
            />
          </div>
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
        </div>
        <DialogFooter>
          <Button
            variant="outline"
            className={MIN_H_44}
            onClick={() => onOpenChange(false)}
          >
            Cancelar
          </Button>
          <Button
            className={MIN_H_44}
            disabled={!canSubmit}
            onClick={() => void submit()}
          >
            {pending ? "Procesando..." : submitLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
