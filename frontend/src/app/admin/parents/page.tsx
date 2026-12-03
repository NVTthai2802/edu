"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { DataTable, type ColumnDef } from "@/components/shared/DataTable";
import { SchemaFormDialog, type FieldSpec } from "@/components/shared/SchemaFormDialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

interface ParentRow {
  id: string;
  full_name: string;
  phone: string | null;
  email: string | null;
  occupation: string | null;
  has_pin: boolean;
  children_names: string[];
}

const PARENT_FIELDS: FieldSpec[] = [
  { name: "full_name", label: "Họ và tên phụ huynh", required: true },
  { name: "phone", label: "Số điện thoại", required: true },
  { name: "email", label: "Email", type: "email" },
  { name: "occupation", label: "Nghề nghiệp" },
  { name: "kid_mode_pin", label: "Mã PIN Kid Mode (4 số)", defaultValue: "1234" },
];

export default function ParentsPage() {
  const [rows, setRows] = useState<ParentRow[]>([]);
  const [open, setOpen] = useState(false);

  const load = useCallback(async () => {
    const data = await apiRequest<ParentRow[]>("/api/v1/parents");
    setRows(data);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const columns: ColumnDef<ParentRow>[] = [
    { key: "name", header: "Phụ huynh", render: (r) => <span className="font-medium">{r.full_name}</span> },
    { key: "phone", header: "Điện thoại", render: (r) => r.phone || "—" },
    { key: "email", header: "Email", render: (r) => r.email || "—" },
    {
      key: "children",
      header: "Con đang liên kết",
      render: (r) =>
        r.children_names.length ? r.children_names.join(", ") : <span className="text-slate-400">Chưa liên kết</span>,
    },
    {
      key: "pin",
      header: "Kid PIN",
      render: (r) => (
        <Badge tone={r.has_pin ? "success" : "warning"}>
          {r.has_pin ? "Đã cài PIN" : "Chưa có PIN"}
        </Badge>
      ),
    },
  ];

  return (
    <RoleShell workspace="admin" title="Module 4: Quản lý Phụ huynh">
      <DataTable
        data={rows}
        columns={columns}
        searchPlaceholder="Tìm phụ huynh..."
        searchFilter={(r, q) =>
          r.full_name.toLowerCase().includes(q) || (r.phone || "").includes(q)
        }
        actions={
          <Button onClick={() => setOpen(true)}>
            <Plus className="h-4 w-4" />
            Thêm phụ huynh
          </Button>
        }
      />
      <SchemaFormDialog
        open={open}
        onClose={() => setOpen(false)}
        title="Thêm hồ sơ Phụ huynh"
        fields={PARENT_FIELDS}
        onSubmit={async (vals) => {
          await apiRequest("/api/v1/parents", {
            method: "POST",
            body: { ...vals, email: vals.email || null },
          });
          await load();
        }}
      />
    </RoleShell>
  );
}
