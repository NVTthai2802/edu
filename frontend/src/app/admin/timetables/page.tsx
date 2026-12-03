"use client";

import React, { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";

interface SlotRow {
  id: string;
  class_name: string;
  subject_name: string;
  teacher_name: string;
  day_of_week: number;
  period_number: number;
}

export default function AdminTimetablesPage() {
  const [slots, setSlots] = useState<SlotRow[]>([]);
  const [classes, setClasses] = useState<{ id: string; name: string }[]>([]);
  const [subjects, setSubjects] = useState<{ id: string; name: string }[]>([]);
  const [teachers, setTeachers] = useState<{ id: string; full_name: string }[]>([]);
  const [classId, setClassId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [teacherId, setTeacherId] = useState("");
  const [day, setDay] = useState(2);
  const [period, setPeriod] = useState(4);
  const [err, setErr] = useState("");

  async function load() {
    const [sl, cl, sb, tc] = await Promise.all([
      apiRequest<SlotRow[]>("/api/v1/timetables").catch(() => []),
      apiRequest<{ id: string; name: string }[]>("/api/v1/classes").catch(() => []),
      apiRequest<{ id: string; name: string }[]>("/api/v1/curriculum/subjects").catch(() => []),
      apiRequest<{ id: string; full_name: string }[]>("/api/v1/staff?staff_type=teacher").catch(() => []),
    ]);
    setSlots(sl);
    setClasses(cl);
    setSubjects(sb);
    setTeachers(tc);
    if (cl[0] && !classId) setClassId(cl[0].id);
    if (sb[0] && !subjectId) setSubjectId(sb[0].id);
    if (tc[0] && !teacherId) setTeacherId(tc[0].id);
  }

  useEffect(() => {
    void load();
  }, []);

  async function addSlot(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    try {
      await apiRequest("/api/v1/timetables", {
        method: "POST",
        body: { class_id: classId, subject_id: subjectId, teacher_id: teacherId, day_of_week: day, period_number: period },
      });
      await load();
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Trùng lịch giáo viên.");
    }
  }

  return (
    <RoleShell workspace="admin" title="Module 11: Xếp Thời khóa biểu toàn trường">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Xếp tiết dạy mới (Tự kiểm tra trùng lịch giáo viên)</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={addSlot} className="grid gap-3 sm:grid-cols-6">
              <Select value={classId} onChange={(e) => setClassId(e.target.value)}>
                {classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </Select>
              <Select value={subjectId} onChange={(e) => setSubjectId(e.target.value)}>
                {subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </Select>
              <Select value={teacherId} onChange={(e) => setTeacherId(e.target.value)}>
                {teachers.map((t) => <option key={t.id} value={t.id}>{t.full_name}</option>)}
              </Select>
              <Input type="number" min={2} max={7} value={day} onChange={(e) => setDay(Number(e.target.value))} placeholder="Thứ (2-7)" />
              <Input type="number" min={1} max={8} value={period} onChange={(e) => setPeriod(Number(e.target.value))} placeholder="Tiết (1-8)" />
              <Button type="submit">
                <Plus className="h-4 w-4" />
                Thêm tiết
              </Button>
            </form>
            {err && <p className="mt-2 text-sm text-rose-600">{err}</p>}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Thời khóa biểu hiện hành ({slots.length} tiết)</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {slots.map((s) => (
              <div key={s.id} className="rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm">
                <p className="font-bold">Thứ {s.day_of_week} • Tiết {s.period_number} • {s.class_name}</p>
                <p className="text-xs text-slate-500">{s.subject_name} — {s.teacher_name}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
