"use client";

import React, { useEffect, useState } from "react";
import { Bus, Compass, CreditCard, MessageSquareCode } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface FutureStatusResponse {
  modules: {
    mod_8_bus: { enabled: boolean; name: string; phase: string; tables_ready: string[] };
    mod_17_finance: { enabled: boolean; name: string; phase: string; tables_ready: string[] };
    zalo_oa: { enabled: boolean; name: string; phase: string; adapter_ready: string };
  };
}

export default function AdminRoadmapPage() {
  const [data, setData] = useState<FutureStatusResponse | null>(null);

  useEffect(() => {
    apiRequest<FutureStatusResponse>("/api/v1/future/status")
      .then(setData)
      .catch(() => setData(null));
  }, []);

  return (
    <RoleShell workspace="admin" title="Lộ trình Backlog Đợt 4: Xe bus, Học phí VietQR & Zalo OA">
      <div className="space-y-6">
        <Card className="border-blue-200 bg-blue-50/50">
          <CardContent className="flex items-start gap-3 pt-5 text-sm text-blue-900">
            <Compass className="mt-0.5 h-5 w-5 shrink-0 text-blue-700" />
            <div>
              <p className="font-semibold">Đã chuẩn hóa Schema PostgreSQL & Feature Flags (An toàn mở rộng zero-downtime)</p>
              <p className="mt-1 text-blue-800">
                Theo Master Blueprint, 24 phân hệ cốt lõi vận hành chính thức trong Đợt 0–3. Hai phân hệ Đợt 4
                (Xe bus & Thu học phí Online) cùng Zalo OA đã được di trú bảng chờ & interface stub, bật/tắt bằng
                biến môi trường <code>ENABLE_BUS_MODULE</code>, <code>ENABLE_FINANCE_MODULE</code>,{" "}
                <code>ENABLE_ZALO_OA</code>.
              </p>
            </div>
          </CardContent>
        </Card>

        {data && (
          <div className="grid gap-5 md:grid-cols-3">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <Bus className="h-6 w-6 text-blue-700" />
                  <Badge tone={data.modules.mod_8_bus.enabled ? "success" : "neutral"}>
                    {data.modules.mod_8_bus.enabled ? "Đang bật" : "Đang tắt (Backlog Đợt 4)"}
                  </Badge>
                </div>
                <CardTitle className="pt-2">Module 8: Xe bus đưa đón</CardTitle>
                <CardDescription>{data.modules.mod_8_bus.name}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-xs text-slate-600">
                <p className="font-semibold text-slate-800">Bảng DB đã sẵn sàng (Alembic 0004):</p>
                <ul className="list-disc pl-4 space-y-1 font-mono">
                  {data.modules.mod_8_bus.tables_ready.map((t) => (
                    <li key={t}>{t}</li>
                  ))}
                </ul>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CreditCard className="h-6 w-6 text-emerald-700" />
                  <Badge tone={data.modules.mod_17_finance.enabled ? "success" : "neutral"}>
                    {data.modules.mod_17_finance.enabled ? "Đang bật" : "Đang tắt (Backlog Đợt 4)"}
                  </Badge>
                </div>
                <CardTitle className="pt-2">Module 17: Thu phí & VietQR</CardTitle>
                <CardDescription>{data.modules.mod_17_finance.name}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-xs text-slate-600">
                <p className="font-semibold text-slate-800">Bảng DB đã sẵn sàng (Alembic 0004):</p>
                <ul className="list-disc pl-4 space-y-1 font-mono">
                  {data.modules.mod_17_finance.tables_ready.map((t) => (
                    <li key={t}>{t}</li>
                  ))}
                </ul>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <MessageSquareCode className="h-6 w-6 text-amber-600" />
                  <Badge tone={data.modules.zalo_oa.enabled ? "success" : "neutral"}>
                    {data.modules.zalo_oa.enabled ? "Đang bật" : "Đang tắt (Backlog Đợt 4)"}
                  </Badge>
                </div>
                <CardTitle className="pt-2">Zalo OA ZNS Adapter</CardTitle>
                <CardDescription>{data.modules.zalo_oa.name}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-xs text-slate-600">
                <p className="font-semibold text-slate-800">Interface chờ kích hoạt:</p>
                <p className="font-mono">{data.modules.zalo_oa.adapter_ready}</p>
                <p>Chính sách: Kênh thông báo chính hiện tại là In-app Real-time + Web Push PWA (0đ).</p>
              </CardContent>
            </Card>
          </div>
        )}
      </div>
    </RoleShell>
  );
}
