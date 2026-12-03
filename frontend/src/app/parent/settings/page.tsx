"use client";

import React, { useEffect, useState } from "react";
import { Lock, ShieldCheck, UserPlus } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export default function ParentSettingsPage() {
  const { user, refreshMe } = useAuth();
  const [pin, setPin] = useState("");
  const [inviteCode, setInviteCode] = useState("");
  const [message, setMessage] = useState("");
  const [consents, setConsents] = useState<Record<string, { allow_camera_snapshot_storage: boolean; retention_days: number }>>({});

  useEffect(() => {
    async function loadConsents() {
      if (!user?.children?.length) return;
      const map: Record<string, { allow_camera_snapshot_storage: boolean; retention_days: number }> = {};
      for (const c of user.children) {
        const res = await apiRequest<{ allow_camera_snapshot_storage: boolean; retention_days: number }>(
          `/api/v1/parents/consents/${c.id}`
        ).catch(() => ({ allow_camera_snapshot_storage: false, retention_days: 30 }));
        map[c.id] = res;
      }
      setConsents(map);
    }
    void loadConsents();
  }, [user]);

  async function savePin(e: React.FormEvent) {
    e.preventDefault();
    await apiRequest("/api/v1/auth/kid-mode/pin", { method: "PUT", body: { pin } });
    setPin("");
    setMessage("Đã cập nhật mã PIN Kid Mode thành công.");
    await refreshMe();
  }

  async function claimInvite(e: React.FormEvent) {
    e.preventDefault();
    await apiRequest("/api/v1/parents/claim-invite", {
      method: "POST",
      body: { invite_code: inviteCode },
    });
    setInviteCode("");
    setMessage("Đã liên kết thêm học sinh thành công!");
    await refreshMe();
  }

  async function toggleConsent(studentId: string, allow: boolean) {
    const res = await apiRequest<{ allow_camera_snapshot_storage: boolean; retention_days: number }>(
      `/api/v1/parents/consents/${studentId}`,
      { method: "PUT", body: { allow_camera_snapshot_storage: allow, retention_days: 30 } }
    );
    setConsents((prev) => ({ ...prev, [studentId]: res }));
    setMessage("Đã cập nhật quyền lưu ảnh Camera theo Nghị định 13/2023/NĐ-CP.");
  }

  return (
    <RoleShell workspace="parent" title="Cài đặt Phụ huynh & Quyền riêng tư">
      <div className="space-y-6">
        {message && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
            {message}
          </div>
        )}

        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Lock className="h-4 w-4 text-blue-700" />
                Mã PIN thoát Kid Mode
              </CardTitle>
              <CardDescription>Nhập 4–6 chữ số (mặc định demo: 1234)</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={savePin} className="flex gap-2">
                <Input
                  type="password"
                  inputMode="numeric"
                  pattern="\d{4,6}"
                  placeholder="VD: 1234"
                  value={pin}
                  onChange={(e) => setPin(e.target.value)}
                  required
                />
                <Button type="submit">Lưu PIN</Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <UserPlus className="h-4 w-4 text-emerald-600" />
                Liên kết thêm con bằng Mã mời
              </CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={claimInvite} className="flex gap-2">
                <Input
                  placeholder="Nhập mã mời 8 ký tự"
                  value={inviteCode}
                  onChange={(e) => setInviteCode(e.target.value.toUpperCase())}
                  required
                />
                <Button type="submit" variant="success">
                  Liên kết
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-blue-700" />
              Chấp thuận Lưu trữ Ảnh chụp vở/bài làm (Nghị định 13/2023/NĐ-CP)
            </CardTitle>
            <CardDescription>
              Camera nhận diện ngón tay/vẽ không khí chạy 100% trên trình duyệt, không lưu video.
              Tùy chọn dưới đây kiểm soát việc lưu ảnh chụp vở (tự xóa sau 30 ngày).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {(user?.children || []).map((child) => {
              const allowed = consents[child.id]?.allow_camera_snapshot_storage ?? false;
              return (
                <div
                  key={child.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-4"
                >
                  <div>
                    <p className="font-bold text-slate-900">{child.full_name}</p>
                    <p className="text-xs text-slate-500">
                      Trạng thái: {allowed ? "Cho phép lưu ảnh chấm vở (TTL 30 ngày)" : "Không lưu ảnh chụp"}
                    </p>
                  </div>
                  <Button
                    variant={allowed ? "outline" : "default"}
                    onClick={() => void toggleConsent(child.id, !allowed)}
                  >
                    {allowed ? "Tắt lưu trữ ảnh" : "Đồng ý cho phép lưu"}
                  </Button>
                </div>
              );
            })}
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
