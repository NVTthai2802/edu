"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { Camera, CameraOff, Eraser, Send, Sparkles } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { InAppBrowserGuard } from "@/features/ai-camera/InAppBrowserGuard";
import {
  createSelfHostedHands,
  type MediaPipeHandsInstance,
  type MediaPipeResults,
} from "@/features/ai-camera/mediapipeLoader";
import { speakVietnamese } from "@/features/speech/speech";

export interface AirDrawPrediction {
  model_key: string;
  label: string | null;
  confidence: number;
  number?: number | null;
  letter?: string | null;
  latency_ms?: number;
}

function getForegroundBounds(canvas: HTMLCanvasElement) {
  const ctx = canvas.getContext("2d");
  if (!ctx || !canvas.width || !canvas.height) return null;
  const data = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
  let minX = canvas.width;
  let minY = canvas.height;
  let maxX = -1;
  let maxY = -1;

  for (let y = 0; y < canvas.height; y += 1) {
    for (let x = 0; x < canvas.width; x += 1) {
      const i = (y * canvas.width + x) * 4;
      if (data[i + 3] > 12 && data[i] + data[i + 1] + data[i + 2] > 28) {
        minX = Math.min(minX, x);
        minY = Math.min(minY, y);
        maxX = Math.max(maxX, x);
        maxY = Math.max(maxY, y);
      }
    }
  }
  if (maxX < 0) return null;
  return { x: minX, y: minY, width: maxX - minX + 1, height: maxY - minY + 1 };
}

function buildNormalizedDrawing(canvas: HTMLCanvasElement, size = 256): HTMLCanvasElement | null {
  const bounds = getForegroundBounds(canvas);
  if (!bounds) return null;
  const output = document.createElement("canvas");
  output.width = size;
  output.height = size;
  const ctx = output.getContext("2d");
  if (!ctx) return null;
  ctx.fillStyle = "#000";
  ctx.fillRect(0, 0, size, size);
  const pad = Math.round(size * 0.12);
  const scale = Math.min((size - pad * 2) / bounds.width, (size - pad * 2) / bounds.height);
  const dw = bounds.width * scale;
  const dh = bounds.height * scale;
  ctx.drawImage(
    canvas,
    bounds.x,
    bounds.y,
    bounds.width,
    bounds.height,
    (size - dw) / 2,
    (size - dh) / 2,
    dw,
    dh
  );
  return output;
}

export function AirDrawEngine({
  modelKey = "shape",
  targetLabel,
  onRecognized,
}: {
  modelKey?: "shape" | "number" | "letter";
  targetLabel?: string;
  onRecognized?: (result: AirDrawPrediction, inputMode: "camera_airdraw" | "touch") => void;
}) {
  const [cameraOn, setCameraOn] = useState(false);
  const [statusText, setStatusText] = useState("Có thể vẽ bằng chuột/ngón tay hoặc bật Camera");
  const [errorText, setErrorText] = useState("");
  const [recognizing, setRecognizing] = useState(false);
  const [prediction, setPrediction] = useState<AirDrawPrediction | null>(null);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const drawingCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const overlayCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const handsRef = useRef<MediaPipeHandsInstance | null>(null);
  const rafRef = useRef<number | null>(null);
  const busyRef = useRef(false);

  const prevHandPt = useRef<{ x: number; y: number } | null>(null);
  const prevPointerPt = useRef<{ x: number; y: number } | null>(null);
  const pointerDownRef = useRef(false);
  const fistFramesRef = useRef(0);
  const openFramesRef = useRef(0);
  const lastActionRef = useRef(0);
  const usedCameraStrokeRef = useRef(false);

  const clearCanvas = useCallback(() => {
    const dc = drawingCanvasRef.current;
    const oc = overlayCanvasRef.current;
    if (dc) dc.getContext("2d")?.clearRect(0, 0, dc.width, dc.height);
    if (oc) oc.getContext("2d")?.clearRect(0, 0, oc.width, oc.height);
    prevHandPt.current = null;
    prevPointerPt.current = null;
    usedCameraStrokeRef.current = false;
    setPrediction(null);
  }, []);

  const drawStroke = useCallback(
    (
      pt: { x: number; y: number } | null,
      prevRef: React.MutableRefObject<{ x: number; y: number } | null>
    ) => {
      const canvas = drawingCanvasRef.current;
      if (!canvas || !pt) return;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      ctx.strokeStyle = "#ffffff";
      ctx.fillStyle = "#ffffff";
      ctx.lineWidth = Math.max(10, canvas.width * 0.02);
      if (prevRef.current) {
        ctx.beginPath();
        ctx.moveTo(prevRef.current.x, prevRef.current.y);
        ctx.lineTo(pt.x, pt.y);
        ctx.stroke();
      } else {
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, ctx.lineWidth / 2, 0, Math.PI * 2);
        ctx.fill();
      }
      prevRef.current = pt;
    },
    []
  );

  const handleRecognize = useCallback(async () => {
    const canvas = drawingCanvasRef.current;
    const normalized = canvas ? buildNormalizedDrawing(canvas, 256) : null;
    if (!normalized) {
      setErrorText("Chưa có nét vẽ để nhận diện.");
      return;
    }
    setErrorText("");
    setRecognizing(true);
    try {
      const res = await apiRequest<AirDrawPrediction>("/api/v1/ai/vision/recognize", {
        method: "POST",
        body: { model_key: modelKey, image: normalized.toDataURL("image/png") },
      });
      setPrediction(res);
      if (res.label) {
        speakVietnamese(`Máy nhận ra là ${res.label}`);
      }
      onRecognized?.(res, usedCameraStrokeRef.current ? "camera_airdraw" : "touch");
    } catch (err) {
      setErrorText(err instanceof Error ? err.message : "Lỗi nhận diện ONNX.");
    } finally {
      setRecognizing(false);
    }
  }, [modelKey, onRecognized]);

  const stopCamera = useCallback(() => {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    rafRef.current = null;
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) videoRef.current.srcObject = null;
    handsRef.current?.close?.();
    handsRef.current = null;
    busyRef.current = false;
    setCameraOn(false);
    setStatusText("Đã tắt camera — bé vẫn có thể vẽ trực tiếp trên bảng đen");
  }, []);

  const startCamera = useCallback(async () => {
    setErrorText("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setErrorText("Trình duyệt chưa hỗ trợ camera, hãy vẽ bằng cảm ứng/chuột.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      streamRef.current = stream;
      setCameraOn(true);
      setStatusText("Giơ 1 ngón trỏ để vẽ, nắm tay để xóa, xòe bàn tay để kiểm tra");
    } catch (err) {
      setErrorText(err instanceof Error ? err.message : "Không mở được camera.");
    }
  }, []);

  useEffect(() => {
    const video = videoRef.current;
    if (!cameraOn || !video || !streamRef.current) return;
    video.srcObject = streamRef.current;
    video.play().catch(() => {});
  }, [cameraOn]);

  useEffect(() => {
    if (!cameraOn) return;
    let cancelled = false;

    async function setup() {
      try {
        const hands = await createSelfHostedHands();
        if (cancelled) return;
        hands.onResults((results: MediaPipeResults) => {
          const dc = drawingCanvasRef.current;
          const oc = overlayCanvasRef.current;
          if (!dc || !oc) return;
          const lm = results.multiHandLandmarks?.[0];
          const octx = oc.getContext("2d");
          octx?.clearRect(0, 0, oc.width, oc.height);

          if (!lm) {
            prevHandPt.current = null;
            fistFramesRef.current = 0;
            openFramesRef.current = 0;
            return;
          }

          const pairs: [number, number][] = [[8, 6], [12, 10], [16, 14], [20, 18]];
          const ext = pairs.map(([t, p]) => lm[t].y < lm[p].y - 0.035);
          const raised = ext.filter(Boolean).length;
          const now = Date.now();

          if (raised === 0) {
            prevHandPt.current = null;
            openFramesRef.current = 0;
            fistFramesRef.current += 1;
            if (fistFramesRef.current >= 7 && now - lastActionRef.current > 1000) {
              lastActionRef.current = now;
              clearCanvas();
              setStatusText("Nắm tay: Đã xóa bảng vẽ");
            }
            return;
          }
          fistFramesRef.current = 0;

          if (raised >= 4) {
            prevHandPt.current = null;
            openFramesRef.current += 1;
            if (openFramesRef.current >= 7 && now - lastActionRef.current > 2200) {
              lastActionRef.current = now;
              openFramesRef.current = 0;
              void handleRecognize();
            }
            return;
          }
          openFramesRef.current = 0;

          if (raised === 1 && ext[0]) {
            const tip = lm[8];
            const pt = { x: (1 - tip.x) * dc.width, y: tip.y * dc.height };
            if (octx) {
              octx.beginPath();
              octx.arc(pt.x, pt.y, 12, 0, Math.PI * 2);
              octx.fillStyle = "rgba(56, 189, 248, 0.9)";
              octx.fill();
            }
            usedCameraStrokeRef.current = true;
            drawStroke(pt, prevHandPt);
            setStatusText("Đang vẽ bằng đầu ngón tay...");
          } else {
            prevHandPt.current = null;
          }
        });
        handsRef.current = hands;

        const loop = async () => {
          if (cancelled) return;
          const v = videoRef.current;
          if (v && v.readyState >= 2 && handsRef.current && !busyRef.current) {
            busyRef.current = true;
            try {
              await handsRef.current.send({ image: v });
            } catch {
              // skip frame
            } finally {
              busyRef.current = false;
            }
          }
          rafRef.current = requestAnimationFrame(loop);
        };
        rafRef.current = requestAnimationFrame(loop);
      } catch (err) {
        setErrorText(err instanceof Error ? err.message : "MediaPipe chưa sẵn sàng.");
      }
    }

    setup();
    return () => {
      cancelled = true;
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    };
  }, [cameraOn, clearCanvas, drawStroke, handleRecognize]);

  useEffect(() => () => stopCamera(), [stopCamera]);

  function getPointerPt(e: React.PointerEvent<HTMLCanvasElement>) {
    const c = drawingCanvasRef.current;
    if (!c) return null;
    const rect = c.getBoundingClientRect();
    return {
      x: ((e.clientX - rect.left) / rect.width) * c.width,
      y: ((e.clientY - rect.top) / rect.height) * c.height,
    };
  }

  return (
    <div className="space-y-4">
      <InAppBrowserGuard onSwitchToTouchMode={stopCamera} />

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-2">
          {!cameraOn ? (
            <Button type="button" onClick={startCamera}>
              <Camera className="h-4 w-4" />
              Bật Camera vẽ không khí
            </Button>
          ) : (
            <Button type="button" variant="outline" onClick={stopCamera}>
              <CameraOff className="h-4 w-4" />
              Tắt Camera
            </Button>
          )}
          <Button type="button" variant="secondary" onClick={clearCanvas}>
            <Eraser className="h-4 w-4" />
            Xóa bảng
          </Button>
          <Button type="button" variant="success" onClick={handleRecognize} disabled={recognizing}>
            <Send className="h-4 w-4" />
            {recognizing ? "Đang chấm ONNX..." : "Nhận diện ONNX (0đ)"}
          </Button>
        </div>
        {targetLabel && (
          <span className="rounded-lg bg-blue-50 px-3 py-1.5 text-sm font-bold text-blue-700">
            Mẫu cần vẽ: {targetLabel}
          </span>
        )}
      </div>

      <p className="text-xs text-slate-600">{statusText}</p>
      {errorText && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
          {errorText}
        </div>
      )}

      <div className="relative mx-auto aspect-video max-w-xl overflow-hidden rounded-2xl border-2 border-slate-300 bg-slate-950">
        {cameraOn && (
          <video
            ref={videoRef}
            playsInline
            muted
            className="absolute inset-0 h-full w-full -scale-x-100 object-cover opacity-45"
          />
        )}
        <canvas
          ref={drawingCanvasRef}
          width={640}
          height={480}
          onPointerDown={(e) => {
            pointerDownRef.current = true;
            prevPointerPt.current = null;
            drawStroke(getPointerPt(e), prevPointerPt);
          }}
          onPointerMove={(e) => {
            if (!pointerDownRef.current) return;
            drawStroke(getPointerPt(e), prevPointerPt);
          }}
          onPointerUp={() => {
            pointerDownRef.current = false;
            prevPointerPt.current = null;
          }}
          onPointerLeave={() => {
            pointerDownRef.current = false;
            prevPointerPt.current = null;
          }}
          className="relative z-10 h-full w-full touch-none cursor-crosshair"
        />
        <canvas
          ref={overlayCanvasRef}
          width={640}
          height={480}
          className="pointer-events-none absolute inset-0 z-20 h-full w-full"
        />
      </div>

      {prediction && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-950">
          <div className="flex items-center gap-2 font-semibold">
            <Sparkles className="h-4 w-4 text-emerald-600" />
            <span>
              Kết quả ONNX ({prediction.model_key}):{" "}
              <strong className="text-base">{prediction.label || "Chưa nhận ra rõ"}</strong>
            </span>
          </div>
          <span className="text-xs text-emerald-800">
            Độ tin cậy: {Math.round((prediction.confidence || 0) * 100)}% • {prediction.latency_ms}ms
          </span>
        </div>
      )}
    </div>
  );
}
