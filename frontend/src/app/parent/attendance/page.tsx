"use client";

import React, { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import { formatDateVi } from "@/lib/utils";
import { useAuth } from "@/lib/auth";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";

interface AttRow {
  id: string;
  student_name: string;
  attendance_date: string;
  session: string;
  status: string;
  note: string | null;
}

interface LeaveRow {
  id: string;
  student_name: string;
  from_date: string;
  to_date: string;
  reason: string;
  status: string;
}

export default function ParentAttendancePage() {
  const { user } = useAuth();
  const [selectedChild, setSelectedChild] = useState("");
  const [records, setRecords] = useState<AttRow[]>([]);
  const [leaves, setLeaves] = useState<LeaveRow[]>([]);
  const [fromDate, setFromDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [toDate, setToDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [reason, setReason] = useState("");
  const [msg, setMsg] = useState("");

  useEffect(() => {
    if (user?.children?.length && !selectedChild) {
      setSelectedChild(user.children[0].id);
    }
  }, [user, selectedChild]);

  async function load(sid: string) {
    if (!sid) return;
    const [att, lv] = await Promise.all([
      apiRequest<AttRow[]>(`/api/v1/attendance?student_id=${sid}`).catch(() => []),
      apiRequest<LeaveRow[]>(`/api/v1/leave-requests?student_id=${sid}`).catch(() => []),
    ]);
    setRecords(att);
    setLeaves(lv);
  }

  useEffect(() => {
    if (selectedChild) void load(selectedChild);
  }, [selectedChild]);

  async function submitLeave(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedChild) return;
    await apiRequest("/api/v1/leave-requests", {
      method: "POST",
      body: { student_id: selectedChild, from_date: fromDate, to_date: toDate, reason },
    });
    setReason("");
    setMsg("Đã gửi đơn xin nghỉ phép tới Giáo viên chủ nhiệm!");
    await load(selectedChild);
  }

  return (
    <RoleShell workspace="parent" title="Điểm danh & Đơn xin nghỉ phép">
      <div className="space-y-6">
        <div className="max-w-xs">
          <Select value={selectedChild} onChange={(e) => setSelectedChild(e.target.value)}>
            {(user?.children || []).map((c) => (
              <option key={c.id} value={c.id}>
                {c.full_name} ({c.student_code})
              </option>
            ))}
          </Select>
        </div>

        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Gửi đơn xin nghỉ phép</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={submitLeave} className="space-y-3">
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="text-xs font-medium text-slate-600">Từ ngày</label>
                    <Input type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} required />
                  </div>
                  <div>
                    <label className="text-xs font-medium text-slate-600">Đến ngày</label>
                    <Input type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} required />
                  </div>
                </div>
                <div>
                  <label className="text-xs font-medium text-slate-600">Lý do xin nghỉ</label>
                  <Textarea
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder="Ví dụ: Bé bị sốt nhẹ, xin phép nghỉ 1 ngày..."
                    required
                  />
                </div>
                {msg && <p className="text-sm text-emerald-700">{msg}</p>}
                <Button type="submit">Gửi đơn cho GVCN</Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Đơn xin nghỉ đã gửi</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {leaves.length === 0 ? (
                <p className="text-sm text-slate-500">Chưa có đơn xin nghỉ.</p>
              ) : (
                leaves.map((l) => (
                  <div key={l.id} className="flex items-center justify-between rounded-xl border border-slate-200 p-3 text-sm">
                    <div>
                      <p className="font-semibold">{formatDateVi(l.from_date)} → {formatDateVi(l.to_date)}</p>
                      <p className="text-xs text-slate-500">{l.reason}</p>
                    </div>
                    <StatusBadge status={l.status} />
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Lịch sử Điểm danh</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {records.length === 0 ? (
              <p className="text-sm text-slate-500">Chưa có dữ liệu điểm danh.</p>
            ) : (
              records.map((r) => (
                <div key={r.id} className="flex items-center justify-between rounded-xl border border-slate-100 px-4 py-2.5 text-sm">
                  <span>
                    {formatDateVi(r.attendance_date)} • Buổi {r.session}
                  </span>
                  <StatusBadge status={r.status} />
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
