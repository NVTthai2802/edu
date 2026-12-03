"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { GraduationCap, KeyRound, QrCode, UserCheck } from "lucide-react";
import { getHomeRouteForUser, useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

const DEMO_ACCOUNTS = [
  { label: "BGH / Admin", email: "admin@truongtieuhoc.edu.vn", pass: "School@2026" },
  { label: "Tổ trưởng CM", email: "totruong@truongtieuhoc.edu.vn", pass: "School@2026" },
  { label: "GVCN Lớp 3A1", email: "gvcn3a1@truongtieuhoc.edu.vn", pass: "School@2026" },
  { label: "GV Bộ môn", email: "gvbm@truongtieuhoc.edu.vn", pass: "School@2026" },
  { label: "Giáo vụ", email: "giaovu@truongtieuhoc.edu.vn", pass: "School@2026" },
  { label: "Hành chính", email: "hanhchinh@truongtieuhoc.edu.vn", pass: "School@2026" },
  { label: "Y tế", email: "yte@truongtieuhoc.edu.vn", pass: "School@2026" },
  { label: "Bếp & Thủ kho", email: "bepkho@truongtieuhoc.edu.vn", pass: "School@2026" },
  { label: "Phụ huynh (PIN 1234)", email: "phuhuynh1@truongtieuhoc.edu.vn", pass: "Phuhuynh@2026" },
];

export default function LoginPage() {
  const { loginWithPassword } = useAuth();
  const router = useRouter();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function doLogin(id: string, pwd: string) {
    setSubmitting(true);
    setError("");
    try {
      const user = await loginWithPassword(id, pwd);
      router.push(getHomeRouteForUser(user));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Đăng nhập thất bại.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10">
      <div className="grid w-full max-w-4xl gap-6 md:grid-cols-12">
        <Card className="md:col-span-6">
          <CardHeader>
            <div className="flex items-center gap-2.5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-700 text-white">
                <GraduationCap className="h-5 w-5" />
              </div>
              <div>
                <CardTitle>Đăng nhập EduPrimary AI</CardTitle>
                <CardDescription>Dành cho BGH, Giáo viên, Nhân viên & Phụ huynh</CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void doLogin(identifier, password);
              }}
              className="space-y-4"
            >
              <div className="space-y-1.5">
                <label className="text-sm font-medium text-slate-700">Email hoặc Tên đăng nhập</label>
                <Input
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  placeholder="vd: admin@truongtieuhoc.edu.vn"
                  required
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-sm font-medium text-slate-700">Mật khẩu</label>
                <Input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  required
                />
              </div>
              {error && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
                  {error}
                </div>
              )}
              <Button type="submit" className="w-full" disabled={submitting}>
                <KeyRound className="h-4 w-4" />
                {submitting ? "Đang xác thực..." : "Đăng nhập"}
              </Button>
            </form>

            <div className="space-y-2 border-t border-slate-100 pt-4">
              <Link href="/qr-login" className="block">
                <Button variant="outline" className="w-full">
                  <QrCode className="h-4 w-4" />
                  Học sinh đăng nhập bằng Thẻ QR
                </Button>
              </Link>
              <Link href="/admissions/apply" className="block">
                <Button variant="ghost" className="w-full text-blue-700">
                  Cổng Tuyển sinh Lớp 1 trực tuyến →
                </Button>
              </Link>
            </div>
          </CardContent>
        </Card>

        <Card className="md:col-span-6">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <UserCheck className="h-4 w-4 text-blue-700" />
              Tài khoản Demo theo 9 vai trò (1 chạm)
            </CardTitle>
            <CardDescription>
              Chọn nhanh vai trò để kiểm thử phân quyền RBAC và quy trình từng bộ phận
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  disabled={submitting}
                  onClick={() => {
                    setIdentifier(acc.email);
                    setPassword(acc.pass);
                    void doLogin(acc.email, acc.pass);
                  }}
                  className="flex flex-col items-start rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 text-left transition hover:border-blue-600 hover:bg-blue-50/60 cursor-pointer"
                >
                  <span className="text-sm font-semibold text-slate-900">{acc.label}</span>
                  <span className="text-xs text-slate-500 truncate w-full">{acc.email}</span>
                </button>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
