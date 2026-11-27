import { describe, expect, it } from "vitest";

import { clampedPayQuantity, payAmount, pendingQuantity } from "@/lib/payment";

const item = {
  quantity: 3,
  paid_quantity: 1,
  unit_price: 5000,
};

describe("pendingQuantity", () => {
  it("resta lo ya pagado", () => {
    expect(pendingQuantity(item)).toBe(2);
  });

  it("nunca es negativo", () => {
    expect(pendingQuantity({ ...item, paid_quantity: 5 })).toBe(0);
  });
});

describe("clampedPayQuantity", () => {
  it("por defecto abona todo lo pendiente", () => {
    expect(clampedPayQuantity(item, undefined)).toBe(2);
  });

  it("acota por abajo a 1", () => {
    expect(clampedPayQuantity(item, 0)).toBe(1);
    expect(clampedPayQuantity(item, -3)).toBe(1);
  });

  it("acota por arriba al pendiente", () => {
    expect(clampedPayQuantity(item, 99)).toBe(2);
  });

  it("respeta un valor valido intermedio", () => {
    expect(clampedPayQuantity(item, 1)).toBe(1);
  });

  it("con nada pendiente devuelve 0 (boton deshabilitado)", () => {
    const paid = { ...item, paid_quantity: 3 };
    expect(clampedPayQuantity(paid, 1)).toBe(0);
    expect(clampedPayQuantity(paid, undefined)).toBe(0);
  });

  it("ignora entradas no numericas del input", () => {
    expect(clampedPayQuantity(item, Number("abc"))).toBe(2);
  });
});

describe("payAmount", () => {
  it("multiplica precio unitario por cantidad (COP enteros)", () => {
    expect(payAmount(item, 2)).toBe(10000);
    expect(payAmount(item, 1)).toBe(5000);
  });

  it("no produce montos negativos", () => {
    expect(payAmount(item, -1)).toBe(0);
  });
});
