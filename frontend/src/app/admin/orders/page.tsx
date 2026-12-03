"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Check, PackageCheck, ShoppingBag, XCircle } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatCurrencyVnd, formatDateVi } from "@/lib/utils";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatCard } from "@/components/shared/StatCard";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface OrderLine {
  id: string;
  item_name: string;
  sku: string;
  quantity: number;
  size_or_variant: string | null;
  unit_price_vnd: number;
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
  items: OrderLine[];
}

export default function AdminOrdersPage() {
  const [orders, setOrders] = useState<OrderRow[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    const q = statusFilter ? `?status=${statusFilter}` : "";
    const res = await apiRequest<{ items: OrderRow[] }>(`/api/v1/orders${q}`).catch(() => ({ items: [] }));
    setOrders(res.items);
  }, [statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  async function act(orderId: string, action: "approve" | "fulfill" | "cancel") {
    setError("");
    setNotice("");
    try {
      await apiRequest(`/api/v1/orders/${orderId}/${action}`, { method: "POST" });
      const msg =
        action === "approve"
          ? "Đã duyệt đơn và tự động ghi bút toán xuất kho bất biến (không tạo công nợ Mod 17)."
          : action === "fulfill"
          ? "Đã xác nhận bàn giao đồng phục/SGK cho học sinh."
          : "Đã hủy đơn (tự động ghi bút toán hoàn kho nếu đơn từng được duyệt).";
      setNotice(msg);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Thao tác thất bại.");
    }
  }

  const pendingCount = orders.filter((o) => o.status === "pending").length;
  const approvedCount = orders.filter((o) => o.status === "approved").length;

  return (
    <RoleShell workspace="admin" title="Module 19: Quản lý Đơn Đặt Đồng phục, SGK & Học cụ">
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <StatCard title="Tổng đơn hàng" value={orders.length} icon={ShoppingBag} tone="blue" />
          <StatCard title="Đơn chờ duyệt xuất kho" value={pendingCount} icon={Check} tone="amber" />
          <StatCard title="Đã duyệt chờ giao" value={approvedCount} icon={PackageCheck} tone="emerald" />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {["", "pending", "approved", "fulfilled", "cancelled"].map((st) => (
            <Button
              key={st || "all"}
              size="sm"
              variant={statusFilter === st ? "default" : "outline"}
              onClick={() => setStatusFilter(st)}
            >
              {st === "" ? "Tất cả" : st === "pending" ? "Chờ duyệt" : st === "approved" ? "Đã duyệt" : st === "fulfilled" ? "Đã giao" : "Đã hủy"}
            </Button>
          ))}
        </div>

        {notice && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            {notice}
          </div>
        )}
        {error && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}

        <Card>
          <CardHeader>
            <CardTitle>Danh sách đơn đặt hàng của Phụ huynh (Không phát sinh công nợ Mod 17)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {orders.map((o) => (
              <div key={o.id} className="rounded-xl border border-slate-200 p-4 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-mono text-sm font-bold text-slate-900">{o.order_code}</span>
                    <span className="mx-2 text-slate-300">•</span>
                    <span className="text-sm font-semibold text-slate-800">{o.student_name || "Học sinh"}</span>
                    <span className="ml-2 text-xs text-slate-500">({formatDateVi(o.created_at)})</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-bold text-blue-700">{formatCurrencyVnd(o.total_amount_vnd)}</span>
                    <StatusBadge status={o.status} />
                  </div>
                </div>
                <div className="flex flex-wrap gap-2 text-xs text-slate-600">
                  {o.items.map((it) => (
                    <span key={it.id} className="rounded-lg bg-slate-100 px-2.5 py-1">
                      {it.item_name} ({it.sku}) × <strong>{it.quantity}</strong>
                      {it.size_or_variant ? ` [${it.size_or_variant}]` : ""}
                    </span>
                  ))}
                </div>
                {o.notes && <p className="text-xs text-slate-500">Ghi chú: {o.notes}</p>}
                <div className="flex flex-wrap justify-end gap-2 pt-1">
                  {o.status === "pending" && (
                    <Button size="sm" onClick={() => void act(o.id, "approve")}>
                      <Check className="h-4 w-4" /> Duyệt & Xuất kho
                    </Button>
                  )}
                  {o.status === "approved" && (
                    <Button size="sm" onClick={() => void act(o.id, "fulfill")}>
                      <PackageCheck className="h-4 w-4" /> Xác nhận đã giao
                    </Button>
                  )}
                  {(o.status === "pending" || o.status === "approved") && (
                    <Button size="sm" variant="outline" onClick={() => void act(o.id, "cancel")}>
                      <XCircle className="h-4 w-4" /> Hủy đơn
                    </Button>
                  )}
                </div>
              </div>
            ))}
            {orders.length === 0 && (
              <p className="text-sm text-slate-500">Chưa có đơn hàng nào khớp bộ lọc.</p>
            )}
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
