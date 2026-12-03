"use client";

import React, { useEffect, useState } from "react";
import { CheckSquare, Plus } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";

interface TaskRow {
  id: string;
  title: string;
  description: string | null;
  assignee_name: string;
  progress_percent: number;
  status: string;
}

export default function AdminTasksPage() {
  const [tasks, setTasks] = useState<TaskRow[]>([]);
  const [staff, setStaff] = useState<{ user_id: string | null; full_name: string }[]>([]);
  const [title, setTitle] = useState("");
  const [assignee, setAssignee] = useState("");

  async function load() {
    const [ts, st] = await Promise.all([
      apiRequest<TaskRow[]>("/api/v1/tasks").catch(() => []),
      apiRequest<{ user_id: string | null; full_name: string }[]>("/api/v1/staff").catch(() => []),
    ]);
    setTasks(ts);
    const validStaff = st.filter((x) => x.user_id);
    setStaff(validStaff);
    if (validStaff[0]?.user_id && !assignee) setAssignee(validStaff[0].user_id);
  }

  useEffect(() => {
    void load();
  }, []);

  async function createTask(e: React.FormEvent) {
    e.preventDefault();
    if (!assignee) return;
    await apiRequest("/api/v1/tasks", {
      method: "POST",
      body: { title, assigned_to_user_id: assignee },
    });
    setTitle("");
    await load();
  }

  async function markComplete(id: string) {
    await apiRequest(`/api/v1/tasks/${id}/progress`, {
      method: "PATCH",
      body: { progress_percent: 100, status: "completed" },
    });
    await load();
  }

  return (
    <RoleShell workspace="admin" title="Module 10: Giao việc nội bộ & Tiến độ">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Giao công việc mới</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={createTask} className="flex flex-wrap gap-2">
              <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Tên đầu việc cần xử lý..." className="flex-1 min-w-[220px]" required />
              <Select value={assignee} onChange={(e) => setAssignee(e.target.value)} className="w-64">
                {staff.map((s) => <option key={s.user_id!} value={s.user_id!}>{s.full_name}</option>)}
              </Select>
              <Button type="submit">
                <Plus className="h-4 w-4" />
                Giao việc
              </Button>
            </form>
          </CardContent>
        </Card>

        <div className="space-y-3">
          {tasks.map((t) => (
            <Card key={t.id}>
              <CardContent className="flex flex-wrap items-center justify-between gap-3 pt-5 text-sm">
                <div>
                  <p className="font-bold text-slate-900">{t.title}</p>
                  <p className="text-xs text-slate-500">Người thực hiện: {t.assignee_name} • Tiến độ: {t.progress_percent}%</p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={t.status} />
                  {t.status !== "completed" && (
                    <Button size="sm" variant="success" onClick={() => void markComplete(t.id)}>
                      <CheckSquare className="h-3.5 w-3.5" />
                      Hoàn thành
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </RoleShell>
  );
}
