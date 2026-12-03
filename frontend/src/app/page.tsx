"use client";

import { useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Camera, GraduationCap, QrCode, ShieldCheck, Sparkles } from "lucide-react";
import { getHomeRouteForUser, useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

export default function HomePage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && user) {
      router.replace(getHomeRouteForUser(user));
    }
  }, [loading, user, router]);

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-700 text-white">
              <GraduationCap className="h-5 w-5" />
            </div>
            <div>
              <span className="text-base font-bold text-slate-900">EduPrimary AI</span>
              <p className="text-[11px] text-slate-500">ERP + LMS Tiểu học (Lớp 1–5)</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Link href="/admissions/apply">
              <Button variant="ghost" size="sm">
                Nộp hồ sơ Tuyển sinh
              </Button>
            </Link>
            <Link href="/qr-login">
              <Button variant="outline" size="sm">
                <QrCode className="h-4 w-4" />
                Thẻ QR Học sinh
              </Button>
            </Link>
            <Link href="/login">
              <Button size="sm">
                Đăng nhập
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
        <div className="max-w-3xl">
          <p className="text-xs font-bold uppercase tracking-wider text-blue-700">
            Chương trình GDPT 2018 • Thông tư 27/2020 • Nghị định 13/2023
          </p>
          <h1 className="mt-3 text-3xl font-bold tracking-tight text-slate-900 sm:text-5xl">
            Hệ Thống Quản Trị Trường Tiểu Học Tích Hợp AI Lai Tự Chủ
          </h1>
          <p className="mt-4 text-base leading-relaxed text-slate-600 sm:text-lg">
            Quản lý toàn diện 24 phân hệ nhà trường từ Hồ sơ học sinh, Điểm danh, Bán trú, Y tế,
            Sổ điểm Thông tư 27 đến Luyện tập Camera AI (MediaPipe + ONNX 0đ) và AI Copilot soạn
            giáo án Công văn 2345.
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <Link href="/login">
              <Button size="lg">
                Bắt đầu đăng nhập
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <Link href="/qr-login">
              <Button size="lg" variant="outline">
                <QrCode className="h-4 w-4" />
                Học sinh quét thẻ QR
              </Button>
            </Link>
            <Link href="/admissions/apply">
              <Button size="lg" variant="outline">
                Đăng ký Tuyển sinh Lớp 1
              </Button>
            </Link>
          </div>
        </div>

        <div className="mt-14 grid gap-5 sm:grid-cols-3">
          <Card>
            <CardContent className="space-y-2.5 pt-5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-700">
                <Camera className="h-5 w-5" />
              </div>
              <h2 className="text-base font-bold text-slate-900">Lõi AI Tự Chủ 0đ</h2>
              <p className="text-sm text-slate-600">
                MediaPipe WASM tự host, ONNX Runtime CPU (best/quickdraw), Đánh giá luyện đọc tiếng
                Việt và thuật toán BKT chạy hoàn toàn tự chủ.
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="space-y-2.5 pt-5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
                <Sparkles className="h-5 w-5" />
              </div>
              <h2 className="text-base font-bold text-slate-900">Kid Mode & Thẻ QR</h2>
              <p className="text-sm text-slate-600">
                Phụ huynh chuyển nhanh sang Góc học tập của bé chỉ với 1 chạm, khóa thoát bằng mã
                PIN 4 số hoặc học sinh quét thẻ QR tại lớp.
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="space-y-2.5 pt-5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-50 text-amber-700">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <h2 className="text-base font-bold text-slate-900">RBAC & Audit Bất Biến</h2>
              <p className="text-sm text-slate-600">
                Phân quyền chi tiết cho 10 nhóm vai trò nhà trường, kiểm soát sự đồng ý của phụ
                huynh về ảnh camera và ghi nhật ký bất biến.
              </p>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}
