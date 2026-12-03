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
  staff_type: string;
  department: string;
  subject_specialty: string | null;
  department_group: string | null;
  phone: string | null;
  email: string | null;
  status: string;
}

const TEACHER_FIELDS: FieldSpec[] = [
  { name: "staff_code", label: "Mã giáo viên", required: true, placeholder: "GV010" },
  { name: "full_name", label: "Họ và tên", required: true },
  { name: "subject_specialty", label: "Chuyên môn", placeholder: "Toán / Tiếng Việt / Tiếng Anh" },
  { name: "department_group", label: "Tổ chuyên môn", placeholder: "Tổ Khối 3" },
  { name: "email", label: "Email", type: "email" },
  { name: "phone", label: "Số điện thoại" },
  {
    name: "role_code",
    label: "Vai trò hệ thống",
    type: "select",
    defaultValue: "homeroom_teacher",
    options: [
      { value: "homeroom_teacher", label: "Giáo viên chủ nhiệm" },
      { value: "subject_teacher", label: "Giáo viên bộ môn" },
      { value: "head_of_dept", label: "Tổ trưởng chuyên môn" },
    ],
  },
];

export default function TeachersPage() {
  const [rows, setRows] = useState<StaffRow[]>([]);
  const [open, setOpen] = useState(false);

  const load = useCallback(async () => {
    const data = await apiRequest<StaffRow[]>("/api/v1/staff?staff_type=teacher");
    setRows(data);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const columns: ColumnDef<StaffRow>[] = [
    { key: "code", header: "Mã GV", render: (r) => <span className="font-mono font-semibold">{r.staff_code}</span> },
    { key: "name", header: "Họ và tên", render: (r) => <span className="font-medium">{r.full_name}</span> },
    { key: "spec", header: "Chuyên môn", render: (r) => r.subject_specialty || "Tiểu học" },
    { key: "group", header: "Tổ CM", render: (r) => r.department_group || "—" },
    { key: "email", header: "Email", render: (r) => r.email || "—" },
    { key: "status", header: "Trạng thái", render: (r) => <StatusBadge status={r.status} /> },
  ];

  return (
    <RoleShell workspace="admin" title="Module 2: Quản lý Giáo viên">
      <DataTable
        data={rows}
        columns={columns}
        searchPlaceholder="Tìm giáo viên..."
        searchFilter={(r, q) =>
          r.full_name.toLowerCase().includes(q) || r.staff_code.toLowerCase().includes(q)
        }
        actions={
          <Button onClick={() => setOpen(true)}>
            <Plus className="h-4 w-4" />
            Thêm giáo viên
          </Button>
        }
      />
      <SchemaFormDialog
        open={open}
        onClose={() => setOpen(false)}
        title="Thêm hồ sơ Giáo viên"
        fields={TEACHER_FIELDS}
        onSubmit={async (vals) => {
          await apiRequest("/api/v1/teachers", {
            method: "POST",
            body: { ...vals, staff_type: "teacher", department: "to_chuyen_mon", email: vals.email || null },
          });
          await load();
        }}
      />
    </RoleShell>
  );
}
