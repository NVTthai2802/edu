"use client";

import React, { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { RealtimeChatPane } from "@/components/shared/RealtimeChatPane";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";

export default function ParentChatPage() {
  const [tickets, setTickets] = useState<{ id: string; subject: string; department: string; status: string }[]>([]);
  const [news, setNews] = useState<{ id: string; title: string; content: string }[]>([]);
  const [subject, setSubject] = useState("");
  const [dept, setDept] = useState("hanh_chinh");
  const [desc, setDesc] = useState("");

  async function loadExtras() {
    const [tk, nw] = await Promise.all([
      apiRequest<typeof tickets>("/api/v1/tickets").catch(() => []),
      apiRequest<typeof news>("/api/v1/news").catch(() => []),
    ]);
    setTickets(tk);
    setNews(nw);
  }

  useEffect(() => {
    void loadExtras();
  }, []);

  async function submitTicket(e: React.FormEvent) {
    e.preventDefault();
    await apiRequest("/api/v1/tickets", {
      method: "POST",
      body: { department: dept, subject, description: desc },
    });
    setSubject("");
    setDesc("");
    await loadExtras();
  }

  return (
    <RoleShell workspace="parent" title="Module 22: Chat GVCN, Hỗ trợ & Bản tin Trường">
      <div className="space-y-6">
        <RealtimeChatPane />

        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Gửi Phiếu Hỗ trợ tới Nhà trường</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <form onSubmit={submitTicket} className="space-y-3">
                <Select value={dept} onChange={(e) => setDept(e.target.value)}>
                  <option value="hanh_chinh">Phòng Hành chính</option>
                  <option value="giao_vu">Phòng Giáo vụ</option>
                  <option value="y_te">Phòng Y tế</option>
                  <option value="bep_kho">Bếp bán trú & Đồng phục</option>
                </Select>
                <Input value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="Tiêu đề cần hỗ trợ" required />
                <Textarea value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Nội dung chi tiết..." required />
                <Button type="submit">
                  <Plus className="h-4 w-4" />
                  Gửi Ticket hỗ trợ
                </Button>
              </form>
              <div className="space-y-2">
                {tickets.map((t) => (
                  <div key={t.id} className="flex items-center justify-between rounded-lg border border-slate-100 px-3 py-2 text-xs">
                    <span className="font-semibold">{t.subject}</span>
                    <StatusBadge status={t.status} />
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Bản tin Trường học</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {news.map((n) => (
                <div key={n.id} className="rounded-xl border border-slate-200 p-3.5 text-sm">
                  <p className="font-bold text-slate-900">{n.title}</p>
                  <p className="mt-1 text-xs text-slate-600">{n.content}</p>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </RoleShell>
  );
}
