"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ShoppingBag, ShoppingCart, XCircle } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatCurrencyVnd, formatDateVi } from "@/lib/utils";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

interface CatalogItem {
  id: string;
  warehouse_name: string;
  sku: string;
  name: string;
  category: string;
  unit: string;
  unit_price_vnd: number;
  current_stock: number;
}

interface OrderRow {
  id: string;
  order_code: string;
  student_name: string | null;
  order_type: string;
  status: string;
  total_amount_vnd: number;
  notes: string | null;
  created_at: string;
  items: { id: string; item_name: string; sku: string; quantity: number; size_or_variant: string | null }[];
}

export default function ParentOrdersPage() {
  const { user } = useAuth();
  const childrenList = user?.children ?? [];
  const [selectedStudentId, setSelectedStudentId] = useState("");
  const [catalog, setCatalog] = useState<CatalogItem[]>([]);
  const [orders, setOrders] = useState<OrderRow[]>([]);

  const [selectedCatalogId, setSelectedCatalogId] = useState("");
  const [qty, setQty] = useState("1");
  const [sizeOrVariant, setSizeOrVariant] = useState("");
  const [notes, setNotes] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (childrenList.length > 0 && !selectedStudentId) {
      setSelectedStudentId(childrenList[0].id);
    }
  }, [childrenList, selectedStudentId]);

  const load = useCallback(async () => {
    const [catRes, ordRes] = await Promise.all([
      apiRequest<{ items: CatalogItem[] }>("/api/v1/orders/catalog").catch(() => ({ items: [] })),
      apiRequest<{ items: OrderRow[] }>("/api/v1/orders").catch(() => ({ items: [] })),
    ]);
    setCatalog(catRes.items);
    if (catRes.items.length > 0 && !selectedCatalogId) {
      setSelectedCatalogId(catRes.items[0].id);
    }
    setOrders(ordRes.items);
  }, [selectedCatalogId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function placeOrder(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedStudentId || !selectedCatalogId) return;
    setError("");
    setNotice("");
    const item = catalog.find((c) => c.id === selectedCatalogId);
    const orderType = item?.category === "books" ? "books" : item?.category === "supplies" ? "supplies" : "uniform";
    try {
      const created = await apiRequest<OrderRow>("/api/v1/orders", {
        method: "POST",
        body: {
          student_id: selectedStudentId,
          order_type: orderType,
          notes: notes.trim() || null,
          items: [
            {
              inventory_item_id: selectedCatalogId,
              quantity: Math.max(1, Number(qty)),
              size_or_variant: sizeOrVariant.trim() || null,
            },
          ],
        },
      });
      setNotes("");
      setSizeOrVariant("");
      setNotice(`Đã gửi đơn ${created.order_code}. Thủ kho sẽ duyệt & chuẩn bị giao cho bé.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể đặt hàng.");
    }
  }

  async function cancelOrder(orderId: string) {
    setError("");
    await apiRequest(`/api/v1/orders/${orderId}/cancel`, { method: "POST" });
    setNotice("Đã hủy đơn hàng đang chờ duyệt.");
    await load();
  }

  return (
    <RoleShell workspace="parent" title="Module 19: Đặt mua Đồng phục, Bộ SGK & Học cụ cho con">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShoppingCart className="h-5 w-5 text-blue-700" /> Tạo đơn đăng ký mới
            </CardTitle>
            <CardDescription>
              Đặt trực tiếp theo tồn kho thực tế tại trường (nhà trường liên hệ xác nhận, không tạo công nợ trực tuyến trong giai đoạn này).
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={placeOrder} className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-600">Chọn học sinh</label>
                <select
                  value={selectedStudentId}
                  onChange={(e) => setSelectedStudentId(e.target.value)}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                >
                  {childrenList.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.full_name} ({c.student_code})
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-600">Sản phẩm đồng phục / SGK</label>
                <select
                  value={selectedCatalogId}
                  onChange={(e) => setSelectedCatalogId(e.target.value)}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                >
                  {catalog.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} — {formatCurrencyVnd(c.unit_price_vnd)} (Kho còn {c.current_stock} {c.unit})
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-600">Số lượng</label>
                  <Input type="number" min={1} max={20} value={qty} onChange={(e) => setQty(e.target.value)} required />
                </div>
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-600">Cỡ / Phân loại</label>
                  <Input
                    value={sizeOrVariant}
                    onChange={(e) => setSizeOrVariant(e.target.value)}
                    placeholder="vd: Size M / Lớp 3"
                  />
                </div>
              </div>
              <div className="flex items-end gap-2">
                <div className="flex-1 space-y-1.5">
                  <label className="text-xs font-semibold text-slate-600">Ghi chú giao nhận</label>
                  <Input
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="vd: Nhờ GVCN gửi vào cặp bé"
                  />
                </div>
                <Button type="submit" disabled={!selectedStudentId || !selectedCatalogId}>
                  <ShoppingBag className="h-4 w-4" /> Đặt hàng
                </Button>
              </div>
            </form>
            {notice && <p className="mt-3 text-sm font-medium text-emerald-700">{notice}</p>}
            {error && <p className="mt-3 text-sm font-medium text-rose-600">{error}</p>}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Đơn hàng đã gửi ({orders.length})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {orders.map((o) => (
              <div key={o.id} className="rounded-xl border border-slate-200 p-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-mono font-bold text-slate-900">{o.order_code}</span>
                    <span className="ml-2 text-xs text-slate-500">
                      Bé {o.student_name} • {formatDateVi(o.created_at)}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-bold text-blue-700">{formatCurrencyVnd(o.total_amount_vnd)}</span>
                    <StatusBadge status={o.status} />
                  </div>
                </div>
                <div className="flex flex-wrap gap-2 text-xs text-slate-600">
                  {o.items.map((it) => (
                    <span key={it.id} className="rounded-lg bg-slate-100 px-2.5 py-1">
                      {it.item_name} × <strong>{it.quantity}</strong>
                      {it.size_or_variant ? ` (${it.size_or_variant})` : ""}
                    </span>
                  ))}
                </div>
                {o.status === "pending" && (
                  <div className="flex justify-end">
                    <Button size="sm" variant="outline" onClick={() => void cancelOrder(o.id)}>
                      <XCircle className="h-4 w-4" /> Hủy đơn chờ duyệt
                    </Button>
                  </div>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
