"use client";

import React, { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Select } from "@/components/ui/input";

interface MasteryRow {
  kc_id: string;
  kc_code: string;
  kc_title: string;
  mastery_percent: number;
  tt27_level: string;
}

interface DigestOut {
  digest_text: string;
  grades: { subject: string; term_code: string; level: string; exam_score: number | null; teacher_comment: string }[];
}

export default function ParentProgressPage() {
  const { user } = useAuth();
  const [selectedChild, setSelectedChild] = useState("");
  const [mastery, setMastery] = useState<MasteryRow[]>([]);
  const [digest, setDigest] = useState<DigestOut | null>(null);

  useEffect(() => {
    if (user?.children?.length && !selectedChild) {
      setSelectedChild(user.children[0].id);
    }
  }, [user, selectedChild]);

  useEffect(() => {
    if (!selectedChild) return;
    void Promise.all([
      apiRequest<MasteryRow[]>(`/api/v1/students/${selectedChild}/mastery`).then(setMastery).catch(() => {}),
      apiRequest<DigestOut>(`/api/v1/reports/student/${selectedChild}/parent-digest`).then(setDigest).catch(() => {}),
    ]);
  }, [selectedChild]);

  return (
    <RoleShell workspace="parent" title="Tiến độ học tập BKT & Sổ điểm Thông tư 27">
      <div className="space-y-6">
        <div className="max-w-xs">
          <Select value={selectedChild} onChange={(e) => setSelectedChild(e.target.value)}>
            {(user?.children || []).map((c) => (
              <option key={c.id} value={c.id}>
                {c.full_name} ({c.student_code})
              </option>
            ))}
          </Select>
        </div>

        {digest && (
          <Card>
            <CardHeader>
              <CardTitle>Bản tin 30 giây từ GVCN & AI BKT</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm leading-relaxed text-slate-700">{digest.digest_text}</p>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader>
            <CardTitle>Thành thạo từng YCCĐ (CT GDPT 2018)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {mastery.length === 0 ? (
              <p className="text-sm text-slate-500">Bé chưa có dữ liệu luyện tập.</p>
            ) : (
              mastery.map((m) => (
                <div key={m.kc_id} className="space-y-1.5 rounded-xl border border-slate-100 p-3">
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-semibold text-slate-900">{m.kc_title}</span>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold">{m.mastery_percent}%</span>
                      <StatusBadge status={m.tt27_level} />
                    </div>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full rounded-full ${
                        m.mastery_percent >= 80
                          ? "bg-emerald-600"
                          : m.mastery_percent >= 50
                          ? "bg-blue-600"
                          : "bg-amber-500"
                      }`}
                      style={{ width: `${m.mastery_percent}%` }}
                    />
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Sổ theo dõi đánh giá Thông tư 27</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {!digest?.grades.length ? (
              <p className="text-sm text-slate-500">Chưa có điểm định kỳ nào được nhập.</p>
            ) : (
              digest.grades.map((g, idx) => (
                <div key={idx} className="rounded-xl border border-slate-200 p-3.5 text-sm">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-slate-900">
                      {g.subject} ({g.term_code})
                    </span>
                    <div className="flex items-center gap-2">
                      {g.exam_score !== null && (
                        <span className="font-mono font-bold text-blue-700">{g.exam_score} điểm</span>
                      )}
                      <StatusBadge status={g.level} />
                    </div>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">{g.teacher_comment}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
