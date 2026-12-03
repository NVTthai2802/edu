"use client";

import React, { useEffect, useState } from "react";
import { Check, RotateCcw } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface PlanRow {
  id: string;
  title: string;
  teacher_name: string;
  review_status: string;
  review_notes: string | null;
  cv2345_sections_json: { yeu_cau_can_dat?: string };
}

export default function AdminLessonPlansReviewPage() {
  const [plans, setPlans] = useState<PlanRow[]>([]);
  const [noteById, setNoteById] = useState<Record<string, string>>({});

  async function load() {
    const rows = await apiRequest<PlanRow[]>("/api/v1/lesson-plans").catch(() => []);
    setPlans(rows);
  }

  useEffect(() => {
    void load();
  }, []);

  async function review(id: string, decision: "approved" | "changes_requested") {
    await apiRequest(`/api/v1/lesson-plans/${id}/review`, {
      method: "POST",
      body: { decision, review_notes: noteById[id] || (decision === "approved" ? "Đạt chuẩn CV 2345." : "Cần bổ sung mục tiêu.") },
    });
    await load();
  }

  return (
    <RoleShell workspace="admin" title="Module 26: Hàng đợi Tổ trưởng duyệt Giáo án CV 2345">
      <div className="space-y-4">
        {plans.map((lp) => (
          <Card key={lp.id}>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle>{lp.title}</CardTitle>
                  <CardDescription>Giáo viên: {lp.teacher_name}</CardDescription>
                </div>
                <StatusBadge status={lp.review_status} />
              </div>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <p className="text-slate-700">{lp.cv2345_sections_json?.yeu_cau_can_dat}</p>
              {lp.review_status === "pending_review" && (
                <div className="flex flex-wrap items-center gap-2 pt-2">
                  <Input
                    placeholder="Ghi chú duyệt của Tổ trưởng..."
                    value={noteById[lp.id] || ""}
                    onChange={(e) => setNoteById((prev) => ({ ...prev, [lp.id]: e.target.value }))}
                    className="max-w-sm"
                  />
                  <Button size="sm" variant="success" onClick={() => void review(lp.id, "approved")}>
                    <Check className="h-3.5 w-3.5" />
                    Duyệt & Chia sẻ kho trường
                  </Button>
                  <Button size="sm" variant="warning" onClick={() => void review(lp.id, "changes_requested")}>
                    <RotateCcw className="h-3.5 w-3.5" />
                    Yêu cầu chỉnh sửa
                  </Button>
                </div>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
    </RoleShell>
  );
}
