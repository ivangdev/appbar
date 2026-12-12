"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ConfirmButton } from "@/components/confirm-button";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import {
  apiError,
  categoriesApi,
  productsApi,
  reportsApi,
  tablesApi,
  usersApi,
} from "@/lib/api";
import type { BarTable, Category, ProductAdmin, User } from "@/lib/types";
import { formatCOP } from "@/lib/utils";
import {
  TABLE_STATUS_LABELS,
  tableStatusVariant,
} from "@/lib/status";

type Tab = "categories" | "products" | "inventory" | "tables" | "users";

const tabs: { id: Tab; label: string }[] = [
  { id: "categories", label: "Categorias" },
  { id: "products", label: "Productos" },
  { id: "inventory", label: "Inventario" },
  { id: "tables", label: "Mesas" },
  { id: "users", label: "Usuarios" },
];

export default function AdminPage() {
  const [tab, setTab] = useState<Tab>("categories");
  const [error, setError] = useState<string | null>(null);

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-lg font-semibold">Administracion</h1>
      <div className="flex gap-1 overflow-x-auto pb-1">
        {tabs.map((t) => (
          <Button
            key={t.id}
            variant={tab === t.id ? "default" : "outline"}
            size="sm"
            className="shrink-0"
            onClick={() => {
              setTab(t.id);
              setError(null);
            }}
          >
            {t.label}
          </Button>
        ))}
      </div>
      {error && (
        <p className="rounded border border-destructive/20 bg-destructive/10 p-2 text-sm text-destructive">
          {error}
        </p>
      )}
      {tab === "categories" && <Categories onError={setError} />}
      {tab === "products" && <Products onError={setError} />}
      {tab === "inventory" && <Inventory onError={setError} />}
      {tab === "tables" && <Tables onError={setError} />}
      {tab === "users" && <UsersTab onError={setError} />}
    </div>
  );
}

function Categories({ onError }: { onError: (e: string | null) => void }) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [sortOrder, setSortOrder] = useState("0");
  const [editing, setEditing] = useState<Category | null>(null);
  const [draft, setDraft] = useState({ name: "", sort_order: "0" });

  const { data = [] } = useQuery({
    queryKey: ["categories"],
    queryFn: () => categoriesApi.list(),
  });
  const invalidate = () => qc.invalidateQueries({ queryKey: ["categories"] });

  const create = useMutation({
    mutationFn: () =>
      categoriesApi.create({ name, sort_order: Number(sortOrder) || 0 }),
    onSuccess: () => {
      setName("");
      setSortOrder("0");
      onError(null);
      void invalidate();
    },
    onError: (e) => onError(apiError(e)),
  });
  const update = useMutation({
    mutationFn: ({
      id,
      body,
    }: {
      id: string;
      body: { name?: string; sort_order?: number; is_active?: boolean };
    }) => categoriesApi.update(id, body),
    onSuccess: () => {
      setEditing(null);
      onError(null);
      void invalidate();
    },
    onError: (e) => onError(apiError(e)),
  });
  const remove = useMutation({
    mutationFn: (id: string) => categoriesApi.remove(id),
    onSuccess: () => {
      onError(null);
      void invalidate();
    },
    onError: (e) => onError(apiError(e)),
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Categorias</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div className="flex items-end gap-2">
          <Input
            placeholder="Nombre"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <Input
            type="number"
            min={0}
            placeholder="Orden"
            className="w-24"
            value={sortOrder}
            onChange={(e) => setSortOrder(e.target.value)}
          />
          <Button onClick={() => create.mutate()} disabled={!name}>
            Agregar
          </Button>
        </div>

        {data.map((c) => (
          <div
            key={c.id}
            className="flex flex-col gap-2 border-b border-border py-2"
          >
            {editing?.id === c.id ? (
              <div className="flex flex-wrap items-end gap-2">
                <Input
                  value={draft.name}
                  onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                />
                <Input
                  type="number"
                  min={0}
                  className="w-24"
                  value={draft.sort_order}
                  onChange={(e) =>
                    setDraft({ ...draft, sort_order: e.target.value })
                  }
                />
                <Button
                  size="sm"
                  onClick={() =>
                    update.mutate({
                      id: c.id,
                      body: {
                        name: draft.name,
                        sort_order: Number(draft.sort_order) || 0,
                      },
                    })
                  }
                >
                  Guardar
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setEditing(null)}
                >
                  Cancelar
                </Button>
              </div>
            ) : (
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="flex items-center gap-2">
                  {c.name}
                  <span className="text-xs text-muted-foreground">
                    orden {c.sort_order}
                  </span>
                  {!c.is_active && <Badge variant="cancelled">inactiva</Badge>}
                </span>
                <div className="flex gap-1">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setEditing(c);
                      setDraft({
                        name: c.name,
                        sort_order: String(c.sort_order),
                      });
                    }}
                  >
                    Editar
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      update.mutate({
                        id: c.id,
                        body: { is_active: !c.is_active },
                      })
                    }
                  >
                    {c.is_active ? "Desactivar" : "Reactivar"}
                  </Button>
                  <ConfirmButton
                    size="sm"
                    title="Eliminar categoria"
                    description="Se ocultara del catalogo (soft-delete). Puedes reactivarla despues."
                    confirmLabel="Eliminar"
                    onConfirm={async () => {
                      await remove.mutateAsync(c.id);
                    }}
                  >
                    Eliminar
                  </ConfirmButton>
                </div>
              </div>
            )}
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

function Products({ onError }: { onError: (e: string | null) => void }) {
  const qc = useQueryClient();
  const { data: categories = [] } = useQuery({
    queryKey: ["categories"],
    queryFn: () => categoriesApi.list(),
  });
  const { data: products = [] } = useQuery({
    queryKey: ["products"],
    queryFn: () => productsApi.listAdmin(),
  });
  const [form, setForm] = useState({
    name: "",
    category_id: "",
    price: "",
    cost: "",
    sku: "",
    stock: "",
    min_stock: "0",
  });
  const [editing, setEditing] = useState<ProductAdmin | null>(null);
  const [draft, setDraft] = useState({
    name: "",
    category_id: "",
    price: "",
    cost: "",
    sku: "",
    stock: "",
    min_stock: "0",
  });

  const invalidate = () => qc.invalidateQueries({ queryKey: ["products"] });
  const create = useMutation({
    mutationFn: () =>
      productsApi.create({
        name: form.name,
        category_id: form.category_id,
        price: Number(form.price),
        cost: form.cost ? Number(form.cost) : undefined,
        sku: form.sku || null,
        stock: form.stock.trim() === "" ? null : Number(form.stock),
        min_stock: Number(form.min_stock || 0),
      }),
    onSuccess: () => {
      setForm({
        name: "",
        category_id: "",
        price: "",
        cost: "",
        sku: "",
        stock: "",
        min_stock: "0",
      });
      onError(null);
      void invalidate();
    },
    onError: (e) => onError(apiError(e)),
  });
  const update = useMutation({
    mutationFn: ({
      id,
      body,
    }: {
      id: string;
      body: {
        name?: string;
        category_id?: string;
        price?: number;
        cost?: number;
        sku?: string | null;
        stock?: number | null;
        min_stock?: number;
        is_active?: boolean;
      };
    }) => productsApi.update(id, body),
    onSuccess: () => {
      setEditing(null);
      onError(null);
      void invalidate();
    },
    onError: (e) => onError(apiError(e)),
  });
  const remove = useMutation({
    mutationFn: (id: string) => productsApi.remove(id),
    onSuccess: () => {
      onError(null);
      void invalidate();
    },
    onError: (e) => onError(apiError(e)),
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Productos</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 md:grid-cols-4 lg:grid-cols-8">
          <Input
            placeholder="Nombre"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
          />
          <Select
            value={form.category_id}
            aria-label="Categoria"
            onChange={(e) => setForm({ ...form, category_id: e.target.value })}
          >
            <option value="">Categoria...</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </Select>
          <Input
            type="number"
            placeholder="Precio"
            value={form.price}
            onChange={(e) => setForm({ ...form, price: e.target.value })}
          />
          <Input
            type="number"
            placeholder="Costo (admin)"
            value={form.cost}
            onChange={(e) => setForm({ ...form, cost: e.target.value })}
          />
          <Input
            placeholder="SKU"
            value={form.sku}
            onChange={(e) =>
              setForm({ ...form, sku: e.target.value.toUpperCase() })
            }
          />
          <Input
            type="number"
            placeholder="Stock (vacio = no controlar)"
            value={form.stock}
            onChange={(e) => setForm({ ...form, stock: e.target.value })}
          />
          <Input
            type="number"
            placeholder="Stock minimo"
            value={form.min_stock}
            onChange={(e) => setForm({ ...form, min_stock: e.target.value })}
          />
          <Button
            onClick={() => create.mutate()}
            disabled={!form.name || !form.category_id || !form.price}
          >
            Agregar
          </Button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[48rem] text-sm">
            <thead>
              <tr className="border-b border-border text-left text-muted-foreground">
                <th className="py-1.5">Nombre</th>
                <th className="py-1.5">Categoria</th>
                <th className="py-1.5">Precio</th>
                <th className="py-1.5">Costo</th>
                <th className="py-1.5">SKU</th>
                <th className="py-1.5">Stock</th>
                <th className="py-1.5">Min.</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {products.map((p) => (
                <tr key={p.id} className="border-b border-border align-top">
                  {editing?.id === p.id ? (
                    <>
                      <td className="py-2">
                        <Input
                          value={draft.name}
                          onChange={(e) =>
                            setDraft({ ...draft, name: e.target.value })
                          }
                        />
                      </td>
                      <td className="py-2">
                        <Select
                          value={draft.category_id}
                          aria-label="Categoria"
                          onChange={(e) =>
                            setDraft({ ...draft, category_id: e.target.value })
                          }
                        >
                          {categories.map((c) => (
                            <option key={c.id} value={c.id}>
                              {c.name}
                            </option>
                          ))}
                        </Select>
                      </td>
                      <td className="py-2">
                        <Input
                          type="number"
                          value={draft.price}
                          onChange={(e) =>
                            setDraft({ ...draft, price: e.target.value })
                          }
                        />
                      </td>
                      <td className="py-2">
                        <Input
                          type="number"
                          value={draft.cost}
                          onChange={(e) =>
                            setDraft({ ...draft, cost: e.target.value })
                          }
                        />
                      </td>
                      <td className="py-2">
                        <Input
                          value={draft.sku}
                          onChange={(e) =>
                            setDraft({
                              ...draft,
                              sku: e.target.value.toUpperCase(),
                            })
                          }
                        />
                      </td>
                      <td className="py-2">
                        <Input
                          type="number"
                          value={draft.stock}
                          onChange={(e) =>
                            setDraft({ ...draft, stock: e.target.value })
                          }
                        />
                      </td>
                      <td className="py-2">
                        <Input
                          type="number"
                          value={draft.min_stock}
                          onChange={(e) =>
                            setDraft({ ...draft, min_stock: e.target.value })
                          }
                        />
                      </td>
                      <td className="py-2 text-right">
                        <div className="flex justify-end gap-1">
                          <Button
                            size="sm"
                            onClick={() =>
                              update.mutate({
                                id: p.id,
                                body: {
                                  name: draft.name,
                                  category_id: draft.category_id,
                                  price: Number(draft.price),
                                  cost: Number(draft.cost || 0),
                                  sku: draft.sku || null,
                                  stock:
                                    draft.stock.trim() === ""
                                      ? null
                                      : Number(draft.stock),
                                  min_stock: Number(draft.min_stock || 0),
                                },
                              })
                            }
                          >
                            Guardar
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => setEditing(null)}
                          >
                            Cancelar
                          </Button>
                        </div>
                      </td>
                    </>
                  ) : (
                    <>
                      <td className="py-1.5">
                        <span className="flex items-center gap-2">
                          {p.name}
                          {!p.is_active && (
                            <Badge variant="cancelled">inactivo</Badge>
                          )}
                          {p.is_low_stock && (
                            <Badge variant="destructive">bajo</Badge>
                          )}
                        </span>
                      </td>
                      <td className="py-1.5 text-muted-foreground">
                        {categories.find((c) => c.id === p.category_id)?.name ??
                          "—"}
                      </td>
                      <td className="py-1.5">{formatCOP(p.price)}</td>
                      <td className="py-1.5">
                        {p.cost != null ? formatCOP(p.cost) : "—"}
                      </td>
                      <td className="py-1.5 text-muted-foreground">
                        {p.sku ?? "—"}
                      </td>
                      <td className="py-1.5 text-muted-foreground">
                        {p.stock != null ? p.stock : "—"}
                      </td>
                      <td className="py-1.5 text-muted-foreground">
                        {p.min_stock}
                      </td>
                      <td className="py-1.5 text-right">
                        <div className="flex justify-end gap-1">
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => {
                              setEditing(p);
                              setDraft({
                                name: p.name,
                                category_id: p.category_id ?? "",
                                price: String(p.price),
                                cost: String(p.cost ?? 0),
                                sku: p.sku ?? "",
                                stock: p.stock != null ? String(p.stock) : "",
                                min_stock: String(p.min_stock ?? 0),
                              });
                            }}
                          >
                            Editar
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() =>
                              update.mutate({
                                id: p.id,
                                body: { is_active: !p.is_active },
                              })
                            }
                          >
                            {p.is_active ? "Desactivar" : "Reactivar"}
                          </Button>
                          <ConfirmButton
                            size="sm"
                            title="Eliminar producto"
                            description="Se ocultara del catalogo (soft-delete). Puedes reactivarlo despues."
                            confirmLabel="Eliminar"
                            onConfirm={async () => {
                              await remove.mutateAsync(p.id);
                            }}
                          >
                            Eliminar
                          </ConfirmButton>
                        </div>
                      </td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

function Inventory({ onError }: { onError: (e: string | null) => void }) {
  const { data = [], isLoading } = useQuery({
    queryKey: ["low-stock"],
    queryFn: () => reportsApi.lowStock(),
    meta: {
      onError: (e: Error) => onError(apiError(e)),
    },
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Alertas de stock bajo</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {isLoading ? (
          <p className="text-sm text-muted-foreground">Cargando...</p>
        ) : data.length === 0 ? (
          <p className="text-sm text-success">
            No hay productos con stock bajo.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[24rem] text-sm">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="py-1.5">Producto</th>
                  <th className="py-1.5">Categoria</th>
                  <th className="py-1.5">Stock</th>
                  <th className="py-1.5">Minimo</th>
                </tr>
              </thead>
              <tbody>
                {data.map((p) => (
                  <tr key={p.id} className="border-b border-border">
                    <td className="py-1.5 font-medium">{p.name}</td>
                    <td className="py-1.5 text-muted-foreground">
                      {p.category_name}
                    </td>
                    <td className="py-1.5 text-destructive">{p.stock}</td>
                    <td className="py-1.5 text-muted-foreground">
                      {p.min_stock}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function Tables({ onError }: { onError: (e: string | null) => void }) {
  const qc = useQueryClient();
  const [view, setView] = useState<"active" | "archived">("active");
  const showArchived = view === "archived";
  const { data = [] } = useQuery({
    queryKey: ["tables", showArchived],
    queryFn: () => tablesApi.list(showArchived),
  });
  const [number, setNumber] = useState("");
  const [label, setLabel] = useState("");
  const [editing, setEditing] = useState<BarTable | null>(null);
  const [draftLabel, setDraftLabel] = useState("");

  const invalidate = () => qc.invalidateQueries({ queryKey: ["tables"] });
  const create = useMutation({
    mutationFn: () =>
      tablesApi.create({ table_number: Number(number), label: label || null }),
    onSuccess: () => {
      setNumber("");
      setLabel("");
      onError(null);
      void invalidate();
    },
    onError: (e) => onError(apiError(e)),
  });
  const update = useMutation({
    mutationFn: ({ id, value }: { id: string; value: string | null }) =>
      tablesApi.update(id, { label: value }),
    onSuccess: () => {
      setEditing(null);
      onError(null);
      void invalidate();
    },
    onError: (e) => onError(apiError(e)),
  });
  const archive = useMutation({
    mutationFn: (id: string) => tablesApi.archive(id),
    onSuccess: () => {
      onError(null);
      void invalidate();
    },
    onError: (e) => onError(apiError(e)),
  });
  const remove = useMutation({
    mutationFn: (id: string) => tablesApi.remove(id),
    onSuccess: () => {
      onError(null);
      void invalidate();
    },
    onError: (e) => onError(apiError(e)),
  });

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
          <CardTitle>Mesas</CardTitle>
          <div className="flex gap-1">
            <Button
              size="sm"
              variant={view === "active" ? "default" : "outline"}
              onClick={() => setView("active")}
            >
              Activas
            </Button>
            <Button
              size="sm"
              variant={view === "archived" ? "default" : "outline"}
              onClick={() => setView("archived")}
            >
              Archivadas
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {!showArchived && (
          <div className="flex items-end gap-2">
            <Input
              type="number"
              placeholder="Numero"
              value={number}
              onChange={(e) => setNumber(e.target.value)}
            />
            <Input
              placeholder="Etiqueta (opcional)"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
            />
            <Button onClick={() => create.mutate()} disabled={!number}>
              Agregar
            </Button>
          </div>
        )}
        {data.map((t) => (
          <div
            key={t.id}
            className="flex flex-wrap items-center justify-between gap-2 border-b border-border py-1.5"
          >
            {editing?.id === t.id ? (
              <div className="flex flex-1 items-center gap-2">
                <span className="text-sm">Mesa {t.table_number}</span>
                <Input
                  value={draftLabel}
                  placeholder="Etiqueta"
                  onChange={(e) => setDraftLabel(e.target.value)}
                />
                <Button
                  size="sm"
                  onClick={() =>
                    update.mutate({ id: t.id, value: draftLabel || null })
                  }
                >
                  Guardar
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setEditing(null)}
                >
                  Cancelar
                </Button>
              </div>
            ) : (
              <>
                <span>
                  Mesa {t.table_number}{" "}
                  {t.label && (
                    <span className="text-muted-foreground">· {t.label}</span>
                  )}
                  <Badge className="ml-2" variant={tableStatusVariant(t.status)}>
                    {TABLE_STATUS_LABELS[t.status]}
                  </Badge>
                  {!t.is_active && (
                    <Badge className="ml-2" variant="secondary">
                      archivada
                    </Badge>
                  )}
                </span>
                <div className="flex gap-1">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setEditing(t);
                      setDraftLabel(t.label ?? "");
                    }}
                  >
                    Editar
                  </Button>
                  {t.is_active && t.status === "free" && (
                    <ConfirmButton
                      size="sm"
                      title="Cerrar mesa"
                      description="La mesa se archivara y su numero quedara libre para reutilizar."
                      confirmLabel="Cerrar mesa"
                      onConfirm={async () => {
                        await archive.mutateAsync(t.id);
                      }}
                    >
                      Cerrar
                    </ConfirmButton>
                  )}
                  <ConfirmButton
                    size="sm"
                    title="Eliminar mesa"
                    description="Solo se puede eliminar una mesa sin ordenes asociadas."
                    confirmLabel="Eliminar"
                    onConfirm={async () => {
                      await remove.mutateAsync(t.id);
                    }}
                  >
                    Eliminar
                  </ConfirmButton>
                </div>
              </>
            )}
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

function UsersTab({ onError }: { onError: (e: string | null) => void }) {
  const qc = useQueryClient();
  const { data = [] } = useQuery({
    queryKey: ["users"],
    queryFn: () => usersApi.list(),
  });
  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    role: "waiter",
  });
  const [editing, setEditing] = useState<User | null>(null);
  const [draft, setDraft] = useState({
    name: "",
    email: "",
    role: "waiter",
    password: "",
  });

  const invalidate = () => qc.invalidateQueries({ queryKey: ["users"] });
  const create = useMutation({
    mutationFn: () => usersApi.create(form),
    onSuccess: () => {
      setForm({ name: "", email: "", password: "", role: "waiter" });
      onError(null);
      void invalidate();
    },
    onError: (e) => onError(apiError(e)),
  });
  const update = useMutation({
    mutationFn: ({
      id,
      body,
    }: {
      id: string;
      body: {
        name?: string;
        email?: string;
        role?: string;
        is_active?: boolean;
        password?: string;
      };
    }) => usersApi.update(id, body),
    onSuccess: () => {
      setEditing(null);
      onError(null);
      void invalidate();
    },
    onError: (e) => onError(apiError(e)),
  });
  const remove = useMutation({
    mutationFn: (id: string) => usersApi.remove(id),
    onSuccess: () => {
      onError(null);
      void invalidate();
    },
    onError: (e) => onError(apiError(e)),
  });
  const [resetInfo, setResetInfo] = useState<{
    name: string;
    code: string;
    expiresAt: string;
  } | null>(null);
  const [copied, setCopied] = useState(false);
  const resetCode = useMutation({
    mutationFn: (u: User) => usersApi.createResetCode(u.id),
    onSuccess: (data, u) => {
      onError(null);
      setCopied(false);
      setResetInfo({ name: u.name, code: data.code, expiresAt: data.expires_at });
    },
    onError: (e) => onError(apiError(e)),
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Usuarios</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 md:grid-cols-5">
          <Input
            placeholder="Nombre"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
          />
          <Input
            type="email"
            placeholder="Email"
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
          />
          <Input
            type="password"
            placeholder="Contraseña"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
          />
          <Select
            value={form.role}
            aria-label="Rol"
            onChange={(e) => setForm({ ...form, role: e.target.value })}
          >
            <option value="waiter">Mesero</option>
            <option value="admin">Admin</option>
          </Select>
          <Button
            onClick={() => create.mutate()}
            disabled={!form.name || !form.email || !form.password}
          >
            Agregar
          </Button>
        </div>
        {data.map((u) => (
          <div
            key={u.id}
            className="flex flex-wrap items-center justify-between gap-2 border-b border-border py-1.5"
          >
            {editing?.id === u.id ? (
              <div className="flex flex-1 flex-wrap items-center gap-2">
                <Input
                  className="max-w-40"
                  value={draft.name}
                  onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                />
                <Input
                  className="max-w-56"
                  type="email"
                  value={draft.email}
                  onChange={(e) =>
                    setDraft({ ...draft, email: e.target.value })
                  }
                />
                <Select
                  className="max-w-32"
                  value={draft.role}
                  aria-label="Rol"
                  onChange={(e) => setDraft({ ...draft, role: e.target.value })}
                >
                  <option value="waiter">Mesero</option>
                  <option value="admin">Admin</option>
                </Select>
                <Input
                  className="max-w-48"
                  type="password"
                  placeholder="Nueva password (opcional)"
                  value={draft.password}
                  onChange={(e) =>
                    setDraft({ ...draft, password: e.target.value })
                  }
                />
                <Button
                  size="sm"
                  onClick={() =>
                    update.mutate({
                      id: u.id,
                      body: {
                        name: draft.name,
                        email: draft.email,
                        role: draft.role,
                        ...(draft.password ? { password: draft.password } : {}),
                      },
                    })
                  }
                >
                  Guardar
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setEditing(null)}
                >
                  Cancelar
                </Button>
              </div>
            ) : (
              <>
                <span>
                  {u.name}{" "}
                  <span className="text-muted-foreground">
                    · {u.email} · {u.role}
                  </span>
                  {!u.is_active && (
                    <Badge className="ml-2" variant="cancelled">
                      inactivo
                    </Badge>
                  )}
                </span>
                <div className="flex gap-1">
                  {u.is_active && (
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={resetCode.isPending}
                      onClick={() => resetCode.mutate(u)}
                    >
                      Código
                    </Button>
                  )}
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setEditing(u);
                      setDraft({
                        name: u.name,
                        email: u.email,
                        role: u.role,
                        password: "",
                      });
                    }}
                  >
                    Editar
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      update.mutate({
                        id: u.id,
                        body: { is_active: !u.is_active },
                      })
                    }
                  >
                    {u.is_active ? "Desactivar" : "Activar"}
                  </Button>
                  <ConfirmButton
                    size="sm"
                    title="Desactivar usuario"
                    description="El usuario no podra iniciar sesion. Puedes reactivarlo despues."
                    confirmLabel="Desactivar"
                    onConfirm={async () => {
                      await remove.mutateAsync(u.id);
                    }}
                  >
                    Eliminar
                  </ConfirmButton>
                </div>
              </>
            )}
          </div>
        ))}

        <Dialog
          open={resetInfo !== null}
          onOpenChange={(value) => {
            if (!value) setResetInfo(null);
          }}
        >
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Código de recuperación</DialogTitle>
              <DialogDescription>
                Dicta este código a {resetInfo?.name}. Lo ingresa en la
                pantalla de login («¿Olvidaste tu contraseña?») junto con su
                email para fijar su contraseña nueva. Vence a las{" "}
                {resetInfo
                  ? new Date(resetInfo.expiresAt).toLocaleString("es-CO", {
                      timeZone: "America/Bogota",
                      hour: "2-digit",
                      minute: "2-digit",
                    })
                  : ""}
                {" "}y solo sirve una vez.
              </DialogDescription>
            </DialogHeader>
            <p className="text-center font-mono text-4xl tracking-[0.3em]">
              {resetInfo?.code}
            </p>
            <DialogFooter>
              <Button
                variant="outline"
                onClick={async () => {
                  if (!resetInfo) return;
                  try {
                    await navigator.clipboard.writeText(resetInfo.code);
                    setCopied(true);
                  } catch {
                    setCopied(false);
                  }
                }}
              >
                {copied ? "¡Copiado!" : "Copiar código"}
              </Button>
              <Button onClick={() => setResetInfo(null)}>Cerrar</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </CardContent>
    </Card>
  );
}
