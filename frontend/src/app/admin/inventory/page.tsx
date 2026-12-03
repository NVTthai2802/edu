"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, ArrowDownUp, Boxes, Package, Plus } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateVi } from "@/lib/utils";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatCard } from "@/components/shared/StatCard";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

interface WarehouseRow {
  id: string;
  code: string;
  name: string;
  warehouse_type: string;
}

interface BalanceRow {
  item_id: string;
  warehouse_id: string;
  warehouse_code: string;
  warehouse_name: string;
  sku: string;
  name: string;
  unit: string;
  current_stock: number;
  min_stock_level: number;
  is_low_stock: boolean;
}

interface LowStockAlert {
  item_id: string;
  warehouse_name: string;
  sku: string;
  name: string;
  unit: string;
  current_stock: number;
  min_stock_level: number;
  deficit: number;
}

interface MovementRow {
  id: string;
  warehouse_name: string;
  sku: string;
  item_name: string;
  movement_type: string;
  quantity: number;
  ref_order_id: string | null;
  reason: string;
  created_at: string;
}

export default function AdminInventoryPage() {
  const [warehouses, setWarehouses] = useState<WarehouseRow[]>([]);
  const [balances, setBalances] = useState<BalanceRow[]>([]);
  const [alerts, setAlerts] = useState<LowStockAlert[]>([]);
  const [movements, setMovements] = useState<MovementRow[]>([]);

  const [selectedItemId, setSelectedItemId] = useState("");
  const [movementType, setMovementType] = useState<"in" | "out" | "adjust">("in");
  const [quantity, setQuantity] = useState("10");
  const [reason, setReason] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    const [wh, bal, al, mov] = await Promise.all([
      apiRequest<{ items: WarehouseRow[] }>("/api/v1/inventory/warehouses").catch(() => ({ items: [] })),
      apiRequest<{ items: BalanceRow[] }>("/api/v1/inventory/balances").catch(() => ({ items: [] })),
      apiRequest<{ items: LowStockAlert[] }>("/api/v1/inventory/low-stock-alerts").catch(() => ({ items: [] })),
      apiRequest<{ items: MovementRow[] }>("/api/v1/inventory/movements").catch(() => ({ items: [] })),
    ]);
    setWarehouses(wh.items);
    setBalances(bal.items);
    setAlerts(al.items);
    setMovements(mov.items);
    if (bal.items.length > 0 && !selectedItemId) {
      setSelectedItemId(bal.items[0].item_id);
    }
  }, [selectedItemId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function submitMovement(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setNotice("");
    const target = balances.find((b) => b.item_id === selectedItemId);
    if (!target) return;
    try {
      const res = await apiRequest<{ new_balance: number }>("/api/v1/inventory/movements", {
        method: "POST",
        body: {
          warehouse_id: target.warehouse_id,
          item_id: target.item_id,
          movement_type: movementType,
          quantity: Number(quantity),
          unit_cost_vnd: 0,
          reason: reason.trim() || `Phiếu ${movementType.toUpperCase()} thủ công`,
        },
      });
      setReason("");
      setNotice(`Đã ghi sổ cái kho bất biến (${target.sku}). Tồn kho mới: ${res.new_balance} ${target.unit}.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể ghi phiếu kho.");
    }
  }

  return (
    <RoleShell workspace="admin" title="Module 20: Quản lý Đa kho Bất biến (Bếp ăn • Đồng phục/SGK • Y tế)">
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <StatCard title="Tổng số kho hoạt động" value={warehouses.length} icon={Boxes} tone="blue" />
          <StatCard title="Mã vật tư đang theo dõi" value={balances.length} icon={Package} tone="emerald" />
          <StatCard title="Cảnh báo tồn thấp" value={alerts.length} icon={AlertTriangle} tone="rose" />
        </div>

        {alerts.length > 0 && (
          <Card className="border-rose-200 bg-rose-50/70">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-rose-800">
                <AlertTriangle className="h-5 w-5" /> Cảnh báo vật tư chạm/dưới định mức ({alerts.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              {alerts.map((al) => (
                <div key={al.item_id} className="rounded-xl border border-rose-200 bg-white px-3 py-2 text-xs text-rose-900">
                  <strong>{al.name}</strong> ({al.sku}) — Còn <strong>{al.current_stock}</strong> {al.unit} (Định mức tối thiểu: {al.min_stock_level})
                </div>
              ))}
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Plus className="h-4 w-4 text-blue-700" /> Ghi phiếu Nhập / Xuất / Điều chỉnh (Append-only Ledger)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={submitMovement} className="grid gap-3 md:grid-cols-12">
              <div className="md:col-span-4">
                <label className="text-xs font-semibold text-slate-600">Mặt hàng / Kho</label>
                <select
                  value={selectedItemId}
                  onChange={(e) => setSelectedItemId(e.target.value)}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                >
                  {balances.map((b) => (
                    <option key={b.item_id} value={b.item_id}>
                      [{b.warehouse_code}] {b.sku} - {b.name} (Tồn: {b.current_stock})
                    </option>
                  ))}
                </select>
              </div>
              <div className="md:col-span-2">
                <label className="text-xs font-semibold text-slate-600">Loại bút toán</label>
                <select
                  value={movementType}
                  onChange={(e) => setMovementType(e.target.value as "in" | "out" | "adjust")}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                >
                  <option value="in">Nhập kho (+)</option>
                  <option value="out">Xuất kho (-)</option>
                  <option value="adjust">Kiểm kê (+/-)</option>
                </select>
              </div>
              <div className="md:col-span-2">
                <label className="text-xs font-semibold text-slate-600">Số lượng</label>
                <Input type="number" value={quantity} onChange={(e) => setQuantity(e.target.value)} required />
              </div>
              <div className="md:col-span-4 flex items-end gap-2">
                <div className="flex-1">
                  <label className="text-xs font-semibold text-slate-600">Lý do chứng từ</label>
                  <Input
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder="vd: Nhập thêm áo đồng phục đợt 2"
                    required
                  />
                </div>
                <Button type="submit">Ghi sổ</Button>
              </div>
            </form>
            {notice && <p className="mt-3 text-sm font-medium text-emerald-700">{notice}</p>}
            {error && <p className="mt-3 text-sm font-medium text-rose-600">{error}</p>}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Tồn kho thực tế theo công thức SUM(stock_movements)</CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-3">Kho</th>
                  <th className="py-2 pr-3">SKU</th>
                  <th className="py-2 pr-3">Tên vật tư</th>
                  <th className="py-2 pr-3">Định mức min</th>
                  <th className="py-2 pr-3">Tồn hiện tại</th>
                  <th className="py-2">Cảnh báo</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {balances.map((b) => (
                  <tr key={b.item_id}>
                    <td className="py-2 pr-3 text-xs text-slate-600">{b.warehouse_name}</td>
                    <td className="py-2 pr-3 font-mono text-xs">{b.sku}</td>
                    <td className="py-2 pr-3 font-medium text-slate-900">{b.name}</td>
                    <td className="py-2 pr-3">{b.min_stock_level} {b.unit}</td>
                    <td className="py-2 pr-3 font-bold text-slate-900">{b.current_stock} {b.unit}</td>
                    <td className="py-2">
                      {b.is_low_stock ? (
                        <Badge tone="danger">Cần nhập thêm</Badge>
                      ) : (
                        <Badge tone="success">Đủ tồn kho</Badge>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ArrowDownUp className="h-4 w-4 text-slate-600" /> Sổ cái Lịch sử Nhập/Xuất Bất biến (Không Sửa/Xóa)
            </CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-3">Thời gian</th>
                  <th className="py-2 pr-3">Kho</th>
                  <th className="py-2 pr-3">Vật tư</th>
                  <th className="py-2 pr-3">Loại</th>
                  <th className="py-2 pr-3">SL</th>
                  <th className="py-2">Diễn giải</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {movements.map((m) => (
                  <tr key={m.id}>
                    <td className="py-2 pr-3 text-xs text-slate-500">{formatDateVi(m.created_at)}</td>
                    <td className="py-2 pr-3 text-xs">{m.warehouse_name}</td>
                    <td className="py-2 pr-3 font-medium">{m.item_name} <span className="font-mono text-xs text-slate-500">({m.sku})</span></td>
                    <td className="py-2 pr-3">
                      <Badge tone={m.movement_type === "in" ? "success" : m.movement_type === "out" ? "danger" : "warning"}>
                        {m.movement_type.toUpperCase()}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3 font-bold">{m.quantity}</td>
                    <td className="py-2 text-slate-600">{m.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
