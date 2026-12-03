"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Plus, Star } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateVi } from "@/lib/utils";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";

export default function TeacherBehaviorPage() {
  const [classes, setClasses] = useState<{ id: string; name: string }[]>([]);
  const [classId, setClassId] = useState("");
  const [students, setStudents] = useState<{ student_id: string; full_name: string }[]>([]);
  const [records, setRecords] = useState<{ id: string; student_name: string; title: string; points: number; quality_tag: string; created_at: string }[]>([]);
  const [studentId, setStudentId] = useState("");
  const [title, setTitle] = useState("Phát biểu tích cực và hoàn thành tốt bài tập");
  const [qualityTag, setQualityTag] = useState("cham_chi");
  const [points, setPoints] = useState(2);

  const load = useCallback(async (cid: string) => {
    if (!cid) return;
    const [st, rec] = await Promise.all([
      apiRequest<{ student_id: string; full_name: string }[]>(`/api/v1/classes/${cid}/enrollments`).catch(() => []),
      apiRequest<{ id: string; student_name: string; title: string; points: number; quality_tag: string; created_at: string }[]>(
        `/api/v1/behavior-records?class_id=${cid}`
      ).catch(() => []),
    ]);
    setStudents(st);
    if (st[0] && !studentId) setStudentId(st[0].student_id);
    setRecords(rec);
  }, [studentId]);

  useEffect(() => {
    void apiRequest<{ id: string; name: string }[]>("/api/v1/classes").then((rows) => {
      setClasses(rows);
      const preferred = rows.find((r) => r.name === "3A1") || rows[0];
      if (preferred) setClassId(preferred.id);
    });
  }, []);

  useEffect(() => {
    if (classId) void load(classId);
  }, [classId, load]);

  async function addBehavior(e: React.FormEvent) {
    e.preventDefault();
    if (!classId || !studentId) return;
    await apiRequest("/api/v1/behavior-records", {
      method: "POST",
      body: { student_id: studentId, class_id: classId, record_type: "star_reward", quality_tag: qualityTag, points, title },
    });
    await load(classId);
  }

  return (
    <RoleShell workspace="teacher" title="Module 14: Khen thưởng Sao & Đánh giá Phẩm chất TT27">
      <div className="space-y-6">
        <div className="max-w-xs">
          <Select value={classId} onChange={(e) => setClassId(e.target.value)}>
            {classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </Select>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Ghi nhận Sao khen thưởng / Phiếu bé ngoan</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={addBehavior} className="grid gap-3 sm:grid-cols-4">
              <Select value={studentId} onChange={(e) => setStudentId(e.target.value)}>
                {students.map((s) => <option key={s.student_id} value={s.student_id}>{s.full_name}</option>)}
              </Select>
              <Select value={qualityTag} onChange={(e) => setQualityTag(e.target.value)}>
                <option value="cham_chi">Chăm chỉ</option>
                <option value="nhan_ai">Nhân ái</option>
                <option value="trung_thuc">Trung thực</option>
                <option value="trach_nhiem">Trách nhiệm</option>
                <option value="yeu_nuoc">Yêu nước</option>
              </Select>
              <Input type="number" min={1} max={10} value={points} onChange={(e) => setPoints(Number(e.target.value))} />
              <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Nội dung khen thưởng" className="sm:col-span-3" required />
              <Button type="submit">
                <Plus className="h-4 w-4" />
                Tặng sao
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Lịch sử khen thưởng lớp</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {records.map((r) => (
              <div key={r.id} className="flex items-center justify-between rounded-xl border border-slate-100 px-4 py-3 text-sm">
                <div>
                  <p className="font-bold text-slate-900">{r.student_name}</p>
                  <p className="text-xs text-slate-500">{r.title} • {formatDateVi(r.created_at)}</p>
                </div>
                <Badge tone="warning">
                  <Star className="h-3 w-3" /> +{r.points} sao ({r.quality_tag})
                </Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
