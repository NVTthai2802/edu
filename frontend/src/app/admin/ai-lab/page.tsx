"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, FileText, Mic, Sparkles } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { HandGestureEngine } from "@/features/ai-camera/HandGestureEngine";
import { AirDrawEngine } from "@/features/ai-camera/AirDrawEngine";

interface ModelStatus {
  model_key: string;
  filename: string;
  available: boolean;
  loaded: boolean;
  optional: boolean;
}

export default function AiLabPage() {
  const [models, setModels] = useState<ModelStatus[]>([]);
  const [handResult, setHandResult] = useState<string>("");
  const [refText, setRefText] = useState("Buổi sáng em đi học cùng các bạn");
  const [spokenText, setSpokenText] = useState("Buổi sáng em đi học với bạn");
  const [sttResult, setSttResult] = useState<{ accuracy: number; feedback: string } | null>(null);
  const [docResult, setDocResult] = useState<{ file_type: string; pages: number; needs_vision_ocr: boolean; text: string } | null>(null);

  useEffect(() => {
    void apiRequest<{ models: ModelStatus[] }>("/api/v1/ai/models/status")
      .then((d) => setModels(d.models))
      .catch(() => {});
  }, []);

  async function testReadingEval() {
    const res = await apiRequest<{ accuracy: number; feedback: string }>(
      "/api/v1/ai/speech/evaluate-reading",
      { method: "POST", body: { reference_text: refText, spoken_text: spokenText } }
    );
    setSttResult(res);
  }

  async function handleDocUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    if (!f) return;
    const form = new FormData();
    form.append("file", f);
    const res = await apiRequest<{ file_type: string; pages: number; needs_vision_ocr: boolean; text: string }>(
      "/api/v1/ai/documents/extract",
      { method: "POST", body: form, isFormData: true }
    );
    setDocResult(res);
  }

  return (
    <RoleShell workspace="admin" title="AI Lab: Kiểm thử Lõi AI Tự Chủ (0đ API)">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Trạng thái mô hình ONNX Runtime CPU (Trích xuất từ Do-an-co-so)</CardTitle>
            <CardDescription>Tất cả file MediaPipe WASM được tự host tại /mediapipe/hands/</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-3">
            {models.map((m) => (
              <div key={m.model_key} className="flex items-center gap-2 rounded-xl border border-slate-200 px-3.5 py-2 text-sm">
                <CheckCircle2 className={`h-4 w-4 ${m.loaded ? "text-emerald-600" : "text-slate-300"}`} />
                <span className="font-semibold">{m.model_key}</span>
                <span className="font-mono text-xs text-slate-500">({m.filename})</span>
                <Badge tone={m.loaded ? "success" : "neutral"}>{m.loaded ? "Loaded" : "Optional"}</Badge>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>1. Đếm ngón tay MediaPipe (Giữ 1.2s + Touch Fallback)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <HandGestureEngine
              targetNumber={5}
              onConfirmNumber={(n, mode) => setHandResult(`Đã xác nhận số ${n} (qua ${mode})`)}
            />
            {handResult && (
              <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm font-semibold text-emerald-800">
                {handResult}
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>2. Vẽ không khí & Nhận diện hình học (quickdraw.onnx)</CardTitle>
          </CardHeader>
          <CardContent>
            <AirDrawEngine modelKey="shape" targetLabel="Hình tròn / Hình tam giác" />
          </CardContent>
        </Card>

        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Mic className="h-4 w-4 text-blue-700" />
                3. Đánh giá Luyện đọc Tiếng Việt (0đ)
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <Input value={refText} onChange={(e) => setRefText(e.target.value)} placeholder="Văn bản mẫu" />
              <Input value={spokenText} onChange={(e) => setSpokenText(e.target.value)} placeholder="Giọng đọc nhận được" />
              <Button onClick={testReadingEval}>
                <Sparkles className="h-4 w-4" />
                Chấm điểm đọc
              </Button>
              {sttResult && (
                <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm">
                  <p className="font-bold text-emerald-900">Độ chính xác: {sttResult.accuracy}%</p>
                  <p className="text-emerald-800">{sttResult.feedback}</p>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <FileText className="h-4 w-4 text-blue-700" />
                4. Trích xuất SGK / Tài liệu (PDF/DOCX/PPTX/Ảnh)
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <input type="file" accept=".pdf,.docx,.pptx,.png,.jpg" onChange={handleDocUpload} className="text-sm" />
              {docResult && (
                <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                  <p className="font-semibold">
                    Loại: {docResult.file_type} • Trang: {docResult.pages} •{" "}
                    {docResult.needs_vision_ocr ? "Cần Gemini Vision OCR" : "Trích xuất trực tiếp thành công"}
                  </p>
                  <Textarea readOnly value={docResult.text || "(Ảnh/PDF scan — sẵn sàng chuyển sang Gemini Vision ở Đợt 1)"} />
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </RoleShell>
  );
}
