"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Plus, Users } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { DataTable, type ColumnDef } from "@/components/shared/DataTable";
import { SchemaFormDialog, type FieldSpec } from "@/components/shared/SchemaFormDialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";

interface AcademicYear {
  id: string;
  name: string;
  is_current: boolean;
}

interface SchoolClassRow {
  id: string;
  academic_year_id: string;
  grade_level: number;
  name: string;
  class_type: string;
  homeroom_teacher_name: string | null;
  room_name: string | null;
  capacity: number;
  student_count: number;
}

interface StudentSimple {
  id: string;
  student_code: string;
  full_name: string;
}

export default function ClassesPage() {
  const [years, setYears] = useState<AcademicYear[]>([]);
  const [classes, setClasses] = useState<SchoolClassRow[]>([]);
  const [allStudents, setAllStudents] = useState<StudentSimple[]>([]);
  const [createOpen, setCreateOpen] = useState(false);
  const [rosterClass, setRosterClass] = useState<SchoolClassRow | null>(null);
  const [rosterStudents, setRosterStudents] = useState<{ student_id: string; student_code: string; full_name: string }[]>([]);
  const [selectedStudentId, setSelectedStudentId] = useState("");

  const load = useCallback(async () => {
    const [y, c, s] = await Promise.all([
      apiRequest<AcademicYear[]>("/api/v1/academic-years"),
      apiRequest<SchoolClassRow[]>("/api/v1/classes"),
      apiRequest<StudentSimple[]>("/api/v1/students").catch(() => []),
    ]);
    setYears(y);
    setClasses(c);
    setAllStudents(s);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function openRoster(cls: SchoolClassRow) {
    setRosterClass(cls);
    const enrolled = await apiRequest<{ student_id: string; student_code: string; full_name: string }[]>(
      `/api/v1/classes/${cls.id}/enrollments`
    );
    setRosterStudents(enrolled);
  }

  async function addStudentToRoster() {
    if (!rosterClass || !selectedStudentId) return;
    await apiRequest(`/api/v1/classes/${rosterClass.id}/enrollments`, {
      method: "POST",
      body: { student_ids: [selectedStudentId] },
    });
    setSelectedStudentId("");
    await openRoster(rosterClass);
    await load();
  }

  const classFields: FieldSpec[] = [
    {
      name: "academic_year_id",
      label: "Năm học",
      type: "select",
      required: true,
      defaultValue: years.find((y) => y.is_current)?.id || years[0]?.id || "",
      options: years.map((y) => ({ value: y.id, label: y.name })),
    },
    {
      name: "grade_level",
      label: "Khối lớp (1–5)",
      type: "number",
      required: true,
      defaultValue: 3,
    },
    { name: "name", label: "Tên lớp", required: true, placeholder: "VD: 3A2" },
    {
      name: "class_type",
      label: "Loại lớp",
      type: "select",
      required: true,
      defaultValue: "homeroom",
      options: [
        { value: "homeroom", label: "Lớp chủ nhiệm (Mặc định)" },
        { value: "club", label: "Lớp CLB / Tăng cường" },
        { value: "moving", label: "Lớp Moving" },
      ],
    },
    { name: "room_name", label: "Phòng học", placeholder: "P.302" },
    { name: "capacity", label: "Sĩ số tối đa", type: "number", defaultValue: 36 },
  ];

  const columns: ColumnDef<SchoolClassRow>[] = [
    { key: "name", header: "Tên lớp", render: (r) => <span className="font-bold text-slate-900">{r.name}</span> },
    { key: "grade", header: "Khối", render: (r) => `Khối ${r.grade_level}` },
    {
      key: "type",
      header: "Mô hình",
      render: (r) => <Badge tone={r.class_type === "homeroom" ? "primary" : "warning"}>{r.class_type}</Badge>,
    },
    { key: "teacher", header: "GV Chủ nhiệm", render: (r) => r.homeroom_teacher_name || "Chưa phân công" },
    { key: "room", header: "Phòng", render: (r) => r.room_name || "—" },
    { key: "count", header: "Sĩ số", render: (r) => `${r.student_count} / ${r.capacity}` },
    {
      key: "actions",
      header: "Thao tác",
      render: (r) => (
        <Button size="sm" variant="outline" onClick={() => void openRoster(r)}>
          <Users className="h-3.5 w-3.5" />
          Danh sách lớp
        </Button>
      ),
    },
  ];

  return (
    <RoleShell workspace="admin" title="Module 5: Năm học & Lớp học">
      <DataTable
        data={classes}
        columns={columns}
        searchPlaceholder="Tìm lớp học..."
        searchFilter={(r, q) => r.name.toLowerCase().includes(q)}
        actions={
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" />
            Mở lớp mới
          </Button>
        }
      />

      <SchemaFormDialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Tạo lớp học mới"
        fields={classFields}
        onSubmit={async (vals) => {
          await apiRequest("/api/v1/classes", { method: "POST", body: vals });
          await load();
        }}
      />

      <Dialog
        open={Boolean(rosterClass)}
        onClose={() => setRosterClass(null)}
        title={`Danh sách lớp ${rosterClass?.name || ""}`}
      >
        <div className="space-y-4">
          <div className="flex gap-2">
            <select
              value={selectedStudentId}
              onChange={(e) => setSelectedStudentId(e.target.value)}
              className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">-- Chọn học sinh để xếp vào lớp --</option>
              {allStudents.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.student_code} — {s.full_name}
                </option>
              ))}
            </select>
            <Button onClick={addStudentToRoster} disabled={!selectedStudentId}>
              Thêm vào lớp
            </Button>
          </div>
          <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">
            {rosterStudents.length === 0 ? (
              <li className="p-4 text-center text-sm text-slate-500">Chưa có học sinh nào trong lớp.</li>
            ) : (
              rosterStudents.map((st) => (
                <li key={st.student_id} className="flex items-center justify-between px-4 py-2.5 text-sm">
                  <span className="font-medium">{st.full_name}</span>
                  <span className="font-mono text-xs text-slate-500">{st.student_code}</span>
                </li>
              ))
            )}
          </ul>
        </div>
      </Dialog>
    </RoleShell>
  );
}
