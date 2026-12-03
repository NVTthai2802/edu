"use client";

import React, { useEffect, useState } from "react";
import { BookOpen, Sparkles } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/input";

interface TreeTextbook {
  textbook_id: string;
  title: string;
  publisher: string;
  subject: { name: string };
  lessons: {
    id: string;
    unit_number: number;
    lesson_number: number;
    title: string;
    objectives_summary: string;
    kcs: { id: string; code: string; title: string }[];
    activities_count: number;
  }[];
}

export default function TeacherCurriculumPage() {
  const [book, setBook] = useState("kntt");
  const [grade, setGrade] = useState(3);
  const [textbooks, setTextbooks] = useState<TreeTextbook[]>([]);
  const [kcs, setKcs] = useState<{ id: string; title: string }[]>([]);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    void apiRequest<{ textbooks: TreeTextbook[]; knowledge_components: { id: string; title: string }[] }>(
      `/api/v1/curriculum/tree?book=${book}&grade=${grade}`
    ).then((d) => {
      setTextbooks(d.textbooks);
      setKcs(d.knowledge_components);
    });
  }, [book, grade]);

  async function generateSampleActivity(kcId: string, lessonId: string) {
    const res = await apiRequest<{ result?: { created_activity_ids?: string[] } }>(
      "/api/v1/ai/jobs/generate-activities",
      {
        method: "POST",
        body: { kc_id: kcId, lesson_id: lessonId, template_type: "multiple_choice", source_text: "Bài tập Toán tiểu học" },
      }
    );
    setMsg(`Đã sinh ${res.result?.created_activity_ids?.length || 0} bài tập nháp bằng AI!`);
  }

  return (
    <RoleShell workspace="teacher" title="Module 6: Khung Chương trình SGK CT GDPT 2018">
      <div className="space-y-6">
        <div className="flex flex-wrap gap-3">
          <Select className="w-64" value={book} onChange={(e) => setBook(e.target.value)}>
            <option value="kntt">Kết nối tri thức với cuộc sống</option>
            <option value="canh_dieu">Cánh Diều</option>
            <option value="chan_troi">Chân trời sáng tạo</option>
          </Select>
          <Select className="w-36" value={String(grade)} onChange={(e) => setGrade(Number(e.target.value))}>
            {[1, 2, 3, 4, 5].map((g) => <option key={g} value={g}>Khối {g}</option>)}
          </Select>
        </div>

        {msg && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
            {msg}
          </div>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          {textbooks.map((tb) => (
            <Card key={tb.textbook_id}>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <BookOpen className="h-4 w-4 text-blue-700" />
                  {tb.title}
                </CardTitle>
                <CardDescription>{tb.publisher}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {tb.lessons.length === 0 ? (
                  <p className="text-sm text-slate-500">Khung sách đã sẵn sàng để nhập liệu hoặc tải PDF/DOCX.</p>
                ) : (
                  tb.lessons.map((l) => (
                    <div key={l.id} className="space-y-2 rounded-xl border border-slate-200 p-3">
                      <div className="flex items-center justify-between">
                        <p className="font-bold text-slate-900">
                          Bài {l.lesson_number}: {l.title}
                        </p>
                        <Badge tone="primary">{l.activities_count} bài tập</Badge>
                      </div>
                      <p className="text-xs text-slate-600">{l.objectives_summary}</p>
                      <div className="flex flex-wrap gap-1">
                        {l.kcs.map((kc) => (
                          <Badge key={kc.id} tone="neutral">{kc.code}</Badge>
                        ))}
                      </div>
                      {(l.kcs[0]?.id || kcs[0]?.id) && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => void generateSampleActivity(l.kcs[0]?.id || kcs[0].id, l.id)}
                        >
                          <Sparkles className="h-3.5 w-3.5" />
                          AI Sinh thêm bài tập
                        </Button>
                      )}
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </RoleShell>
  );
}
