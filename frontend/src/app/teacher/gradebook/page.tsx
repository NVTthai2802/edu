"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Save } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";

interface GradeRow {
  student_id: string;
  student_code: string;
  student_name: string;
  level: string;
  exam_score: number | null;
  teacher_comment: string;
  locked: boolean;
}

export default function TeacherGradebookPage() {
  const [classes, setClasses] = useState<{ id: string; name: string; academic_year_id: string }[]>([]);
  const [subjects, setSubjects] = useState<{ id: string; name: string }[]>([]);
  const [classId, setClassId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [termCode, setTermCode] = useState("mid_1");
  const [rows, setRows] = useState<GradeRow[]>([]);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    void Promise.all([
      apiRequest<{ id: string; name: string; academic_year_id: string }[]>("/api/v1/classes"),
      apiRequest<{ id: string; name: string }[]>("/api/v1/curriculum/subjects"),
    ]).then(([cRows, sRows]) => {
      setClasses(cRows);
      setSubjects(sRows);
      const preferred = cRows.find((r) => r.name === "3A1") || cRows[0];
      if (preferred) setClassId(preferred.id);
      if (sRows[0]) setSubjectId(sRows[0].id);
    });
  }, []);

  const loadGrades = useCallback(async () => {
    const cls = classes.find((c) => c.id === classId);
    if (!cls || !subjectId) return;
    const data = await apiRequest<GradeRow[]>(
      `/api/v1/grades/tt27?class_id=${cls.id}&subject_id=${subjectId}&academic_year_id=${cls.academic_year_id}&term_code=${termCode}`
    );
    setRows(data);
  }, [classes, classId, subjectId, termCode]);

  useEffect(() => {
    void loadGrades();
  }, [loadGrades]);

  async function saveBatch() {
    const cls = classes.find((c) => c.id === classId);
    if (!cls || !subjectId) return;
    await apiRequest("/api/v1/grades/tt27/batch", {
      method: "PUT",
      body: {
        class_id: cls.id,
        subject_id: subjectId,
        academic_year_id: cls.academic_year_id,
        term_code: termCode,
        entries: rows.map((r) => ({
          student_id: r.student_id,
          level: r.level,
          exam_score: r.exam_score,
          teacher_comment: r.teacher_comment,
        })),
      },
    });
    setMsg("Đã lưu Sổ điểm Thông tư 27 và ghi nhật ký Audit!");
    await loadGrades();
  }

  return (
    <RoleShell workspace="teacher" title="Module 23: Sổ theo dõi đánh giá Thông tư 27">
      <div className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-3">
          <Select value={classId} onChange={(e) => setClassId(e.target.value)}>
            {classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </Select>
          <Select value={subjectId} onChange={(e) => setSubjectId(e.target.value)}>
            {subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </Select>
          <Select value={termCode} onChange={(e) => setTermCode(e.target.value)}>
            <option value="mid_1">Giữa kỳ I</option>
            <option value="end_1">Cuối kỳ I</option>
            <option value="mid_2">Giữa kỳ II</option>
            <option value="end_2">Cuối năm</option>
          </Select>
        </div>

        {msg && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
            {msg}
          </div>
        )}

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle>Bảng đánh giá (Gợi ý sẵn nhận xét từ BKT)</CardTitle>
              <Button onClick={saveBatch}>
                <Save className="h-4 w-4" />
                Lưu sổ điểm
              </Button>
            </div>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-3">Học sinh</th>
                  <th className="py-2 pr-3">Mức đạt (T/H/C)</th>
                  <th className="py-2 pr-3">Điểm KTĐK</th>
                  <th className="py-2">Nhận xét thường xuyên</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((r, idx) => (
                  <tr key={r.student_id}>
                    <td className="py-2.5 pr-3 font-medium">
                      {r.student_name}
                      <div className="font-mono text-xs text-slate-400">{r.student_code}</div>
                    </td>
                    <td className="py-2.5 pr-3 w-32">
                      <Select
                        value={r.level}
                        onChange={(e) => {
                          const next = [...rows];
                          next[idx] = { ...r, level: e.target.value };
                          setRows(next);
                        }}
                      >
                        <option value="T">T (Hoàn thành tốt)</option>
                        <option value="H">H (Hoàn thành)</option>
                        <option value="C">C (Chưa hoàn thành)</option>
                      </Select>
                    </td>
                    <td className="py-2.5 pr-3 w-28">
                      <Input
                        type="number"
                        step="0.5"
                        min={0}
                        max={10}
                        value={r.exam_score ?? ""}
                        onChange={(e) => {
                          const next = [...rows];
                          next[idx] = {
                            ...r,
                            exam_score: e.target.value === "" ? null : Number(e.target.value),
                          };
                          setRows(next);
                        }}
                      />
                    </td>
                    <td className="py-2.5">
                      <Input
                        value={r.teacher_comment}
                        onChange={(e) => {
                          const next = [...rows];
                          next[idx] = { ...r, teacher_comment: e.target.value };
                          setRows(next);
                        }}
                      />
                    </td>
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
