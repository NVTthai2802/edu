"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { BookOpen, Building2, Camera, GraduationCap, ShieldCheck, Users } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatCard } from "@/components/shared/StatCard";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export default function AdminOverviewPage() {
  const { hasPermission } = useAuth();
  const [counts, setCounts] = useState({ students: 0, teachers: 0, staff: 0, classes: 0 });
  const [modelsReady, setModelsReady] = useState(0);

  useEffect(() => {
    async function load() {
      const [s, t, st, c, m] = await Promise.all([
        hasPermission("students:read") ? apiRequest<unknown[]>("/api/v1/students").catch(() => []) : Promise.resolve([]),
        hasPermission("teachers:read") ? apiRequest<unknown[]>("/api/v1/staff?staff_type=teacher").catch(() => []) : Promise.resolve([]),
        hasPermission("staff:read") ? apiRequest<unknown[]>("/api/v1/staff?staff_type=staff").catch(() => []) : Promise.resolve([]),
        hasPermission("classes:read") ? apiRequest<unknown[]>("/api/v1/classes").catch(() => []) : Promise.resolve([]),
        apiRequest<{ models: { loaded: boolean }[] }>("/api/v1/ai/models/status").catch(() => ({ models: [] })),
      ]);
      setCounts({ students: s.length, teachers: t.length, staff: st.length, classes: c.length });
      setModelsReady(m.models.filter((x) => x.loaded).length);
    }
    void load();
  }, [hasPermission]);

  return (
    <RoleShell workspace="admin" title="Bảng điều khiển Quản trị Trường Tiểu học">
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard title="Học sinh đang học" value={counts.students} subtitle="Module 1" icon={GraduationCap} tone="blue" />
          <StatCard title="Giáo viên" value={counts.teachers} subtitle="Module 2" icon={Users} tone="emerald" />
          <StatCard title="Cán bộ & Nhân viên" value={counts.staff} subtitle="Module 3" icon={Building2} tone="amber" />
          <StatCard title="Lớp học năm 2026–2027" value={counts.classes} subtitle={`AI ONNX sẵn sàng: ${modelsReady}`} icon={BookOpen} tone="blue" />
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Phân hệ Nền móng Đợt 0 (Đã kích hoạt)</CardTitle>
              <CardDescription>Quản trị nhân sự, lớp học và bảo mật quyền riêng tư</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-2 sm:grid-cols-2">
              <Link href="/admin/students">
                <Button variant="outline" className="w-full justify-start">
                  <GraduationCap className="h-4 w-4 text-blue-700" />
                  Học sinh, Excel & Thẻ QR
                </Button>
              </Link>
              <Link href="/admin/classes">
                <Button variant="outline" className="w-full justify-start">
                  <BookOpen className="h-4 w-4 text-emerald-600" />
                  Lớp học & Sắp lớp
                </Button>
              </Link>
              <Link href="/admin/parents">
                <Button variant="outline" className="w-full justify-start">
                  <Users className="h-4 w-4 text-amber-600" />
                  Phụ huynh & Mã mời
                </Button>
              </Link>
              <Link href="/admin/roles">
                <Button variant="outline" className="w-full justify-start">
                  <ShieldCheck className="h-4 w-4 text-blue-700" />
                  Ma trận RBAC & Audit
                </Button>
              </Link>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Kiểm thử Lõi AI Trích xuất từ Do-an-co-so</CardTitle>
              <CardDescription>MediaPipe tự host (1.2s hold), ONNX CPU & Document Extractor</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <p className="text-sm text-slate-600">
                Thử nghiệm trực tiếp nhận diện ngón tay, vẽ không khí (`quickdraw.onnx`, `best.onnx`),
                chấm luyện đọc tiếng Việt và trích xuất PDF/DOCX/PPTX.
              </p>
              <Link href="/admin/ai-lab">
                <Button>
                  <Camera className="h-4 w-4" />
                  Mở AI Lab (0đ API)
                </Button>
              </Link>
            </CardContent>
          </Card>
        </div>
      </div>
    </RoleShell>
  );
}
