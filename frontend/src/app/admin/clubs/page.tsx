"use client";

import React, { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export default function AdminClubsPage() {
  const [clubs, setClubs] = useState<{ id: string; name: string; coach_name: string; schedule_text: string; enrolled_count: number; max_capacity: number }[]>([]);
  useEffect(() => {
    void apiRequest<typeof clubs>("/api/v1/clubs").then(setClubs).catch(() => {});
  }, []);
  return (
    <RoleShell workspace="admin" title="Module 21: Câu lạc bộ & Ngoại khóa">
      <div className="grid gap-4 md:grid-cols-2">
        {clubs.map((c) => (
          <Card key={c.id}>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>{c.name}</CardTitle>
                <Badge tone="primary">{c.enrolled_count}/{c.max_capacity} HS</Badge>
              </div>
            </CardHeader>
            <CardContent className="text-sm text-slate-600">
              Lịch học: {c.schedule_text} • Phụ trách: {c.coach_name}
            </CardContent>
          </Card>
        ))}
      </div>
    </RoleShell>
  );
}
