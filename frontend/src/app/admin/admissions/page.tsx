"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, ClipboardCheck, GraduationCap, Plus, UserPlus } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateVi } from "@/lib/utils";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatCard } from "@/components/shared/StatCard";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

interface AcademicYear {
  id: string;
  name: string;
  is_current: boolean;
}

interface SchoolClass {
  id: string;
  name: string;
  grade_level: number;
}

interface Campaign {
  id: string;
  title: string;
  target_grade_level: number;
  quota: number;
  opens_at: string;
  closes_at: string;
  status: string;
  applications_count: number;
}

interface ApplicationRow {
  id: string;
  campaign_id: string;
  applicant_name: string;
  dob: string | null;
  parent_name: string;
  parent_phone: string;
  application_type: string;
  exam_room: string | null;
  exam_seat: number | null;
  exam_score: number | null;
  status: string;
  created_student_id: string | null;
}

interface EnrollResult {
  student_code: string;
  username: string;
  qr_raw_token: string;
  class_name: string;
}

export default function AdminAdmissionsPage() {
  const [years, setYears] = useState<AcademicYear[]>([]);
  const [classes, setClasses] = useState<SchoolClass[]>([]);
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [applications, setApplications] = useState<ApplicationRow[]>([]);
  const [selectedCampaignId, setSelectedCampaignId] = useState("");
  const [targetClassId, setTargetClassId] = useState("");
  const [scoreInputs, setScoreInputs] = useState<Record<string, string>>({});
  const [enrollResult, setEnrollResult] = useState<EnrollResult | null>(null);
  const [notice, setNotice] = useState("");

  // New campaign state
  const [newTitle, setNewTitle] = useState("");
  const [newQuota, setNewQuota] = useState("120");
  const [newGrade, setNewGrade] = useState("1");

  const load = useCallback(async () => {
    const [yrs, cls, camps, apps] = await Promise.all([
      apiRequest<AcademicYear[]>("/api/v1/academic-years").catch(() => []),
      apiRequest<SchoolClass[]>("/api/v1/classes").catch(() => []),
      apiRequest<{ items: Campaign[] }>("/api/v1/admissions/campaigns").catch(() => ({ items: [] })),
      apiRequest<{ items: ApplicationRow[] }>("/api/v1/admissions/applications").catch(() => ({ items: [] })),
    ]);
    setYears(yrs);
    setClasses(cls);
    if (cls.length > 0 && !targetClassId) {
      const g1 = cls.find((c) => c.grade_level === 1) || cls[0];
      setTargetClassId(g1.id);
    }
    setCampaigns(camps.items);
    if (camps.items.length > 0 && !selectedCampaignId) {
      setSelectedCampaignId(camps.items[0].id);
    }
    setApplications(apps.items);
  }, [selectedCampaignId, targetClassId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function createCampaign(e: React.FormEvent) {
    e.preventDefault();
    if (!newTitle.trim() || years.length === 0) return;
    const curYear = years.find((y) => y.is_current) || years[0];
    await apiRequest("/api/v1/admissions/campaigns", {
      method: "POST",
      body: {
        academic_year_id: curYear.id,
        title: newTitle.trim(),
        target_grade_level: Number(newGrade),
        quota: Number(newQuota),
        opens_at: new Date().toISOString().slice(0, 10),
        closes_at: new Date(Date.now() + 60 * 86400 * 1000).toISOString().slice(0, 10),
        status: "open",
      },
    });
    setNewTitle("");
    setNotice("Đã mở đợt tuyển sinh mới.");
    await load();
  }

  async function assignRooms(campId: string) {
    const res = await apiRequest<{ assigned_count: number }>(
      `/api/v1/admissions/campaigns/${campId}/assign-rooms`,
      { method: "POST", body: { room_prefix: "P.1", seats_per_room: 20 } }
    );
    setNotice(`Đã xếp phòng thi tự động cho ${res.assigned_count} hồ sơ.`);
    await load();
  }

  async function saveScore(appId: string) {
    const val = Number(scoreInputs[appId] ?? "8.5");
    if (Number.isNaN(val)) return;
    await apiRequest(`/api/v1/admissions/applications/${appId}/score`, {
      method: "PATCH",
      body: { exam_score: val, passing_score: 5.0 },
    });
    setNotice("Đã chấm điểm & cập nhật trạng thái trúng tuyển.");
    await load();
  }

  async function enrollApplicant(appId: string) {
    if (!targetClassId) return;
    const res = await apiRequest<EnrollResult>(
      `/api/v1/admissions/applications/${appId}/enroll`,
      { method: "POST", body: { class_id: targetClassId } }
    );
    setEnrollResult(res);
    setNotice(`Đã nhập học thành công cho học sinh ${res.student_code} vào lớp ${res.class_name}.`);
    await load();
  }

  const passedCount = applications.filter((a) => a.status === "passed").length;
  const enrolledCount = applications.filter((a) => a.status === "enrolled").length;

  return (
    <RoleShell workspace="admin" title="Module 7: Quản lý Tuyển sinh Lớp 1 & Nhập học Tự động">
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-4">
          <StatCard title="Đợt tuyển sinh" value={campaigns.length} icon={GraduationCap} tone="blue" />
          <StatCard title="Tổng hồ sơ nộp" value={applications.length} icon={UserPlus} tone="amber" />
          <StatCard title="Đủ điều kiện trúng tuyển" value={passedCount} icon={ClipboardCheck} tone="emerald" />
          <StatCard title="Đã nhập học (tạo HS)" value={enrolledCount} icon={CheckCircle2} tone="blue" />
        </div>

        {notice && (
          <div className="rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-800">
            {notice}
          </div>
        )}

        {enrollResult && (
          <Card className="border-emerald-200 bg-emerald-50/70">
            <CardContent className="space-y-1 pt-5 text-sm text-emerald-900">
              <p className="font-bold">Hồ sơ học sinh & Thẻ QR vừa khởi tạo:</p>
              <p>Mã HS: <strong>{enrollResult.student_code}</strong> • Tài khoản: <code>{enrollResult.username}</code> • Lớp: <strong>{enrollResult.class_name}</strong></p>
              <p>Mã QR đăng nhập (hiển thị 1 lần): <code className="rounded bg-white px-2 py-0.5 font-bold">{enrollResult.qr_raw_token}</code></p>
            </CardContent>
          </Card>
        )}

        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-5">
            <CardHeader>
              <CardTitle>Tạo đợt tuyển sinh mới</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={createCampaign} className="space-y-3">
                <Input
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="vd: Tuyển sinh Khối 1 đợt bổ sung"
                  required
                />
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="text-xs font-semibold text-slate-600">Khối lớp</label>
                    <Input type="number" min={1} max={5} value={newGrade} onChange={(e) => setNewGrade(e.target.value)} />
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-slate-600">Chỉ tiêu</label>
                    <Input type="number" min={1} value={newQuota} onChange={(e) => setNewQuota(e.target.value)} />
                  </div>
                </div>
                <Button type="submit" size="sm">
                  <Plus className="h-4 w-4" /> Mở đợt tuyển sinh
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card className="lg:col-span-7">
            <CardHeader>
              <CardTitle>Danh sách đợt tuyển sinh & Xếp phòng</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {campaigns.map((c) => (
                <div key={c.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-3">
                  <div>
                    <p className="font-semibold text-slate-900">{c.title}</p>
                    <p className="text-xs text-slate-500">
                      Khối {c.target_grade_level} • Chỉ tiêu {c.quota} • Đã nộp {c.applications_count} • {formatDateVi(c.opens_at)} – {formatDateVi(c.closes_at)}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={c.status} />
                    <Button size="sm" variant="outline" onClick={() => void assignRooms(c.id)}>
                      Xếp phòng & SBD tự động
                    </Button>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <CardTitle>Hồ sơ dự tuyển ({applications.length})</CardTitle>
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-slate-600">Lớp xếp khi nhập học:</span>
              <select
                value={targetClassId}
                onChange={(e) => setTargetClassId(e.target.value)}
                className="h-9 rounded-lg border border-slate-300 bg-white px-2.5 text-sm"
              >
                {classes.map((c) => (
                  <option key={c.id} value={c.id}>
                    Lớp {c.name} (Khối {c.grade_level})
                  </option>
                ))}
              </select>
            </div>
          </CardHeader>
          <CardContent>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="py-2.5 pr-3">Thí sinh</th>
                    <th className="py-2.5 pr-3">Phụ huynh</th>
                    <th className="py-2.5 pr-3">Phòng / SBD</th>
                    <th className="py-2.5 pr-3">Điểm KQ</th>
                    <th className="py-2.5 pr-3">Trạng thái</th>
                    <th className="py-2.5 text-right">Thao tác</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {applications.map((a) => (
                    <tr key={a.id}>
                      <td className="py-2.5 pr-3 font-medium text-slate-900">{a.applicant_name}</td>
                      <td className="py-2.5 pr-3 text-slate-600">
                        {a.parent_name} ({a.parent_phone})
                      </td>
                      <td className="py-2.5 pr-3 text-slate-700">
                        {a.exam_room ? `${a.exam_room} - SBD ${a.exam_seat}` : "Chưa xếp"}
                      </td>
                      <td className="py-2.5 pr-3">
                        {a.status !== "enrolled" ? (
                          <div className="flex items-center gap-1.5">
                            <Input
                              type="number"
                              step="0.5"
                              min={0}
                              max={10}
                              className="h-8 w-20"
                              value={scoreInputs[a.id] ?? (a.exam_score !== null ? String(a.exam_score) : "8.5")}
                              onChange={(e) => setScoreInputs((prev) => ({ ...prev, [a.id]: e.target.value }))}
                            />
                            <Button size="sm" variant="outline" onClick={() => void saveScore(a.id)}>
                              Lưu điểm
                            </Button>
                          </div>
                        ) : (
                          <span className="font-semibold">{a.exam_score ?? "—"}</span>
                        )}
                      </td>
                      <td className="py-2.5 pr-3">
                        <StatusBadge status={a.status} />
                      </td>
                      <td className="py-2.5 text-right">
                        {a.status === "passed" && (
                          <Button size="sm" onClick={() => void enrollApplicant(a.id)}>
                            Nhập học & Cấp QR
                          </Button>
                        )}
                        {a.status === "enrolled" && (
                          <span className="text-xs font-medium text-emerald-700">Đã tạo Student</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
