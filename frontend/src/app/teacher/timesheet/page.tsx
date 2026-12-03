"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CalendarCheck2, Clock, LogIn, LogOut, Plus } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatCard } from "@/components/shared/StatCard";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

interface SummaryRow {
  present_days: number;
  taught_periods: number;
  substituted_periods: number;
  total_payable_periods: number;
}

interface TimesheetRow {
  id: string;
  work_date: string;
  check_in_at: string | null;
  check_out_at: string | null;
  status: string;
  note: string | null;
}

interface SchoolClass {
  id: string;
  name: string;
}

interface SubjectRow {
  id: string;
  name: string;
}

export default function TeacherTimesheetPage() {
  const [month] = useState(() => new Date().toISOString().slice(0, 7));
  const [summary, setSummary] = useState<SummaryRow | null>(null);
  const [logs, setLogs] = useState<TimesheetRow[]>([]);
  const [classes, setClasses] = useState<SchoolClass[]>([]);
  const [subjects, setSubjects] = useState<SubjectRow[]>([]);

  const [classId, setClassId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [taughtDate, setTaughtDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [periodsCount, setPeriodsCount] = useState("1");
  const [logStatus, setLogStatus] = useState<"taught" | "substituted" | "absent">("substituted");
  const [note, setNote] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    const [sumRes, tsRes, cls, subjs] = await Promise.all([
      apiRequest<{ items: SummaryRow[] }>(`/api/v1/timesheets/teaching-summary?month=${month}`).catch(() => ({ items: [] })),
      apiRequest<{ items: TimesheetRow[] }>(`/api/v1/timesheets?month=${month}`).catch(() => ({ items: [] })),
      apiRequest<SchoolClass[]>("/api/v1/classes").catch(() => []),
      apiRequest<SubjectRow[]>("/api/v1/curriculum/subjects").catch(() => []),
    ]);
    setSummary(sumRes.items[0] || null);
    setLogs(tsRes.items);
    setClasses(cls);
    setSubjects(subjs);
    if (cls.length > 0 && !classId) setClassId(cls[0].id);
    if (subjs.length > 0 && !subjectId) setSubjectId(subjs[0].id);
  }, [month, classId, subjectId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function doCheck(action: "check-in" | "check-out") {
    await apiRequest(`/api/v1/timesheets/${action}`, {
      method: "POST",
      body: { status: "present", note: action === "check-in" ? "Chấm công vào ca" : "Chấm công tan trường" },
    });
    setNotice(action === "check-in" ? "Đã ghi nhận giờ vào làm hôm nay." : "Đã ghi nhận giờ ra về hôm nay.");
    await load();
  }

  async function saveTeachingLog(e: React.FormEvent) {
    e.preventDefault();
    if (!classId || !subjectId) return;
    await apiRequest("/api/v1/timesheets/teaching-logs", {
      method: "POST",
      body: {
        class_id: classId,
        subject_id: subjectId,
        taught_date: taughtDate,
        periods_count: Number(periodsCount),
        status: logStatus,
        note: note.trim() || null,
      },
    });
    setNote("");
    setNotice("Đã lưu ghi nhận tiết dạy / dạy thay vào bảng tổng hợp tháng.");
    await load();
  }

  return (
    <RoleShell workspace="teacher" title="Module 25: Chấm công Cá nhân & Ghi nhận Tiết dạy thay">
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <StatCard title="Ngày có mặt tháng này" value={summary?.present_days ?? 0} icon={CalendarCheck2} tone="blue" />
          <StatCard title="Tiết chính khóa" value={summary?.taught_periods ?? 0} icon={Clock} tone="emerald" />
          <StatCard title="Tổng tiết quy đổi" value={summary?.total_payable_periods ?? 0} icon={Clock} tone="amber" />
        </div>

        <div className="flex flex-wrap gap-3">
          <Button onClick={() => void doCheck("check-in")}>
            <LogIn className="h-4 w-4" /> Chấm công Vào (Check-in)
          </Button>
          <Button variant="outline" onClick={() => void doCheck("check-out")}>
            <LogOut className="h-4 w-4" /> Chấm công Ra (Check-out)
          </Button>
        </div>

        {notice && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            {notice}
          </div>
        )}

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Plus className="h-4 w-4 text-blue-700" /> Ghi nhận tiết dạy bổ sung / Dạy thay đồng nghiệp
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={saveTeachingLog} className="grid gap-3 md:grid-cols-12">
              <div className="md:col-span-3">
                <label className="text-xs font-semibold text-slate-600">Lớp giảng dạy</label>
                <select
                  value={classId}
                  onChange={(e) => setClassId(e.target.value)}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                >
                  {classes.map((c) => (
                    <option key={c.id} value={c.id}>Lớp {c.name}</option>
                  ))}
                </select>
              </div>
              <div className="md:col-span-3">
                <label className="text-xs font-semibold text-slate-600">Môn học</label>
                <select
                  value={subjectId}
                  onChange={(e) => setSubjectId(e.target.value)}
                  className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                >
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  ))}
                </select>
              </div>
              <div className="md:col-span-2">
                <label className="text-xs font-semibold text-slate-600">Ngày dạy</label>
                <Input type="date" value={taughtDate} onChange={(e) => setTaughtDate(e.target.value)} required />
              </div>
              <div className="md:col-span-2">
                <label className="text-xs font-semibold text-slate-600">Loại / Số tiết</label>
                <div className="flex gap-1.5">
                  <select
                    value={logStatus}
                    onChange={(e) => setLogStatus(e.target.value as "taught" | "substituted" | "absent")}
                    className="h-10 rounded-lg border border-slate-300 bg-white px-2 text-xs"
                  >
                    <option value="substituted">Dạy thay</option>
                    <option value="taught">Chính khóa</option>
                    <option value="absent">Nghỉ tiết</option>
                  </select>
                  <Input
                    type="number"
                    min={1}
                    max={8}
                    className="w-16"
                    value={periodsCount}
                    onChange={(e) => setPeriodsCount(e.target.value)}
                  />
                </div>
              </div>
              <div className="md:col-span-2 flex items-end">
                <Button type="submit" className="w-full">Lưu tiết</Button>
              </div>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Lịch sử chấm công tháng {month}</CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-3">Ngày</th>
                  <th className="py-2 pr-3">Check-in</th>
                  <th className="py-2 pr-3">Check-out</th>
                  <th className="py-2 pr-3">Trạng thái</th>
                  <th className="py-2">Ghi chú</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {logs.map((l) => (
                  <tr key={l.id}>
                    <td className="py-2 pr-3 font-medium">{l.work_date}</td>
                    <td className="py-2 pr-3 text-xs">{l.check_in_at ? new Date(l.check_in_at).toLocaleTimeString("vi-VN") : "—"}</td>
                    <td className="py-2 pr-3 text-xs">{l.check_out_at ? new Date(l.check_out_at).toLocaleTimeString("vi-VN") : "—"}</td>
                    <td className="py-2 pr-3"><StatusBadge status={l.status} /></td>
                    <td className="py-2 text-slate-600">{l.note || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
