"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { Camera, CameraOff, CheckCircle2, Sparkles, Upload } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { Button } from "@/components/ui/button";

export interface NotebookGradeResult {
  extracted: Record<string, unknown>;
  verification: {
    verified: boolean;
    is_correct: boolean;
    error_code: string;
    expected_answer: number | null;
    feedback: string;
  };
  provider: string;
  cache_hit: boolean;
  snapshot_stored: boolean;
}

function measureQuality(canvas: HTMLCanvasElement): { brightness: number; sharpness: number } {
  const ctx = canvas.getContext("2d");
  if (!ctx) return { brightness: 128, sharpness: 100 };
  const { width, height } = canvas;
  const data = ctx.getImageData(0, 0, width, height).data;
  let sum = 0;
  let lapSum = 0;
  const step = 4;
  let count = 0;
  for (let y = 1; y < height - 1; y += step) {
    for (let x = 1; x < width - 1; x += step) {
      const idx = (y * width + x) * 4;
      const lum = 0.299 * data[idx] + 0.587 * data[idx + 1] + 0.114 * data[idx + 2];
      const rightIdx = (y * width + (x + 1)) * 4;
      const rightLum = 0.299 * data[rightIdx] + 0.587 * data[rightIdx + 1] + 0.114 * data[rightIdx + 2];
      sum += lum;
      lapSum += Math.abs(lum - rightLum);
      count += 1;
    }
  }
  return {
    brightness: count ? Math.round(sum / count) : 128,
    sharpness: count ? Math.round((lapSum / count) * 10) : 50,
  };
}

function compressToWebp720(source: HTMLVideoElement | HTMLImageElement): { dataUrl: string; quality: { brightness: number; sharpness: number } } {
  const sw = source instanceof HTMLVideoElement ? source.videoWidth || 640 : source.naturalWidth || 640;
  const sh = source instanceof HTMLVideoElement ? source.videoHeight || 480 : source.naturalHeight || 480;
  const scale = Math.min(1, 720 / Math.max(sw, sh));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(sw * scale));
  canvas.height = Math.max(1, Math.round(sh * scale));
  const ctx = canvas.getContext("2d")!;
  ctx.drawImage(source, 0, 0, canvas.width, canvas.height);
  const quality = measureQuality(canvas);
  const dataUrl = canvas.toDataURL("image/webp", 0.82);
  return { dataUrl, quality };
}

export function SnapshotCameraGuard({
  studentId,
  activityId,
  expectedExpression,
  onGraded,
}: {
  studentId?: string | null;
  activityId?: string;
  expectedExpression?: string;
  onGraded?: (result: NotebookGradeResult) => void;
}) {
  const [cameraOn, setCameraOn] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [qualityWarn, setQualityWarn] = useState("");
  const [result, setResult] = useState<NotebookGradeResult | null>(null);
  const [error, setError] = useState("");
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraOn(false);
  }, []);

  async function startCamera() {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Thiết bị không hỗ trợ camera trực tiếp. Hãy chọn ảnh chụp vở từ thư viện.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment", width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      streamRef.current = stream;
      setCameraOn(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không mở được camera.");
    }
  }

  useEffect(() => {
    if (cameraOn && videoRef.current && streamRef.current) {
      videoRef.current.srcObject = streamRef.current;
      videoRef.current.play().catch(() => {});
    }
  }, [cameraOn]);

  useEffect(() => () => stopCamera(), [stopCamera]);

  async function sendImageForGrading(dataUrl: string) {
    setSubmitting(true);
    setError("");
    try {
      const res = await apiRequest<NotebookGradeResult>("/api/v1/ai/vision/grade-notebook", {
        method: "POST",
        body: {
          student_id: studentId || null,
          activity_id: activityId || null,
          image: dataUrl,
          expected_expression: expectedExpression || null,
        },
      });
      setResult(res);
      onGraded?.(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Lỗi chấm vở AI.");
    } finally {
      setSubmitting(false);
    }
  }

  function handleCapture() {
    if (!videoRef.current) return;
    const { dataUrl, quality } = compressToWebp720(videoRef.current);
    if (quality.brightness < 45) {
      setQualityWarn("Ảnh hơi tối — hãy bật thêm đèn trước khi chụp lại nhé!");
    } else if (quality.sharpness < 18) {
      setQualityWarn("Ảnh có thể hơi mờ — giữ chắc tay rồi chụp lại nếu AI đọc chưa chuẩn.");
    } else {
      setQualityWarn("");
    }
    void sendImageForGrading(dataUrl);
  }

  function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    if (!f) return;
    const img = new Image();
    img.onload = () => {
      const { dataUrl } = compressToWebp720(img);
      void sendImageForGrading(dataUrl);
      URL.revokeObjectURL(img.src);
    };
    img.src = URL.createObjectURL(f);
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        {!cameraOn ? (
          <Button type="button" onClick={startCamera}>
            <Camera className="h-4 w-4" />
            Mở Camera chụp vở
          </Button>
        ) : (
          <Button type="button" variant="outline" onClick={stopCamera}>
            <CameraOff className="h-4 w-4" />
            Tắt Camera
          </Button>
        )}

        <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-800 hover:bg-slate-50">
          <Upload className="h-4 w-4" />
          Chọn ảnh bài làm
          <input type="file" accept="image/*" className="hidden" onChange={handleFileUpload} />
        </label>
      </div>

      {cameraOn && (
        <div className="relative mx-auto aspect-video max-w-xl overflow-hidden rounded-2xl border-2 border-slate-300 bg-slate-900">
          <video ref={videoRef} playsInline muted className="h-full w-full object-cover" />
          {/* AR Framing Box */}
          <div className="pointer-events-none absolute inset-6 rounded-xl border-2 border-dashed border-emerald-400">
            <span className="absolute -top-3 left-3 rounded bg-emerald-600 px-2 py-0.5 text-xs font-bold text-white">
              Đặt phép tính gọn vào khung xanh
            </span>
          </div>
          <div className="absolute bottom-3 left-0 right-0 flex justify-center">
            <Button variant="success" onClick={handleCapture} disabled={submitting}>
              <Sparkles className="h-4 w-4" />
              {submitting ? "Đang chấm bài..." : "Chụp & Chấm vở AI"}
            </Button>
          </div>
        </div>
      )}

      {qualityWarn && (
        <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
          {qualityWarn}
        </p>
      )}
      {error && (
        <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
          {error}
        </p>
      )}

      {result && (
        <div
          className={`rounded-xl border p-4 text-sm ${
            result.verification.is_correct
              ? "border-emerald-200 bg-emerald-50 text-emerald-950"
              : "border-amber-200 bg-amber-50 text-amber-950"
          }`}
        >
          <p className="flex items-center gap-2 font-bold">
            <CheckCircle2 className="h-4 w-4" />
            {result.verification.feedback}
          </p>
          <p className="mt-1 text-xs opacity-80">
            Xác minh toán học Python: {result.verification.error_code} • Nguồn trích xuất: {result.provider} •{" "}
            {result.snapshot_stored ? "Ảnh đã lưu theo chấp thuận PH (TTL tự xóa)" : "Chế độ Zero-Storage (không lưu ảnh)"}
          </p>
        </div>
      )}
    </div>
  );
}
