"use client";

import React, { useState } from "react";
import { Bell, Send } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";

export default function AdminNotificationsPage() {
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [scope, setScope] = useState("school");
  const [result, setResult] = useState<{ id: string; recipients_count: number } | null>(null);

  async function sendBroadcast(e: React.FormEvent) {
    e.preventDefault();
    const res = await apiRequest<{ id: string; recipients_count: number }>("/api/v1/notifications/broadcast", {
      method: "POST",
      body: { title, body, target_scope: scope, category: "announcement" },
    });
    setResult(res);
    setTitle("");
    setBody("");
  }

  return (
    <RoleShell workspace="admin" title="Module 15: Phát thông báo Toàn trường & Web Push">
      <Card className="max-w-2xl">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Bell className="h-5 w-5 text-blue-700" />
            Gửi thông báo mới
          </CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={sendBroadcast} className="space-y-4">
            <Select value={scope} onChange={(e) => setScope(e.target.value)}>
              <option value="school">Toàn trường (GV, NV & Phụ huynh)</option>
              <option value="parents">Tất cả Phụ huynh</option>
              <option value="teachers">Đội ngũ Giáo viên</option>
            </Select>
            <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Tiêu đề thông báo" required />
            <Textarea value={body} onChange={(e) => setBody(e.target.value)} placeholder="Nội dung chi tiết..." required />
            {result && (
              <p className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
                Đã phát thông báo tới {result.recipients_count} người nhận!
              </p>
            )}
            <Button type="submit">
              <Send className="h-4 w-4" />
              Gửi thông báo ngay
            </Button>
          </form>
        </CardContent>
      </Card>
    </RoleShell>
  );
}
