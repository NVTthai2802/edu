"use client";

import React, { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import { formatDateVi } from "@/lib/utils";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export default function AdminEventsPage() {
  const [events, setEvents] = useState<{ id: string; title: string; location: string | null; event_date: string; approved_count: number }[]>([]);
  useEffect(() => {
    void apiRequest<typeof events>("/api/v1/events").then(setEvents).catch(() => {});
  }, []);
  return (
    <RoleShell workspace="admin" title="Module 12: Quản lý Sự kiện & Dã ngoại">
      <div className="grid gap-4 md:grid-cols-2">
        {events.map((ev) => (
          <Card key={ev.id}>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>{ev.title}</CardTitle>
                <Badge tone="success">{ev.approved_count} PH đã xác nhận</Badge>
              </div>
            </CardHeader>
            <CardContent className="text-sm text-slate-600">
              Địa điểm: {ev.location || "Tại trường"} • Ngày: {formatDateVi(ev.event_date)}
            </CardContent>
          </Card>
        ))}
      </div>
    </RoleShell>
  );
}
