"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Check, QrCode, Utensils } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatCard } from "@/components/shared/StatCard";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";

interface ClassRow {
  id: string;
  name: string;
}

interface RosterStudent {
  student_id: string;
  student_code: string;
  full_name: string;
  boarding_enrolled: boolean;
}

interface LeaveRow {
  id: string;
  student_name: string;
  from_date: string;
  reason: string;
  status: string;
}

export default function TeacherAttendancePage() {
  const [classes, setClasses] = useState<ClassRow[]>([]);
  const [classId, setClassId] = useState("");
  const [attDate, setAttDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [roster, setRoster] = useState<RosterStudent[]>([]);
  const [statuses, setStatuses] = useState<Record<string, string>>({});
  const [headcount, setHeadcount] = useState<{ confirmed_meals_to_cook: number; absent_deductions: number } | null>(null);
  const [leaves, setLeaves] = useState<LeaveRow[]>([]);
  const [qrInput, setQrInput] = useState("");
  const [msg, setMsg] = useState("");

  useEffect(() => {
    void apiRequest<ClassRow[]>("/api/v1/classes").then((rows) => {
      setClasses(rows);
      const preferred = rows.find((r) => r.name === "3A1") || rows[0];
      if (preferred) setClassId(preferred.id);
    });
  }, []);

  const loadData = useCallback(async (cid: string, dt: string) => {
    if (!cid) return;
    const [rRows, attRows, hc, lv] = await Promise.all([
      apiRequest<RosterStudent[]>(`/api/v1/classes/${cid}/enrollments`).catch(() => []),
      apiRequest<{ student_id: string; status: string }[]>(
        `/api/v1/attendance?class_id=${cid}&attendance_date=${dt}`
      ).catch(() => []),
      apiRequest<{ confirmed_meals_to_cook: number; absent_deductions: number }>(
        `/api/v1/attendance/meal-headcount?target_date=${dt}`
      ).catch(() => null),
      apiRequest<LeaveRow[]>("/api/v1/leave-requests").catch(() => []),
    ]);
    setRoster(rRows);
    const map: Record<string, string> = {};
    for (const s of rRows) map[s.student_id] = "present";
    for (const a of attRows) map[a.student_id] = a.status;
    setStatuses(map);
    setHeadcount(hc);
    setLeaves(lv);
  }, []);

  useEffect(() => {
    if (classId) void loadData(classId, attDate);
  }, [classId, attDate, loadData]);

  async function saveBatch() {
    if (!classId) return;
    const entries = roster.map((r) => ({
      student_id: r.student_id,
      status: statuses[r.student_id] || "present",
      meal_registered: r.boarding_enrolled,
    }));
    const res = await apiRequest<{ updated: number; absence_alerts_sent: number }>(
      "/api/v1/attendance/batch",
      {
        method: "POST",
        body: { class_id: classId, attendance_date: attDate, session: "morning", entries },
      }
    );
    setMsg(
      `Đã lưu điểm danh ${res.updated} học sinh. Tự động gửi ${res.absence_alerts_sent} cảnh báo vắng không phép cho phụ huynh.`
    );
    await loadData(classId, attDate);
  }

  async function scanQr(e: React.FormEvent) {
    e.preventDefault();
    if (!classId || !qrInput.trim()) return;
    const res = await apiRequest<{ full_name: string }>("/api/v1/attendance/qr-scan", {
      method: "POST",
      body: { class_id: classId, qr_token: qrInput.trim(), attendance_date: attDate },
    });
    setQrInput("");
    setMsg(`Đã quét QR điểm danh có mặt: ${res.full_name}`);
    await loadData(classId, attDate);
  }

  async function handleLeave(id: string, decision: "approved" | "rejected") {
    await apiRequest(`/api/v1/leave-requests/${id}/approve?decision=${decision}`, { method: "PATCH" });
    await loadData(classId, attDate);
  }

  return (
    <RoleShell workspace="teacher" title="Module 13: Điểm danh 1 chạm / QR & Chốt suất ăn">
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="space-y-1">
            <label className="text-xs font-semibold text-slate-600">Lớp</label>
            <Select value={classId} onChange={(e) => setClassId(e.target.value)}>
              {classes.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </Select>
          </div>
          <div className="space-y-1">
            <label className="text-xs font-semibold text-slate-600">Ngày điểm danh</label>
            <Input type="date" value={attDate} onChange={(e) => setAttDate(e.target.value)} />
          </div>
          <StatCard
            title="Suất ăn báo Bếp"
            value={headcount?.confirmed_meals_to_cook ?? 0}
            subtitle={`Đã trừ ${headcount?.absent_deductions ?? 0} HS nghỉ`}
            icon={Utensils}
            tone="emerald"
          />
        </div>

        {msg && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
            {msg}
          </div>
        )}

        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <CardTitle>Danh sách Điểm danh nhanh 1 chạm</CardTitle>
              <Button onClick={saveBatch}>
                <Check className="h-4 w-4" />
                Lưu điểm danh & Chốt suất ăn
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {roster.map((st) => {
              const cur = statuses[st.student_id] || "present";
              return (
                <div
                  key={st.student_id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 px-4 py-3"
                >
                  <div>
                    <p className="font-bold text-slate-900">{st.full_name}</p>
                    <p className="font-mono text-xs text-slate-500">{st.student_code}</p>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {[
                      { k: "present", label: "Có mặt", v: "success" as const },
                      { k: "late", label: "Muộn", v: "warning" as const },
                      { k: "absent_excused", label: "Có phép", v: "secondary" as const },
                      { k: "absent_unexcused", label: "Không phép", v: "danger" as const },
                    ].map((opt) => (
                      <Button
                        key={opt.k}
                        size="sm"
                        variant={cur === opt.k ? opt.v : "outline"}
                        onClick={() => setStatuses((prev) => ({ ...prev, [st.student_id]: opt.k }))}
                      >
                        {opt.label}
                      </Button>
                    ))}
                  </div>
                </div>
              );
            })}
          </CardContent>
        </Card>

        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <QrCode className="h-4 w-4 text-blue-700" />
                Quét mã Thẻ QR nhanh
              </CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={scanQr} className="flex gap-2">
                <Input
                  value={qrInput}
                  onChange={(e) => setQrInput(e.target.value)}
                  placeholder="Quét hoặc nhập mã QR (vd: DEMO_QR_MINHAN_3A1)"
                />
                <Button type="submit">Check-in</Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Đơn xin nghỉ phép từ Phụ huynh</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {leaves.length === 0 ? (
                <p className="text-sm text-slate-500">Không có đơn xin nghỉ nào.</p>
              ) : (
                leaves.map((l) => (
                  <div key={l.id} className="flex items-center justify-between gap-2 rounded-xl border border-slate-200 p-3 text-sm">
                    <div>
                      <p className="font-bold">{l.student_name}</p>
                      <p className="text-xs text-slate-500">{l.from_date} • {l.reason}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={l.status} />
                      {l.status === "pending" && (
                        <Button size="sm" onClick={() => void handleLeave(l.id, "approved")}>
                          Duyệt
                        </Button>
                      )}
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </RoleShell>
  );
}
