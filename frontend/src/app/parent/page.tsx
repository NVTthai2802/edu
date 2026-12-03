"use client";

import React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Lock, ShieldCheck, Sparkles, UserCheck } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export default function ParentHomePage() {
  const { user, enterKidMode } = useAuth();
  const router = useRouter();

  async function handleEnterKid(studentId: string) {
    await enterKidMode(studentId);
    router.push("/student");
  }

  return (
    <RoleShell workspace="parent" title="Cổng Phụ huynh — Đồng hành cùng con">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-emerald-600" />
              Chuyển nhanh sang Góc học tập của bé (Kid Mode)
            </CardTitle>
            <CardDescription>
              Giao diện chữ lớn, giọng đọc tự động cho bé tự học. Khi thoát cần nhập mã PIN 4 số của Phụ huynh.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-3 sm:grid-cols-2">
            {(user?.children || []).length === 0 ? (
              <p className="text-sm text-slate-500">
                Chưa có học sinh liên kết. Hãy vào Cài đặt để nhập mã mời từ nhà trường.
              </p>
            ) : (
              user?.children.map((child) => (
                <div
                  key={child.id}
                  className="flex items-center justify-between rounded-xl border border-slate-200 bg-sky-50/60 p-4"
                >
                  <div>
                    <p className="font-bold text-slate-900">{child.full_name}</p>
                    <p className="font-mono text-xs text-slate-500">Mã HS: {child.student_code}</p>
                  </div>
                  <Button variant="success" onClick={() => void handleEnterKid(child.id)}>
                    <UserCheck className="h-4 w-4" />
                    Vào góc học tập
                  </Button>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-blue-700" />
              Bảo mật Trẻ em & Cài đặt PIN
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Link href="/parent/settings">
              <Button variant="outline">
                <Lock className="h-4 w-4" />
                Cài mã PIN Kid Mode & Quyền Camera (Nghị định 13)
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
