"use client";

import React, { useEffect, useState } from "react";
import { Award, Star } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateVi } from "@/lib/utils";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

interface BehaviorRow {
  id: string;
  record_type: string;
  quality_tag: string;
  points: number;
  title: string;
  note: string | null;
  created_at: string;
}

export default function StudentBadgesPage() {
  const [rows, setRows] = useState<BehaviorRow[]>([]);

  useEffect(() => {
    void apiRequest<BehaviorRow[]>("/api/v1/behavior-records").then(setRows).catch(() => {});
  }, []);

  const totalPoints = rows.reduce((acc, r) => acc + r.points, 0);

  return (
    <RoleShell workspace="student" title="Bảng Vàng Sao & Huy Hiệu của bé">
      <div className="font-kid space-y-6">
        <Card className="border-amber-200 bg-amber-50/70">
          <CardContent className="flex items-center gap-4 pt-5">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-amber-500 text-white">
              <Star className="h-8 w-8" />
            </div>
            <div>
              <p className="text-sm font-semibold text-amber-900">Tổng số sao khen thưởng</p>
              <p className="text-3xl font-extrabold text-amber-950">{totalPoints} sao</p>
            </div>
          </CardContent>
        </Card>

        <div className="grid gap-4 sm:grid-cols-2">
          {rows.map((r) => (
            <Card key={r.id}>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Award className="h-4 w-4 text-amber-600" />
                    {r.title}
                  </CardTitle>
                  <Badge tone={r.points >= 0 ? "success" : "warning"}>+{r.points} sao</Badge>
                </div>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                Phẩm chất TT27: {r.quality_tag} • {formatDateVi(r.created_at)}
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </RoleShell>
  );
}
