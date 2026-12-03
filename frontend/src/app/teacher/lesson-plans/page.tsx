"use client";

import React, { useCallback, useEffect, useState } from "react";
import { FileUp, Send, Sparkles } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";

interface LessonPlanRow {
  id: string;
  title: string;
  teacher_name: string;
  review_status: string;
  review_notes: string | null;
  ai_generated: boolean;
  cv2345_sections_json: {
    yeu_cau_can_dat?: string;
    do_dung_day_hoc?: string;
    hoat_dong?: { ten: string; muc_tieu: string; cach_tien_hanh: string }[];
  };
}

export default function TeacherLessonPlansPage() {
  const [plans, setPlans] = useState<LessonPlanRow[]>([]);
  const [title, setTitle] = useState("Bài: Bảng nhân 6 (SGK Kết nối tri thức Toán 3)");
  const [sourceText, setSourceText] = useState("");
  const [fileSha, setFileSha] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);
  const [msg, setMsg] = useState("");

  const load = useCallback(async () => {
    const rows = await apiRequest<LessonPlanRow[]>("/api/v1/lesson-plans").catch(() => []);
    setPlans(rows);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    if (!f) return;
    const form = new FormData();
    form.append("file", f);
    const res = await apiRequest<{ text: string; file_sha256: string; filename: string }>(
      "/api/v1/ai/documents/extract",
      { method: "POST", body: form, isFormData: true }
    );
    setSourceText(res.text || "");
    setFileSha(res.file_sha256);
    setMsg(`Đã trích xuất nội dung từ ${res.filename} (SHA-256 cached).`);
  }

  async function generateWithAi(e: React.FormEvent) {
    e.preventDefault();
    setGenerating(true);
    setMsg("");
    try {
      const res = await apiRequest<{ status: string; result?: { cache_hit?: boolean; provider?: string } }>(
        "/api/v1/ai/jobs/generate-lesson-plan",
        {
          method: "POST",
          body: { title, source_text: sourceText, file_sha256: fileSha },
        }
      );
      setMsg(
        `AI Copilot đã tạo nháp giáo án CV 2345 (${res.result?.cache_hit ? "Cache Hit 0đ" : res.result?.provider || "AI"})!`
      );
      await load();
    } finally {
      setGenerating(false);
    }
  }

  async function submitReview(planId: string) {
    await apiRequest(`/api/v1/lesson-plans/${planId}/submit-review`, { method: "POST" });
    setMsg("Đã trình ký giáo án tới Tổ trưởng chuyên môn!");
    await load();
  }

  return (
    <RoleShell workspace="teacher" title="Module 26: Giáo án Công văn 2345 & AI Copilot">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-blue-700" />
              AI Copilot Soạn giáo án từ PDF / DOCX / PPTX / Ảnh SGK
            </CardTitle>
            <CardDescription>
              Kết quả được lưu cache theo mã băm tài liệu — nhiều giáo viên cùng khối dùng chung tức thì.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={generateWithAi} className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2">
                <Input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Tên bài học..."
                  required
                />
                <label className="inline-flex h-10 cursor-pointer items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-800 hover:bg-slate-50">
                  <FileUp className="h-4 w-4" />
                  Tải PDF / DOCX / Ảnh trang SGK
                  <input type="file" accept=".pdf,.docx,.pptx,.png,.jpg" className="hidden" onChange={handleFileUpload} />
                </label>
              </div>
              <Textarea
                value={sourceText}
                onChange={(e) => setSourceText(e.target.value)}
                placeholder="Dán nội dung SGK hoặc tải tệp lên để tự động trích xuất..."
              />
              {msg && (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
                  {msg}
                </div>
              )}
              <Button type="submit" disabled={generating}>
                <Sparkles className="h-4 w-4" />
                {generating ? "AI Copilot đang soạn giáo án..." : "Tạo nháp Giáo án CV 2345"}
              </Button>
            </form>
          </CardContent>
        </Card>

        <div className="space-y-4">
          {plans.map((lp) => (
            <Card key={lp.id}>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle>{lp.title}</CardTitle>
                    <CardDescription>Tác giả: {lp.teacher_name}</CardDescription>
                  </div>
                  <div className="flex items-center gap-2">
                    {lp.ai_generated && <Badge tone="primary">AI Copilot</Badge>}
                    <StatusBadge status={lp.review_status} />
                    {lp.review_status === "draft" && (
                      <Button size="sm" onClick={() => void submitReview(lp.id)}>
                        <Send className="h-3.5 w-3.5" />
                        Trình ký Tổ trưởng
                      </Button>
                    )}
                  </div>
                </div>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                <p><strong>YCCĐ:</strong> {lp.cv2345_sections_json.yeu_cau_can_dat}</p>
                <p><strong>Đồ dùng:</strong> {lp.cv2345_sections_json.do_dung_day_hoc}</p>
                {lp.review_notes && (
                  <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
                    Nhận xét Tổ trưởng: {lp.review_notes}
                  </p>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </RoleShell>
  );
}
