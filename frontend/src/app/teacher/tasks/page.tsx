"use client";

import React, { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export default function TeacherTasksPage() {
  const [tasks, setTasks] = useState<{ id: string; title: string; progress_percent: number; status: string }[]>([]);
  async function load() {
    const rows = await apiRequest<typeof tasks>("/api/v1/tasks").catch(() => []);
    setTasks(rows);
  }
  useEffect(() => {
    void load();
  }, []);
  return (
    <RoleShell workspace="teacher" title="Module 10: Công việc được giao">
      <div className="space-y-3">
        {tasks.map((t) => (
          <Card key={t.id}>
            <CardContent className="flex items-center justify-between gap-2 pt-5 text-sm">
              <div>
                <p className="font-bold">{t.title}</p>
                <p className="text-xs text-slate-500">Tiến độ: {t.progress_percent}%</p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={t.status} />
                {t.status !== "completed" && (
                  <Button
                    size="sm"
                    onClick={async () => {
                      await apiRequest(`/api/v1/tasks/${t.id}/progress`, {
                        method: "PATCH",
                        body: { progress_percent: 100, status: "submitted" },
                      });
                      await load();
                    }}
                  >
                    Báo cáo xong
                  </Button>
                )}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </RoleShell>
  );
}
