"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, Download, FileSpreadsheet } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiRequest, downloadBlob } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatCard } from "@/components/shared/StatCard";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/input";

interface EarlyWarningOut {
  total_active_students: number;
  flagged_count: number;
  flagged_students: {
    student_id: string;
    student_code: string;
    student_name: string;
    unexcused_absences: number;
    low_mastery_kcs: number;
    risk_level: string;
  }[];
}

export default function AdminReportsPage() {
  const [classes, setClasses] = useState<{ id: string; name: string }[]>([]);
  const [classId, setClassId] = useState("");
  const [warningData, setWarningData] = useState<EarlyWarningOut | null>(null);

  useEffect(() => {
    void Promise.all([
      apiRequest<{ id: string; name: string }[]>("/api/v1/classes").then((rows) => {
        setClasses(rows);
        const preferred = rows.find((r) => r.name === "3A1") || rows[0];
        if (preferred) setClassId(preferred.id);
      }),
      apiRequest<EarlyWarningOut>("/api/v1/reports/school/early-warning").then(setWarningData).catch(() => {}),
    ]);
  }, []);

  const chartData = (warningData?.flagged_students || []).map((s) => ({
    name: s.student_name.split(" ").slice(-2).join(" "),
    vang: s.unexcused_absences,
    yccd_yeu: s.low_mastery_kcs,
  }));

  return (
    <RoleShell workspace="admin" title="Module 24: Dashboard Cảnh báo sớm & Xuất Học bạ PDF/Excel">
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <StatCard title="Tổng học sinh đang học" value={warningData?.total_active_students ?? 0} tone="blue" />
          <StatCard
            title="Học sinh cần quan tâm sớm"
            value={warningData?.flagged_count ?? 0}
            subtitle="Vắng không phép hoặc YCCĐ < 50%"
            icon={AlertTriangle}
            tone="rose"
          />
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Xuất Học bạ điện tử PDF (Unicode) & Sổ điểm Excel theo lớp</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center gap-3">
            <Select className="w-48" value={classId} onChange={(e) => setClassId(e.target.value)}>
              {classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </Select>
            <Button
              disabled={!classId}
              onClick={() => void downloadBlob(`/api/v1/reports/export/pdf?class_id=${classId}`, "hoc_ba_tt27.pdf")}
            >
              <Download className="h-4 w-4" />
              Xuất Học bạ PDF
            </Button>
            <Button
              variant="success"
              disabled={!classId}
              onClick={() => void downloadBlob(`/api/v1/reports/export/excel?class_id=${classId}`, "so_diem_tt27.xlsx")}
            >
              <FileSpreadsheet className="h-4 w-4" />
              Xuất Sổ điểm Excel
            </Button>
          </CardContent>
        </Card>

        {chartData.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle>Biểu đồ Cảnh báo sớm BGH</CardTitle>
            </CardHeader>
            <CardContent className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="name" />
                  <YAxis allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="yccd_yeu" name="YCCĐ chưa đạt (<50%)" fill="#1d4ed8" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="vang" name="Vắng không phép" fill="#e11d48" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader>
            <CardTitle>Danh sách học sinh được đánh dấu cảnh báo</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {(warningData?.flagged_students || []).map((st) => (
              <div key={st.student_id} className="flex items-center justify-between rounded-xl border border-slate-200 px-4 py-3 text-sm">
                <div>
                  <p className="font-bold">{st.student_name} ({st.student_code})</p>
                  <p className="text-xs text-slate-500">
                    Vắng không phép: {st.unexcused_absences} • YCCĐ dưới 50%: {st.low_mastery_kcs}
                  </p>
                </div>
                <Badge tone={st.risk_level === "high" ? "danger" : "warning"}>
                  {st.risk_level === "high" ? "Ưu tiên cao" : "Theo dõi"}
                </Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
