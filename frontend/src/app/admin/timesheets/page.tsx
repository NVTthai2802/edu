"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CalendarClock, Clock, Download, RefreshCw, Users } from "lucide-react";
import { apiRequest, downloadBlob } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatCard } from "@/components/shared/StatCard";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

interface SummaryRow {
  staff_id: string;
  staff_code: string;
  full_name: string;
  staff_type: string;
  department: string;
  present_days: number;
  late_days: number;
  leave_days: number;
  taught_periods: number;
  substituted_periods: number;
  absent_periods: number;
  total_payable_periods: number;
}

interface TimesheetRow {
  id: string;
  staff_code: string;
  staff_name: string;
  department: string;
  work_date: string;
  check_in_at: string | null;
  check_out_at: string | null;
  status: string;
  note: string | null;
}

export default function AdminTimesheetsPage() {
  const [month, setMonth] = useState(() => new Date().toISOString().slice(0, 7));
  const [startDate, setStartDate] = useState(() => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-01`;
  });
  const [endDate, setEndDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [summary, setSummary] = useState<SummaryRow[]>([]);
  const [logs, setLogs] = useState<TimesheetRow[]>([]);
  const [notice, setNotice] = useState("");

  const load = useCallback(async (m: string) => {
    const [sumRes, tsRes] = await Promise.all([
      apiRequest<{ items: SummaryRow[] }>(`/api/v1/timesheets/teaching-summary?month=${m}`).catch(() => ({ items: [] })),
      apiRequest<{ items: TimesheetRow[] }>(`/api/v1/timesheets?month=${m}`).catch(() => ({ items: [] })),
    ]);
    setSummary(sumRes.items);
    setLogs(tsRes.items);
  }, []);

  useEffect(() => {
    void load(month);
  }, [month, load]);

  async function syncFromTimetable() {
    const res = await apiRequest<{ created_count: number }>("/api/v1/timesheets/sync-from-timetable", {
      method: "POST",
      body: { start_date: startDate, end_date: endDate },
    });
    setNotice(`Đã đồng bộ ${res.created_count} tiết dạy mới từ Thời khóa biểu (Mod 11).`);
    await load(month);
  }

  const totalPayable = summary.reduce((acc, r) => acc + r.total_payable_periods, 0);
  const totalSubs = summary.reduce((acc, r) => acc + r.substituted_periods, 0);

  return (
    <RoleShell workspace="admin" title="Module 25: Chấm công Hành chính & Tổng hợp Tiết Thực Dạy">
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <StatCard title="Cán bộ / Giáo viên" value={summary.length} icon={Users} tone="blue" />
          <StatCard title="Tổng tiết quy đổi trong tháng" value={totalPayable} icon={CalendarClock} tone="emerald" />
          <StatCard title="Tiết dạy thay ghi nhận" value={totalSubs} icon={Clock} tone="amber" />
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Điều khiển tháng & Đồng bộ từ Thời khóa biểu (Mod 11)</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap items-end gap-3">
            <div>
              <label className="text-xs font-semibold text-slate-600">Tháng tổng hợp</label>
              <Input type="month" value={month} onChange={(e) => setMonth(e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">Đồng bộ từ ngày</label>
              <Input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">Đến ngày</label>
              <Input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
            </div>
            <Button onClick={() => void syncFromTimetable()}>
              <RefreshCw className="h-4 w-4" /> Đồng bộ TKB (Mod 11)
            </Button>
            <Button
              variant="outline"
              onClick={() => void downloadBlob(`/api/v1/timesheets/export-excel?month=${month}`, `bang_cong_${month}.xlsx`)}
            >
              <Download className="h-4 w-4" /> Xuất Excel Bảng công
            </Button>
          </CardContent>
        </Card>

        {notice && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            {notice}
          </div>
        )}

        <Card>
          <CardHeader>
            <CardTitle>Bảng tổng hợp công & tiết dạy tháng {month}</CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2.5 pr-3">Mã</th>
                  <th className="py-2.5 pr-3">Họ tên</th>
                  <th className="py-2.5 pr-3">Bộ phận</th>
                  <th className="py-2.5 pr-3">Ngày có mặt</th>
                  <th className="py-2.5 pr-3">Tiết chính khóa</th>
                  <th className="py-2.5 pr-3">Tiết dạy thay</th>
                  <th className="py-2.5 font-bold">Tổng tiết quy đổi</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {summary.map((r) => (
                  <tr key={r.staff_id}>
                    <td className="py-2 pr-3 font-mono text-xs">{r.staff_code}</td>
                    <td className="py-2 pr-3 font-medium text-slate-900">{r.full_name}</td>
                    <td className="py-2 pr-3 text-slate-600">{r.department}</td>
                    <td className="py-2 pr-3">{r.present_days}</td>
                    <td className="py-2 pr-3">{r.taught_periods}</td>
                    <td className="py-2 pr-3 text-amber-700 font-medium">{r.substituted_periods}</td>
                    <td className="py-2 font-bold text-blue-700">{r.total_payable_periods}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Nhật ký check-in / check-out tháng {month}</CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-3">Ngày</th>
                  <th className="py-2 pr-3">Mã</th>
                  <th className="py-2 pr-3">Nhân sự</th>
                  <th className="py-2 pr-3">Giờ vào</th>
                  <th className="py-2 pr-3">Giờ ra</th>
                  <th className="py-2 pr-3">Trạng thái</th>
                  <th className="py-2">Ghi chú</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {logs.map((l) => (
                  <tr key={l.id}>
                    <td className="py-2 pr-3">{l.work_date}</td>
                    <td className="py-2 pr-3 font-mono text-xs">{l.staff_code}</td>
                    <td className="py-2 pr-3 font-medium">{l.staff_name}</td>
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
