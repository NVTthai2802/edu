"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { BookOpen, Camera, GraduationCap, Sparkles } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatCard } from "@/components/shared/StatCard";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export default function TeacherHomePage() {
  const [classesCount, setClassesCount] = useState(0);
  const [studentsCount, setStudentsCount] = useState(0);

  useEffect(() => {
    void Promise.all([
      apiRequest<unknown[]>("/api/v1/classes").then((d) => setClassesCount(d.length)).catch(() => {}),
      apiRequest<unknown[]>("/api/v1/students").then((d) => setStudentsCount(d.length)).catch(() => {}),
    ]);
  }, []);

  return (
    <RoleShell workspace="teacher" title="Không gian Giáo viên (Đợt 0)">
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <StatCard title="Lớp đang phụ trách" value={classesCount} icon={BookOpen} tone="blue" />
          <StatCard title="Tổng số học sinh" value={studentsCount} icon={GraduationCap} tone="emerald" />
        </div>
        <Card>
          <CardHeader>
            <CardTitle>Truy cập nhanh công cụ Đợt 0</CardTitle>
            <CardDescription>
              Sẵn sàng cho các phân hệ Dạy học, Điểm danh, Sổ điểm TT27 và Giáo án AI Copilot ở Đợt 1.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-3">
            <Link href="/admin/students">
              <Button variant="outline">
                <GraduationCap className="h-4 w-4" />
                Danh sách học sinh & Thẻ QR
              </Button>
            </Link>
            <Link href="/admin/ai-lab">
              <Button>
                <Camera className="h-4 w-4" />
                Kiểm thử Camera AI & Luyện đọc
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
