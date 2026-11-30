// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { TableFormDialog } from "@/components/tables/table-form-dialog";

// ResizeObserver no existe en jsdom; el popup de Base UI lo usa.
if (typeof globalThis.ResizeObserver === "undefined") {
  class FakeResizeObserver {
    observe(): void {}
    unobserve(): void {}
    disconnect(): void {}
  }
  vi.stubGlobal("ResizeObserver", FakeResizeObserver);
}

afterEach(() => {
  cleanup();
});

const button = (name: string): HTMLButtonElement =>
  screen.getByRole("button", { name }) as HTMLButtonElement;

describe("TableFormDialog", () => {
  it("deshabilita enviar sin numero", () => {
    render(
      <TableFormDialog
        open
        onOpenChange={() => {}}
        mode="create"
        title="Nueva mesa"
        submitLabel="Crear mesa"
        onSubmit={() => {}}
      />,
    );

    expect(button("Crear mesa").disabled).toBe(true);
  });

  it("envia numero y etiqueta al confirmar", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(
      <TableFormDialog
        open
        onOpenChange={() => {}}
        mode="create"
        title="Nueva mesa"
        submitLabel="Crear mesa"
        onSubmit={onSubmit}
      />,
    );

    await user.type(screen.getByLabelText("Número de mesa"), "5");
    await user.type(screen.getByLabelText("Etiqueta de la mesa"), "Terraza");
    await user.click(button("Crear mesa"));

    expect(onSubmit).toHaveBeenCalledWith({
      table_number: 5,
      label: "Terraza",
    });
  });

  it("reutilizar: prefija el numero y envia etiqueta vacia como null", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(
      <TableFormDialog
        open
        onOpenChange={() => {}}
        mode="create"
        title="Reutilizar mesa 7"
        submitLabel="Crear mesa"
        initialNumber="7"
        onSubmit={onSubmit}
      />,
    );

    const numberInput = screen.getByLabelText(
      "Número de mesa",
    ) as HTMLInputElement;
    expect(numberInput.value).toBe("7");
    await user.click(button("Crear mesa"));

    expect(onSubmit).toHaveBeenCalledWith({ table_number: 7, label: null });
  });

  it("editar: el numero queda bloqueado y solo envia la etiqueta", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(
      <TableFormDialog
        open
        onOpenChange={() => {}}
        mode="edit"
        title="Editar mesa 3"
        submitLabel="Guardar"
        initialNumber="3"
        initialLabel="Terraza"
        onSubmit={onSubmit}
      />,
    );

    const numberInput = screen.getByLabelText(
      "Número de mesa",
    ) as HTMLInputElement;
    expect(numberInput.disabled).toBe(true);
    const labelInput = screen.getByLabelText(
      "Etiqueta de la mesa",
    ) as HTMLInputElement;
    await user.clear(labelInput);
    await user.type(labelInput, "Ventana");
    await user.click(button("Guardar"));

    expect(onSubmit).toHaveBeenCalledWith({
      table_number: 3,
      label: "Ventana",
    });
  });

  it("muestra el error (ej. 409 numero en uso) cuando la API rechaza", () => {
    render(
      <TableFormDialog
        open
        onOpenChange={() => {}}
        mode="create"
        title="Nueva mesa"
        submitLabel="Crear mesa"
        error="El numero de mesa ya esta en uso entre las mesas activas"
        onSubmit={() => {}}
      />,
    );

    expect(
      screen.getByText(
        "El numero de mesa ya esta en uso entre las mesas activas",
      ),
    ).toBeTruthy();
  });

  it("mientras la mutacion esta pendiente muestra 'Procesando...' y deshabilita", () => {
    render(
      <TableFormDialog
        open
        onOpenChange={() => {}}
        mode="create"
        title="Nueva mesa"
        submitLabel="Crear mesa"
        initialNumber="2"
        pending
        onSubmit={() => {}}
      />,
    );

    expect(button("Procesando...").disabled).toBe(true);
  });
});
