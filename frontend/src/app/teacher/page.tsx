"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { BookOpen, CheckSquare, ClipboardList, FileText, Sparkles, Star } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatCard } from "@/components/shared/StatCard";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export default function TeacherHomePage() {
  const [classesCount, setClassesCount] = useState(0);
  const [plansCount, setPlansCount] = useState(0);
  const [mealsConfirmed, setMealsConfirmed] = useState(0);

  useEffect(() => {
    void Promise.all([
      apiRequest<unknown[]>("/api/v1/classes").then((d) => setClassesCount(d.length)).catch(() => {}),
      apiRequest<unknown[]>("/api/v1/lesson-plans").then((d) => setPlansCount(d.length)).catch(() => {}),
      apiRequest<{ confirmed_meals_to_cook: number }>("/api/v1/attendance/meal-headcount")
        .then((d) => setMealsConfirmed(d.confirmed_meals_to_cook))
        .catch(() => {}),
    ]);
  }, []);

  return (
    <RoleShell workspace="teacher" title="Bàn làm việc Giáo viên">
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <StatCard title="Lớp học" value={classesCount} icon={BookOpen} tone="blue" />
          <StatCard title="Giáo án CV 2345" value={plansCount} icon={FileText} tone="emerald" />
          <StatCard title="Suất ăn báo bếp hôm nay" value={mealsConfirmed} icon={CheckSquare} tone="amber" />
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Tác vụ giảng dạy hằng ngày</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-3 sm:grid-cols-3">
            <Link href="/teacher/attendance">
              <Button variant="outline" className="w-full justify-start">
                <CheckSquare className="h-4 w-4 text-emerald-600" />
                Điểm danh 1 chạm / QR
              </Button>
            </Link>
            <Link href="/teacher/study-plans">
              <Button variant="outline" className="w-full justify-start">
                <Sparkles className="h-4 w-4 text-blue-700" />
                Duyệt Kế hoạch AI BKT (1 click)
              </Button>
            </Link>
            <Link href="/teacher/gradebook">
              <Button variant="outline" className="w-full justify-start">
                <ClipboardList className="h-4 w-4 text-amber-600" />
                Sổ điểm Thông tư 27
              </Button>
            </Link>
            <Link href="/teacher/lesson-plans">
              <Button variant="outline" className="w-full justify-start">
                <FileText className="h-4 w-4 text-blue-700" />
                Soạn Giáo án AI Copilot
              </Button>
            </Link>
            <Link href="/teacher/behavior">
              <Button variant="outline" className="w-full justify-start">
                <Star className="h-4 w-4 text-amber-500" />
                Tặng sao & Phiếu bé ngoan
              </Button>
            </Link>
            <Link href="/teacher/curriculum">
              <Button variant="outline" className="w-full justify-start">
                <BookOpen className="h-4 w-4 text-emerald-600" />
                Khung SGK & Giao bài
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
