"use client";

import React, { useEffect, useState } from "react";
import { Cpu } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatCard } from "@/components/shared/StatCard";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

interface QuotaData {
  active_provider: string;
  model: string;
  daily_limits: { copilot: number; notebook_vision: number };
  cache_entries_count: number;
  breakdown: {
    feature_type: string;
    provider: string;
    cache_hit: boolean;
    calls: number;
    input_tokens: number;
    output_tokens: number;
  }[];
}

export default function AdminAiQuotaPage() {
  const [data, setData] = useState<QuotaData | null>(null);

  useEffect(() => {
    void apiRequest<QuotaData>("/api/v1/ai/admin/quota-usage").then(setData).catch(() => {});
  }, []);

  return (
    <RoleShell workspace="admin" title="Kiểm soát Chi phí AI Lai (Quota Guard & Cache)">
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <StatCard title="AIProvider hiện hành" value={data?.active_provider || "gemini"} subtitle={data?.model} icon={Cpu} tone="blue" />
          <StatCard title="Mục Cache SGK tái sử dụng" value={data?.cache_entries_count ?? 0} subtitle="Tiết kiệm 100% API khi trùng SGK" tone="emerald" />
          <StatCard title="Hạn mức Copilot / Vision ngày" value={`${data?.daily_limits.copilot ?? 5} / ${data?.daily_limits.notebook_vision ?? 3}`} subtitle="Mỗi tài khoản / ngày" tone="amber" />
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Chi tiết lượt gọi AI & Cache Hit</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {(data?.breakdown || []).map((row, idx) => (
              <div key={idx} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 px-4 py-3 text-sm">
                <div>
                  <span className="font-bold">{row.feature_type}</span> •{" "}
                  <span className="font-mono text-xs">{row.provider}</span>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone={row.cache_hit ? "success" : "primary"}>
                    {row.cache_hit ? "Cache Hit (0đ)" : "Provider Call"}
                  </Badge>
                  <span className="font-semibold">{row.calls} lượt</span>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
