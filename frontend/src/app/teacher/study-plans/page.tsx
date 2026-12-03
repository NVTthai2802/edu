"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCheck, Sparkles } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/input";

interface PlanRow {
  id: string;
  student_name: string;
  ability_cluster: string;
  status: string;
  parent_digest_text: string;
  items: { id: string; activity_title: string; reason: string }[];
}

export default function TeacherStudyPlansPage() {
  const [classes, setClasses] = useState<{ id: string; name: string }[]>([]);
  const [classId, setClassId] = useState("");
  const [plans, setPlans] = useState<PlanRow[]>([]);
  const [genInfo, setGenInfo] = useState("");

  useEffect(() => {
    void apiRequest<{ id: string; name: string }[]>("/api/v1/classes").then((rows) => {
      setClasses(rows);
      const preferred = rows.find((r) => r.name === "3A1") || rows[0];
      if (preferred) setClassId(preferred.id);
    });
  }, []);

  const loadPlans = useCallback(async (cid: string) => {
    if (!cid) return;
    const rows = await apiRequest<PlanRow[]>(`/api/v1/study-plans?class_id=${cid}`).catch(() => []);
    setPlans(rows);
  }, []);

  useEffect(() => {
    if (classId) void loadPlans(classId);
  }, [classId, loadPlans]);

  async function generateClassPlans() {
    if (!classId) return;
    const res = await apiRequest<{ generated: number; latency_ms: number; clusters: Record<string, number> }>(
      "/api/v1/ai/adaptive/generate-class-plans",
      { method: "POST", body: { class_id: classId } }
    );
    setGenInfo(
      `Đã sinh ${res.generated} kế hoạch cá nhân hóa BKT (0đ API) trong ${res.latency_ms}ms.`
    );
    await loadPlans(classId);
  }

  async function approveAllDrafts() {
    const draftIds = plans.filter((p) => p.status === "draft").map((p) => p.id);
    if (!draftIds.length) return;
    const res = await apiRequest<{ approved_count: number }>("/api/v1/study-plans/batch-approve", {
      method: "POST",
      body: { study_plan_ids: draftIds, send_notifications: true },
    });
    setGenInfo(`Đã duyệt & gửi bản tin 30s cho phụ huynh của ${res.approved_count} học sinh!`);
    await loadPlans(classId);
  }

  const draftCount = plans.filter((p) => p.status === "draft").length;

  return (
    <RoleShell workspace="teacher" title="Module 24: Kế hoạch Học tập Cá nhân hóa BKT (Duyệt 1 click)">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="w-48">
            <Select value={classId} onChange={(e) => setClassId(e.target.value)}>
              {classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </Select>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button onClick={generateClassPlans}>
              <Sparkles className="h-4 w-4" />
              Sinh Kế hoạch BKT cả lớp (0đ)
            </Button>
            <Button variant="success" disabled={draftCount === 0} onClick={approveAllDrafts}>
              <CheckCheck className="h-4 w-4" />
              Duyệt & Gửi cả lớp ({draftCount} bản nháp)
            </Button>
          </div>
        </div>

        {genInfo && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
            {genInfo}
          </div>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          {plans.map((p) => (
            <Card key={p.id}>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <CardTitle>{p.student_name}</CardTitle>
                    <CardDescription>Cụm năng lực: {p.ability_cluster}</CardDescription>
                  </div>
                  <StatusBadge status={p.status} />
                </div>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                <p className="rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
                  {p.parent_digest_text}
                </p>
                <div className="space-y-1.5">
                  <p className="text-xs font-semibold uppercase text-slate-500">
                    Bài tập gắn thật từ DB ({p.items.length}):
                  </p>
                  {p.items.map((it) => (
                    <div key={it.id} className="flex items-center justify-between rounded-lg border border-slate-100 px-3 py-1.5 text-xs">
                      <span className="font-semibold text-slate-900">{it.activity_title}</span>
                      <Badge tone="neutral">{it.reason}</Badge>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </RoleShell>
  );
}
