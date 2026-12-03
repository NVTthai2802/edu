"use client";

import React, { useEffect, useState } from "react";
import { BookOpen, CheckCircle2 } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/input";

interface ActivityRow {
  id: string;
  title: string;
  template_type: string;
  status: string;
  created_by_ai: boolean;
}

export default function AdminCurriculumPage() {
  const [book, setBook] = useState("kntt");
  const [grade, setGrade] = useState(3);
  const [activities, setActivities] = useState<ActivityRow[]>([]);
  const [textbooksCount, setTextbooksCount] = useState(0);

  async function load() {
    const [tree, acts] = await Promise.all([
      apiRequest<{ textbooks: unknown[] }>(`/api/v1/curriculum/tree?book=${book}&grade=${grade}`).catch(() => ({ textbooks: [] })),
      apiRequest<ActivityRow[]>("/api/v1/activities").catch(() => []),
    ]);
    setTextbooksCount(tree.textbooks.length);
    setActivities(acts);
  }

  useEffect(() => {
    void load();
  }, [book, grade]);

  async function publish(id: string) {
    await apiRequest(`/api/v1/activities/${id}/publish`, { method: "PATCH" });
    await load();
  }

  return (
    <RoleShell workspace="admin" title="Module 6: Quản trị Khung SGK & Kho Bài tập 8 Template">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center gap-3">
          <Select className="w-60" value={book} onChange={(e) => setBook(e.target.value)}>
            <option value="kntt">Kết nối tri thức</option>
            <option value="canh_dieu">Cánh Diều</option>
            <option value="chan_troi">Chân trời sáng tạo</option>
          </Select>
          <Select className="w-32" value={String(grade)} onChange={(e) => setGrade(Number(e.target.value))}>
            {[1, 2, 3, 4, 5].map((g) => <option key={g} value={g}>Khối {g}</option>)}
          </Select>
          <Badge tone="primary">
            <BookOpen className="h-3.5 w-3.5" /> {textbooksCount} đầu sách khối {grade}
          </Badge>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Danh sách Hoạt động Tương tác ({activities.length})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {activities.map((a) => (
              <div key={a.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 px-4 py-3 text-sm">
                <div>
                  <p className="font-bold text-slate-900">{a.title}</p>
                  <p className="font-mono text-xs text-slate-500">
                    Template: {a.template_type} {a.created_by_ai ? "• AI Generated" : ""}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={a.status} />
                  {a.status !== "published" && (
                    <Button size="sm" variant="success" onClick={() => void publish(a.id)}>
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Xuất bản
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
