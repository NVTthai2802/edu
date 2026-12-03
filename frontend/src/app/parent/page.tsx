"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Award, Bell, BookOpen, Lock, Sparkles, UserCheck } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateVi } from "@/lib/utils";
import { useAuth } from "@/lib/auth";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

interface DigestData {
  student_name: string;
  stars_total: number;
  avg_mastery_percent: number;
  ability_cluster: string;
  digest_text: string;
}

interface NotifRow {
  id: string;
  title: string;
  body: string;
  category: string;
  read_at: string | null;
  created_at: string;
}

export default function ParentHomePage() {
  const { user, enterKidMode } = useAuth();
  const router = useRouter();
  const [digests, setDigests] = useState<Record<string, DigestData>>({});
  const [notifs, setNotifs] = useState<NotifRow[]>([]);

  useEffect(() => {
    async function load() {
      const nRows = await apiRequest<NotifRow[]>("/api/v1/notifications/me").catch(() => []);
      setNotifs(nRows.slice(0, 5));
      if (user?.children?.length) {
        const map: Record<string, DigestData> = {};
        for (const c of user.children) {
          const d = await apiRequest<DigestData>(`/api/v1/reports/student/${c.id}/parent-digest`).catch(() => null);
          if (d) map[c.id] = d;
        }
        setDigests(map);
      }
    }
    void load();
  }, [user]);

  async function handleEnterKid(studentId: string) {
    await enterKidMode(studentId);
    router.push("/student");
  }

  return (
    <RoleShell workspace="parent" title="Cổng Phụ huynh — Bản tin 30 giây & Kid Mode">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-emerald-600" />
              Con em của bạn & Bản tin học tập 30 giây
            </CardTitle>
            <CardDescription>
              Chuyển ngay sang Kid Mode cho bé học, hoặc xem nhanh mức độ thành thạo BKT tuần này.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 md:grid-cols-2">
            {(user?.children || []).map((child) => {
              const d = digests[child.id];
              return (
                <div key={child.id} className="space-y-3 rounded-xl border border-slate-200 bg-sky-50/60 p-4">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-base font-bold text-slate-900">{child.full_name}</p>
                      <p className="font-mono text-xs text-slate-500">Mã HS: {child.student_code}</p>
                    </div>
                    <Button variant="success" size="sm" onClick={() => void handleEnterKid(child.id)}>
                      <UserCheck className="h-4 w-4" />
                      Vào góc học tập
                    </Button>
                  </div>
                  {d && (
                    <div className="space-y-2 rounded-lg bg-white p-3 text-sm">
                      <div className="flex flex-wrap gap-2">
                        <Badge tone="primary">{d.ability_cluster}</Badge>
                        <Badge tone="success">Thành thạo BKT: {d.avg_mastery_percent}%</Badge>
                        <Badge tone="warning">
                          <Award className="h-3 w-3" /> {d.stars_total} sao
                        </Badge>
                      </div>
                      <p className="text-slate-700 leading-relaxed">{d.digest_text}</p>
                    </div>
                  )}
                </div>
              );
            })}
          </CardContent>
        </Card>

        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Bell className="h-4 w-4 text-blue-700" />
                Thông báo gần đây từ Nhà trường
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {notifs.length === 0 ? (
                <p className="text-sm text-slate-500">Chưa có thông báo mới.</p>
              ) : (
                notifs.map((n) => (
                  <div key={n.id} className="rounded-xl border border-slate-200 p-3 text-sm">
                    <div className="flex items-center justify-between gap-2">
                      <p className="font-bold text-slate-900">{n.title}</p>
                      <span className="text-xs text-slate-400">{formatDateVi(n.created_at)}</span>
                    </div>
                    <p className="mt-1 text-xs text-slate-600">{n.body}</p>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Tiện ích Phụ huynh</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5">
              <Link href="/parent/progress">
                <Button variant="outline" className="w-full justify-start">
                  <BookOpen className="h-4 w-4 text-blue-700" />
                  Xem chi tiết Sổ điểm Thông tư 27 & Kế hoạch ôn tập
                </Button>
              </Link>
              <Link href="/parent/attendance">
                <Button variant="outline" className="w-full justify-start">
                  <UserCheck className="h-4 w-4 text-emerald-600" />
                  Theo dõi Điểm danh & Gửi đơn xin nghỉ phép
                </Button>
              </Link>
              <Link href="/parent/settings">
                <Button variant="outline" className="w-full justify-start">
                  <Lock className="h-4 w-4 text-amber-600" />
                  Cài mã PIN Kid Mode & Quyền Camera (Nghị định 13)
                </Button>
              </Link>
            </CardContent>
          </Card>
        </div>
      </div>
    </RoleShell>
  );
}
