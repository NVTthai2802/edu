"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { DataTable, type ColumnDef } from "@/components/shared/DataTable";
import { SchemaFormDialog, type FieldSpec } from "@/components/shared/SchemaFormDialog";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";

interface StaffRow {
  id: string;
  staff_code: string;
  full_name: string;
  department: string;
  department_group: string | null;
  email: string | null;
  status: string;
}

const DEPT_LABELS: Record<string, string> = {
  bgh: "Ban Giám hiệu",
  giao_vu: "Giáo vụ",
  hanh_chinh: "Hành chính",
  y_te: "Y tế học đường",
  bep_kho: "Bếp & Thủ kho",
};

const STAFF_FIELDS: FieldSpec[] = [
  { name: "staff_code", label: "Mã nhân viên", required: true, placeholder: "CB010" },
  { name: "full_name", label: "Họ và tên", required: true },
  {
    name: "department",
    label: "Phòng ban",
    type: "select",
    required: true,
    defaultValue: "hanh_chinh",
    options: [
      { value: "bgh", label: "Ban Giám hiệu" },
      { value: "giao_vu", label: "Giáo vụ" },
      { value: "hanh_chinh", label: "Hành chính" },
      { value: "y_te", label: "Y tế" },
      { value: "bep_kho", label: "Bếp / Thủ kho" },
    ],
  },
  { name: "email", label: "Email", type: "email" },
  { name: "phone", label: "Số điện thoại" },
];

export default function StaffPage() {
  const [rows, setRows] = useState<StaffRow[]>([]);
  const [open, setOpen] = useState(false);

  const load = useCallback(async () => {
    const data = await apiRequest<StaffRow[]>("/api/v1/staff?staff_type=staff");
    setRows(data);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const columns: ColumnDef<StaffRow>[] = [
    { key: "code", header: "Mã NV", render: (r) => <span className="font-mono font-semibold">{r.staff_code}</span> },
    { key: "name", header: "Họ và tên", render: (r) => <span className="font-medium">{r.full_name}</span> },
    { key: "dept", header: "Phòng ban", render: (r) => DEPT_LABELS[r.department] || r.department },
    { key: "email", header: "Email", render: (r) => r.email || "—" },
    { key: "status", header: "Trạng thái", render: (r) => <StatusBadge status={r.status} /> },
  ];

  return (
    <RoleShell workspace="admin" title="Module 3: Quản lý Cán bộ & Nhân viên">
      <DataTable
        data={rows}
        columns={columns}
        searchPlaceholder="Tìm cán bộ..."
        searchFilter={(r, q) =>
          r.full_name.toLowerCase().includes(q) || r.staff_code.toLowerCase().includes(q)
        }
        actions={
          <Button onClick={() => setOpen(true)}>
            <Plus className="h-4 w-4" />
            Thêm nhân viên
          </Button>
        }
      />
      <SchemaFormDialog
        open={open}
        onClose={() => setOpen(false)}
        title="Thêm hồ sơ Cán bộ / Nhân viên"
        fields={STAFF_FIELDS}
        onSubmit={async (vals) => {
          const roleMap: Record<string, string> = {
            bgh: "admin_bgh",
            giao_vu: "academic_affairs",
            hanh_chinh: "administration",
            y_te: "medical_staff",
            bep_kho: "kitchen_warehouse",
          };
          const dept = String(vals.department || "hanh_chinh");
          await apiRequest("/api/v1/staff", {
            method: "POST",
            body: {
              ...vals,
              staff_type: "staff",
              role_code: roleMap[dept] || "administration",
              email: vals.email || null,
            },
          });
          await load();
        }}
      />
    </RoleShell>
  );
}
