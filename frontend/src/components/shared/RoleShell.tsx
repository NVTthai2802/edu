"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BookOpen,
  Building2,
  Calendar,
  Camera,
  CheckSquare,
  ClipboardList,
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
  { href: "/admin/students", label: "Học sinh & QR (Mod 1)", icon: GraduationCap, permission: "students:read" },
  { href: "/admin/teachers", label: "Giáo viên (Mod 2)", icon: Users, permission: "teachers:read" },
  { href: "/admin/staff", label: "Cán bộ & NV (Mod 3)", icon: Building2, permission: "staff:read" },
  { href: "/admin/parents", label: "Phụ huynh (Mod 4)", icon: Users, permission: "parents:read" },
  { href: "/admin/classes", label: "Năm học & Lớp (Mod 5)", icon: BookOpen, permission: "classes:read" },
  { href: "/admin/roles", label: "Phân quyền & Audit", icon: ShieldCheck, permission: "rbac:manage" },
  { href: "/admin/ai-lab", label: "AI Lab (ONNX/MediaPipe)", icon: Camera },
];

const TEACHER_NAV: NavItem[] = [
  { href: "/teacher", label: "Bàn làm việc GV", icon: Home },
  { href: "/admin/students", label: "Học sinh lớp", icon: GraduationCap, permission: "students:read" },
  { href: "/admin/ai-lab", label: "Thử nghiệm AI Lai", icon: Sparkles },
];

const PARENT_NAV: NavItem[] = [
  { href: "/parent", label: "Tổng quan Phụ huynh", icon: Home },
  { href: "/parent/settings", label: "PIN Kid Mode & Camera", icon: Lock },
];

const STUDENT_NAV: NavItem[] = [
  { href: "/student", label: "Góc học tập của bé", icon: Sparkles },
  { href: "/student/ai-camera", label: "Học qua Camera AI", icon: Camera },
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
      {/* Top Bar */}
      <header
        className={`sticky top-0 z-30 border-b ${
          isKid ? "border-sky-200 bg-white/95" : "border-slate-200 bg-white/95"
        } backdrop-blur`}
      >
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
        {/* Sidebar */}
        <aside
          className={`${
            sidebarOpen ? "fixed inset-y-16 left-0 z-40 block w-64 bg-white p-4 shadow-lg" : "hidden"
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

          {/* Placeholder icons reference so Wave 1-3 icons are ready */}
          <div className="mt-6 rounded-xl border border-slate-200 bg-white p-3.5 text-xs text-slate-600">
            <p className="font-semibold text-slate-800">Lộ trình 24 Module</p>
            <p className="mt-1">Đợt 0: Nền móng IAM + Mod 1–5 + Lõi AI đã sẵn sàng.</p>
          </div>
        </aside>

        {/* Main Content */}
        <main className="min-w-0 flex-1">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-2">
            <h1 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">{title}</h1>
          </div>
          {children}
        </main>
      </div>

      {/* Kid Mode PIN Exit Modal */}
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

// Keep unused icons exported or referenced cleanly in Wave 1-3 extensions
export const MODULE_ICON_REGISTRY = {
  Calendar,
  CheckSquare,
  ClipboardList,
  FileText,
  HeartPulse,
  MessageSquare,
  Package,
  ShoppingBag,
  Utensils,
};
