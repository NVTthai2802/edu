"use client";

import React, { useEffect, useState } from "react";
import { HeartPulse, Plus } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateVi } from "@/lib/utils";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";

interface HealthProfileRow {
  id: string;
  student_id: string;
  student_code: string;
  student_name: string;
  height_cm: number | null;
  weight_kg: number | null;
  bmi: number | null;
  allergies: string[];
}

interface MedicalVisitRow {
  id: string;
  student_name: string;
  visit_at: string;
  symptoms: string;
  temperature_c: number | null;
  action_taken: string;
}

export default function AdminMedicalPage() {
  const [profiles, setProfiles] = useState<HealthProfileRow[]>([]);
  const [visits, setVisits] = useState<MedicalVisitRow[]>([]);
  const [students, setStudents] = useState<{ id: string; full_name: string }[]>([]);
  const [studentId, setStudentId] = useState("");
  const [symptoms, setSymptoms] = useState("");
  const [temp, setTemp] = useState("37.5");
  const [action, setAction] = useState("");
  const [msg, setMsg] = useState("");

  async function load() {
    const [pr, vs, st] = await Promise.all([
      apiRequest<HealthProfileRow[]>("/api/v1/medical/profiles").catch(() => []),
      apiRequest<MedicalVisitRow[]>("/api/v1/medical/visits").catch(() => []),
      apiRequest<{ id: string; full_name: string }[]>("/api/v1/students").catch(() => []),
    ]);
    setProfiles(pr);
    setVisits(vs);
    setStudents(st);
    if (st[0] && !studentId) setStudentId(st[0].id);
  }

  useEffect(() => {
    void load();
  }, []);

  async function recordVisit(e: React.FormEvent) {
    e.preventDefault();
    await apiRequest("/api/v1/medical/visits", {
      method: "POST",
      body: {
        student_id: studentId,
        symptoms,
        temperature_c: temp ? Number(temp) : null,
        action_taken: action,
      },
    });
    setSymptoms("");
    setAction("");
    setMsg("Đã ghi nhận nhật ký phòng Y tế và gửi cảnh báo ngay cho Phụ huynh!");
    await load();
  }

  return (
    <RoleShell workspace="admin" title="Module 16: Y tế học đường & Cảnh báo Phụ huynh">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <HeartPulse className="h-5 w-5 text-rose-600" />
              Ghi nhận học sinh vào Phòng Y tế (Tự động báo PH)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={recordVisit} className="grid gap-3 sm:grid-cols-4">
              <Select value={studentId} onChange={(e) => setStudentId(e.target.value)}>
                {students.map((s) => <option key={s.id} value={s.id}>{s.full_name}</option>)}
              </Select>
              <Input value={symptoms} onChange={(e) => setSymptoms(e.target.value)} placeholder="Triệu chứng (vd: Sốt nhẹ)" required />
              <Input type="number" step="0.1" value={temp} onChange={(e) => setTemp(e.target.value)} placeholder="Nhiệt độ (°C)" />
              <Input value={action} onChange={(e) => setAction(e.target.value)} placeholder="Hướng xử trí" required />
              <Button type="submit" variant="danger">
                <Plus className="h-4 w-4" />
                Lưu & Báo Phụ huynh
              </Button>
            </form>
            {msg && <p className="mt-2 text-sm text-emerald-700">{msg}</p>}
          </CardContent>
        </Card>

        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Hồ sơ sức khỏe & Dị ứng</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {profiles.map((p) => (
                <div key={p.id} className="flex items-center justify-between rounded-xl border border-slate-200 p-3 text-sm">
                  <div>
                    <p className="font-bold">{p.student_name} ({p.student_code})</p>
                    <p className="text-xs text-slate-500">
                      Cao: {p.height_cm ?? "—"} cm • Nặng: {p.weight_kg ?? "—"} kg • BMI: {p.bmi ?? "—"}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {p.allergies.map((a) => <Badge key={a} tone="danger">Dị ứng: {a}</Badge>)}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Nhật ký Phòng Y tế</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {visits.map((v) => (
                <div key={v.id} className="rounded-xl border border-slate-200 p-3 text-sm">
                  <div className="flex justify-between">
                    <span className="font-bold">{v.student_name}</span>
                    <span className="text-xs text-slate-400">{formatDateVi(v.visit_at)}</span>
                  </div>
                  <p className="text-xs text-slate-600">
                    {v.symptoms} ({v.temperature_c ?? "—"}°C) → {v.action_taken}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </RoleShell>
  );
}
