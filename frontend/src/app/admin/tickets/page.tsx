"use client";

import React, { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

interface TicketRow {
  id: string;
  requester_name: string;
  department: string;
  subject: string;
  description: string;
  status: string;
}

export default function AdminTicketsPage() {
  const [tickets, setTickets] = useState<TicketRow[]>([]);
  async function load() {
    const rows = await apiRequest<TicketRow[]>("/api/v1/tickets").catch(() => []);
    setTickets(rows);
  }
  useEffect(() => {
    void load();
  }, []);

  async function resolve(id: string) {
    await apiRequest(`/api/v1/tickets/${id}/status`, {
      method: "PATCH",
      body: { status: "resolved", resolution_note: "Đã tiếp nhận và xử lý hoàn tất." },
    });
    await load();
  }

  return (
    <RoleShell workspace="admin" title="Module 22: Hộp thư Phiếu Hỗ trợ Phụ huynh">
      <div className="space-y-3">
        {tickets.length === 0 ? (
          <Card><CardContent className="pt-5 text-sm text-slate-500">Chưa có phiếu hỗ trợ nào.</CardContent></Card>
        ) : (
          tickets.map((t) => (
            <Card key={t.id}>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>{t.subject}</CardTitle>
                  <StatusBadge status={t.status} />
                </div>
              </CardHeader>
              <CardContent className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <div>
                  <p>{t.description}</p>
                  <p className="mt-1 text-xs text-slate-500">Từ: {t.requester_name} • Bộ phận: {t.department}</p>
                </div>
                {t.status !== "resolved" && (
                  <Button size="sm" variant="success" onClick={() => void resolve(t.id)}>
                    Đánh dấu đã giải quyết
                  </Button>
                )}
              </CardContent>
            </Card>
          ))
        )}
      </div>
    </RoleShell>
  );
}
