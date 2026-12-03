"use client";

import React, { useCallback, useEffect, useState } from "react";
import { KeyRound, Plus, QrCode, Upload, UserPlus } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateVi } from "@/lib/utils";
import { RoleShell } from "@/components/shared/RoleShell";
import { DataTable, type ColumnDef } from "@/components/shared/DataTable";
import { SchemaFormDialog, type FieldSpec } from "@/components/shared/SchemaFormDialog";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";

interface StudentRow {
  id: string;
  student_code: string;
  full_name: string;
  dob: string | null;
  gender: string;
  status: string;
  boarding_enrolled: boolean;
  qr_token_version: number;
  class_names: string[];
}

interface QrResult {
  student_code: string;
  full_name: string;
  qr_token: string;
  qr_token_version: number;
  qr_image_data_url: string;
}

const STUDENT_FIELDS: FieldSpec[] = [
  { name: "student_code", label: "Mã học sinh", required: true, placeholder: "VD: HS006" },
  { name: "full_name", label: "Họ và tên", required: true, placeholder: "Nguyễn Văn An" },
  { name: "dob", label: "Ngày sinh", type: "date" },
  {
    name: "gender",
    label: "Giới tính",
    type: "select",
    defaultValue: "male",
    options: [
      { value: "male", label: "Nam" },
      { value: "female", label: "Nữ" },
    ],
  },
  { name: "boarding_enrolled", label: "Đăng ký ăn bán trú", type: "checkbox", defaultValue: true },
  { name: "address", label: "Địa chỉ", placeholder: "Hà Nội" },
];

export default function StudentsPage() {
  const [students, setStudents] = useState<StudentRow[]>([]);
  const [createOpen, setCreateOpen] = useState(false);
  const [qrData, setQrData] = useState<QrResult | null>(null);
  const [inviteInfo, setInviteInfo] = useState<{ student_name: string; invite_code: string } | null>(null);
  const [importMsg, setImportMsg] = useState("");

  const load = useCallback(async () => {
    const rows = await apiRequest<StudentRow[]>("/api/v1/students");
    setStudents(rows);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleExcelUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await apiRequest<{ created: number; updated: number; errors: string[] }>(
        "/api/v1/students/import-excel",
        { method: "POST", body: form, isFormData: true }
      );
      setImportMsg(`Đã nhập Excel: +${res.created} mới, ${res.updated} cập nhật.`);
      await load();
    } catch (err) {
      setImportMsg(err instanceof Error ? err.message : "Lỗi nhập Excel.");
    } finally {
      e.target.value = "";
    }
  }

  async function rotateQr(studentId: string) {
    const res = await apiRequest<QrResult>(`/api/v1/students/${studentId}/rotate-qr`, {
      method: "POST",
    });
    setQrData(res);
    await load();
  }

  async function generateInvite(studentId: string) {
    const res = await apiRequest<{ student_name: string; invite_code: string }>(
      `/api/v1/students/${studentId}/parent-invite`,
      { method: "POST" }
    );
    setInviteInfo(res);
  }

  const columns: ColumnDef<StudentRow>[] = [
    { key: "code", header: "Mã HS", sortValue: (r) => r.student_code, render: (r) => <span className="font-mono font-semibold">{r.student_code}</span> },
    { key: "name", header: "Họ và tên", sortValue: (r) => r.full_name, render: (r) => <span className="font-medium text-slate-900">{r.full_name}</span> },
    { key: "class", header: "Lớp", render: (r) => r.class_names.join(", ") || "Chưa xếp lớp" },
    { key: "dob", header: "Ngày sinh", render: (r) => formatDateVi(r.dob) },
    { key: "boarding", header: "Bán trú", render: (r) => (r.boarding_enrolled ? "Có ăn bán trú" : "Không") },
    { key: "status", header: "Trạng thái", render: (r) => <StatusBadge status={r.status} /> },
    {
      key: "actions",
      header: "Thao tác",
      render: (r) => (
        <div className="flex flex-wrap gap-1.5">
          <Button size="sm" variant="outline" onClick={() => void rotateQr(r.id)}>
            <QrCode className="h-3.5 w-3.5" />
            Cấp thẻ QR (v{r.qr_token_version})
          </Button>
          <Button size="sm" variant="secondary" onClick={() => void generateInvite(r.id)}>
            <KeyRound className="h-3.5 w-3.5" />
            Mã mời PH
          </Button>
        </div>
      ),
    },
  ];

  return (
    <RoleShell workspace="admin" title="Module 1: Quản lý Học sinh & Thẻ QR">
      <div className="space-y-4">
        {importMsg && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
            {importMsg}
          </div>
        )}

        <DataTable
          data={students}
          columns={columns}
          searchPlaceholder="Tìm theo mã HS hoặc họ tên..."
          searchFilter={(r, q) =>
            r.full_name.toLowerCase().includes(q) || r.student_code.toLowerCase().includes(q)
          }
          actions={
            <>
              <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-800 hover:bg-slate-50">
                <Upload className="h-4 w-4" />
                Import Excel (.xlsx)
                <input type="file" accept=".xlsx" className="hidden" onChange={handleExcelUpload} />
              </label>
              <Button onClick={() => setCreateOpen(true)}>
                <Plus className="h-4 w-4" />
                Thêm học sinh
              </Button>
            </>
          }
        />
      </div>

      <SchemaFormDialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Thêm hồ sơ Học sinh mới"
        fields={STUDENT_FIELDS}
        onSubmit={async (vals) => {
          await apiRequest("/api/v1/students", {
            method: "POST",
            body: { ...vals, dob: vals.dob || null },
          });
          await load();
        }}
      />

      <Dialog
        open={Boolean(qrData)}
        onClose={() => setQrData(null)}
        title="Thẻ QR Đăng nhập Học sinh"
        description="In thẻ này phát cho học sinh để quét tại lớp học."
      >
        {qrData && (
          <div className="flex flex-col items-center gap-3 text-center">
            <img src={qrData.qr_image_data_url} alt="Student QR" className="h-48 w-48 rounded-xl border border-slate-200 p-2" />
            <div>
              <p className="text-lg font-bold text-slate-900">{qrData.full_name}</p>
              <p className="text-sm text-slate-500">
                Mã HS: {qrData.student_code} • Phiên bản v{qrData.qr_token_version}
              </p>
              <p className="mt-2 rounded-lg bg-slate-100 px-3 py-1.5 font-mono text-xs text-slate-700 select-all">
                {qrData.qr_token}
              </p>
            </div>
          </div>
        )}
      </Dialog>

      <Dialog
        open={Boolean(inviteInfo)}
        onClose={() => setInviteInfo(null)}
        title="Mã mời liên kết Phụ huynh"
        description="Gửi mã này cho phụ huynh để liên kết 1–nhiều con."
      >
        {inviteInfo && (
          <div className="space-y-3 text-center">
            <UserPlus className="mx-auto h-10 w-10 text-blue-700" />
            <p className="text-sm text-slate-700">
              Học sinh: <strong>{inviteInfo.student_name}</strong>
            </p>
            <div className="rounded-xl border border-blue-200 bg-blue-50 py-3 font-mono text-2xl font-extrabold tracking-widest text-blue-800 select-all">
              {inviteInfo.invite_code}
            </div>
            <p className="text-xs text-slate-500">Mã mời có hiệu lực trong 7 ngày.</p>
          </div>
        )}
      </Dialog>
    </RoleShell>
  );
}
