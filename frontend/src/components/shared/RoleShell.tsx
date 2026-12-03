"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Award,
  BarChart3,
  Bell,
  BookOpen,
  Building2,
  Calendar,
  Camera,
  CheckSquare,
  ClipboardList,
  Clock,
  Compass,
  Cpu,
  FileCheck,
  FileText,
  GraduationCap,
  HeartPulse,
  Home,
  Lock,
  LogOut,
  Menu,
  MessageSquare,
  Package,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Star,
  UserPlus,
  Users,
  Utensils,
  X,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  permission?: string;
}

const ADMIN_NAV: NavItem[] = [
  { href: "/admin", label: "Tổng quan Trường", icon: Home },
  { href: "/admin/admissions", label: "Tuyển sinh (Mod 7)", icon: UserPlus, permission: "admissions:read" },
  { href: "/admin/students", label: "Học sinh & QR (Mod 1)", icon: GraduationCap, permission: "students:read" },
  { href: "/admin/teachers", label: "Giáo viên (Mod 2)", icon: Users, permission: "teachers:read" },
  { href: "/admin/staff", label: "Cán bộ & NV (Mod 3)", icon: Building2, permission: "staff:read" },
  { href: "/admin/parents", label: "Phụ huynh (Mod 4)", icon: Users, permission: "parents:read" },
  { href: "/admin/classes", label: "Năm học & Lớp (Mod 5)", icon: BookOpen, permission: "classes:read" },
  { href: "/admin/curriculum", label: "Khung SGK & Bài tập (Mod 6)", icon: Sparkles, permission: "curriculum:read" },
  { href: "/admin/lesson-plans", label: "Duyệt Giáo án (Mod 26)", icon: FileCheck, permission: "lesson_plans:read" },
  { href: "/admin/timetables", label: "Thời khóa biểu (Mod 11)", icon: Calendar, permission: "timetable:read" },
  { href: "/admin/timesheets", label: "Chấm công & Tiết dạy (Mod 25)", icon: Clock, permission: "timesheets:read" },
  { href: "/admin/menus", label: "Thực đơn & Dị ứng (Mod 9)", icon: Utensils, permission: "menus:read" },
  { href: "/admin/medical", label: "Y tế học đường (Mod 16)", icon: HeartPulse, permission: "medical:read" },
  { href: "/admin/orders", label: "Đơn Đồng phục & SGK (Mod 19)", icon: ShoppingBag, permission: "orders:read" },
  { href: "/admin/inventory", label: "Quản lý Đa kho (Mod 20)", icon: Package, permission: "inventory:read" },
  { href: "/admin/tasks", label: "Giao việc nội bộ (Mod 10)", icon: CheckSquare, permission: "tasks:read" },
  { href: "/admin/events", label: "Sự kiện & Dã ngoại (Mod 12)", icon: Calendar, permission: "events:read" },
  { href: "/admin/surveys", label: "Khảo sát & Biểu đồ (Mod 18)", icon: BarChart3, permission: "surveys:read" },
  { href: "/admin/clubs", label: "Câu lạc bộ (Mod 21)", icon: Award, permission: "clubs:read" },
  { href: "/admin/news", label: "Tin tức & Kiểm duyệt (Mod 22)", icon: FileText, permission: "news:read" },
  { href: "/admin/tickets", label: "Phiếu hỗ trợ (Mod 22)", icon: MessageSquare, permission: "tickets:read" },
  { href: "/admin/notifications", label: "Thông báo (Mod 15)", icon: Bell, permission: "notifications:broadcast" },
  { href: "/admin/reports", label: "Báo cáo & Cảnh báo (Mod 24)", icon: BarChart3, permission: "reports:read" },
  { href: "/admin/ai-quota", label: "Quota & Cache AI", icon: Cpu, permission: "ai:admin" },
  { href: "/admin/roles", label: "Phân quyền & Audit", icon: ShieldCheck, permission: "rbac:manage" },
  { href: "/admin/roadmap", label: "Lộ trình Đợt 4 (Bus/VietQR)", icon: Compass },
  { href: "/admin/ai-lab", label: "AI Lab (ONNX/MediaPipe)", icon: Camera },
];

const TEACHER_NAV: NavItem[] = [
  { href: "/teacher", label: "Bàn làm việc GV", icon: Home },
  { href: "/teacher/attendance", label: "Điểm danh & Suất ăn (Mod 13)", icon: CheckSquare, permission: "attendance:read" },
  { href: "/teacher/behavior", label: "Khen thưởng & Sao (Mod 14)", icon: Star, permission: "behavior:read" },
  { href: "/teacher/gradebook", label: "Sổ điểm Thông tư 27 (Mod 23)", icon: ClipboardList, permission: "grades:read" },
  { href: "/teacher/study-plans", label: "Kế hoạch AI BKT (Mod 24)", icon: Sparkles, permission: "study_plans:read" },
  { href: "/teacher/lesson-plans", label: "Giáo án CV 2345 (Mod 26)", icon: FileText, permission: "lesson_plans:read" },
  { href: "/teacher/curriculum", label: "SGK & Giao bài (Mod 6)", icon: BookOpen, permission: "curriculum:read" },
  { href: "/teacher/timetable", label: "Thời khóa biểu (Mod 11)", icon: Calendar, permission: "timetable:read" },
  { href: "/teacher/timesheet", label: "Chấm công & Tiết dạy (Mod 25)", icon: Clock, permission: "timesheets:read" },
  { href: "/teacher/chat", label: "Chat Phụ huynh (Mod 22)", icon: MessageSquare, permission: "chat:use" },
  { href: "/teacher/menus-allergy", label: "Thực đơn & Dị ứng (Mod 9)", icon: Utensils, permission: "menus:read" },
  { href: "/teacher/tasks", label: "Công việc được giao (Mod 10)", icon: CheckSquare, permission: "tasks:read" },
];

const PARENT_NAV: NavItem[] = [
  { href: "/parent", label: "Tổng quan & Bản tin 30s", icon: Home },
  { href: "/parent/progress", label: "Học tập, Sổ điểm & Plan BKT", icon: BarChart3 },
  { href: "/parent/attendance", label: "Điểm danh & Xin nghỉ phép", icon: CheckSquare },
  { href: "/parent/menus-medical", label: "Thực đơn & Sổ Y tế", icon: HeartPulse },
  { href: "/parent/orders", label: "Đặt Đồng phục & SGK (Mod 19)", icon: ShoppingBag },
  { href: "/parent/chat", label: "Chat GVCN, Ticket & Tin tức", icon: MessageSquare },
  { href: "/parent/activities", label: "Sự kiện, CLB & Khảo sát", icon: Award },
  { href: "/parent/settings", label: "PIN Kid Mode & Camera", icon: Lock },
];

const STUDENT_NAV: NavItem[] = [
  { href: "/student", label: "Bài học của bé", icon: Sparkles },
  { href: "/student/ai-camera", label: "Luyện Camera AI (0đ)", icon: Camera },
  { href: "/student/badges", label: "Sao & Huy hiệu", icon: Award },
  { href: "/student/schedule", label: "Thời khóa biểu lớp", icon: Calendar },
  { href: "/student/menu", label: "Thực đơn hôm nay", icon: Utensils },
  { href: "/student/clubs", label: "Câu lạc bộ của bé", icon: Star },
];

const ROLE_LABELS: Record<string, string> = {
  admin_bgh: "BGH / Admin",
  head_of_dept: "Tổ trưởng CM",
  homeroom_teacher: "GV Chủ nhiệm",
  subject_teacher: "GV Bộ môn",
  academic_affairs: "Giáo vụ",
  administration: "Hành chính",
  medical_staff: "Y tế",
  kitchen_warehouse: "Bếp & Kho",
  parent: "Phụ huynh",
  student: "Học sinh",
};

export function RoleShell({
  workspace,
  title,
  children,
}: {
  workspace: "admin" | "teacher" | "parent" | "student";
  title: string;
  children: React.ReactNode;
}) {
  const { user, loading, logout, hasPermission, exitKidModeWithPin } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [pinDialogOpen, setPinDialogOpen] = useState(false);
  const [pinValue, setPinValue] = useState("");
  const [pinError, setPinError] = useState("");

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="rounded-xl border border-slate-200 bg-white px-6 py-4 text-sm font-medium text-slate-600 shadow-xs">
          Đang tải không gian làm việc...
        </div>
      </div>
    );
  }

  const rawNav =
    workspace === "student"
      ? STUDENT_NAV
      : workspace === "parent"
      ? PARENT_NAV
      : workspace === "teacher"
      ? TEACHER_NAV
      : ADMIN_NAV;

  const navItems = rawNav.filter((item) => !item.permission || hasPermission(item.permission));

  async function handleExitKidMode(e: React.FormEvent) {
    e.preventDefault();
    setPinError("");
    try {
      await exitKidModeWithPin(pinValue);
      setPinDialogOpen(false);
      setPinValue("");
      router.push("/parent");
    } catch (err) {
      setPinError(err instanceof Error ? err.message : "Mã PIN không chính xác.");
    }
  }

  const isKid = workspace === "student" || user.kid_mode;

  return (
    <div className={`min-h-screen ${isKid ? "bg-sky-50/70" : "bg-slate-50"}`}>
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden cursor-pointer"
              aria-label="Mở menu"
            >
              {sidebarOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <Link href={`/${workspace}`} className="flex items-center gap-2.5">
              <div
                className={`flex h-9 w-9 items-center justify-center rounded-xl font-bold text-white ${
                  isKid ? "bg-emerald-600" : "bg-blue-700"
                }`}
              >
                <GraduationCap className="h-5 w-5" />
              </div>
              <div>
                <span className="text-sm font-bold text-slate-900">EduPrimary AI</span>
                <p className="text-[11px] text-slate-500">Tiểu học Số — CT GDPT 2018</p>
              </div>
            </Link>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <p className="text-sm font-semibold text-slate-900">{user.full_name}</p>
              <div className="flex justify-end gap-1">
                {user.roles.map((r) => (
                  <Badge key={r} tone={isKid ? "success" : "primary"}>
                    {ROLE_LABELS[r] || r}
                  </Badge>
                ))}
              </div>
            </div>

            {user.kid_mode ? (
              <Button variant="warning" size="sm" onClick={() => setPinDialogOpen(true)}>
                <Lock className="h-4 w-4" />
                Thoát Kid Mode
              </Button>
            ) : (
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  logout();
                  router.push("/login");
                }}
              >
                <LogOut className="h-4 w-4" />
                <span className="hidden sm:inline">Đăng xuất</span>
              </Button>
            )}
          </div>
        </div>
      </header>

      <div className="mx-auto flex max-w-7xl gap-6 px-4 py-6 sm:px-6">
        <aside
          className={`${
            sidebarOpen ? "fixed inset-y-16 left-0 z-40 block w-64 overflow-y-auto bg-white p-4 shadow-lg" : "hidden"
          } lg:static lg:block lg:w-64 lg:shrink-0`}
        >
          <nav className="space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setSidebarOpen(false)}
                  className={`flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors ${
                    active
                      ? isKid
                        ? "bg-emerald-600 text-white shadow-xs"
                        : "bg-blue-700 text-white shadow-xs"
                      : "text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </aside>

        <main className="min-w-0 flex-1">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-2">
            <h1 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">{title}</h1>
          </div>
          {children}
        </main>
      </div>

      <Dialog
        open={pinDialogOpen}
        onClose={() => setPinDialogOpen(false)}
        title="Nhập mã PIN Phụ huynh"
        description="Xác thực mã PIN 4 số để quay lại tài khoản Phụ huynh (mặc định demo: 1234)."
      >
        <form onSubmit={handleExitKidMode} className="space-y-4">
          <Input
            type="password"
            inputMode="numeric"
            maxLength={6}
            placeholder="Nhập mã PIN (ví dụ: 1234)"
            value={pinValue}
            onChange={(e) => setPinValue(e.target.value)}
            required
          />
          {pinError && <p className="text-sm text-rose-600">{pinError}</p>}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setPinDialogOpen(false)}>
              Ở lại học tiếp
            </Button>
            <Button type="submit">Xác nhận thoát</Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}

export const FUTURE_ICON_SET = {
  HeartPulse,
  MessageSquare,
  Package,
  ShoppingBag,
  Utensils,
};
