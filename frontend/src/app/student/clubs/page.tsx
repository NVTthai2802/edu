"use client";

import React, { useEffect, useState } from "react";
import { Star } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export default function StudentClubsPage() {
  const [clubs, setClubs] = useState<{ id: string; name: string; schedule_text: string; coach_name: string }[]>([]);
  useEffect(() => {
    void apiRequest<typeof clubs>("/api/v1/clubs").then(setClubs).catch(() => {});
  }, []);
  return (
    <RoleShell workspace="student" title="Câu lạc bộ Ngoại khóa thú vị">
      <div className="font-kid grid gap-4 sm:grid-cols-2">
        {clubs.map((c) => (
          <Card key={c.id} className="border-emerald-200">
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2 text-lg">
                  <Star className="h-5 w-5 text-amber-500" />
                  {c.name}
                </CardTitle>
                <Badge tone="success">Đang mở</Badge>
              </div>
            </CardHeader>
            <CardContent className="text-sm text-slate-600">
              {c.schedule_text} • {c.coach_name}
            </CardContent>
          </Card>
        ))}
      </div>
    </RoleShell>
  );
}
