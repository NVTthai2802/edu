"use client";

import React, { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateVi } from "@/lib/utils";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

interface RoleItem {
  id: string;
  code: string;
  name: string;
  description: string | null;
  permissions: string[];
}

interface AuditLogItem {
  id: string;
  actor_role: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  created_at: string;
}

export default function RolesAndAuditPage() {
  const [roles, setRoles] = useState<RoleItem[]>([]);
  const [logs, setLogs] = useState<AuditLogItem[]>([]);

  useEffect(() => {
    void Promise.all([
      apiRequest<RoleItem[]>("/api/v1/admin/roles").then(setRoles).catch(() => {}),
      apiRequest<AuditLogItem[]>("/api/v1/admin/audit-logs?limit=30").then(setLogs).catch(() => {}),
    ]);
  }, []);

  return (
    <RoleShell workspace="admin" title="Phân quyền Permission-based RBAC & Nhật ký Audit">
      <div className="space-y-6">
        <div className="grid gap-4 md:grid-cols-2">
          {roles.map((r) => (
            <Card key={r.id}>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle className="flex items-center gap-2">
                    <ShieldCheck className="h-4 w-4 text-blue-700" />
                    {r.name}
                  </CardTitle>
                  <Badge tone="primary">{r.permissions.length} quyền</Badge>
                </div>
              </CardHeader>
              <CardContent>
                <p className="mb-3 text-xs text-slate-500">{r.description}</p>
                <div className="flex flex-wrap gap-1.5">
                  {r.permissions.slice(0, 12).map((p) => (
                    <span
                      key={p}
                      className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-700"
                    >
                      {p}
                    </span>
                  ))}
                  {r.permissions.length > 12 && (
                    <span className="text-xs font-medium text-blue-700">
                      +{r.permissions.length - 12} quyền khác
                    </span>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Nhật ký Audit Bất biến (30 thao tác gần nhất)</CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-4">Thời gian</th>
                  <th className="py-2 pr-4">Hành động</th>
                  <th className="py-2 pr-4">Đối tượng</th>
                  <th className="py-2">Vai trò</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {logs.map((l) => (
                  <tr key={l.id}>
                    <td className="py-2 pr-4 text-xs text-slate-500">{formatDateVi(l.created_at)}</td>
                    <td className="py-2 pr-4 font-mono text-xs font-semibold">{l.action}</td>
                    <td className="py-2 pr-4 text-xs">{l.entity_type}</td>
                    <td className="py-2 text-xs">{l.actor_role || "system"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
