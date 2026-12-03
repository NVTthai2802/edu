"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { Camera, CameraOff, Hand, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { InAppBrowserGuard } from "@/features/ai-camera/InAppBrowserGuard";
import {
  countFingersFromResults,
  createSelfHostedHands,
  type MediaPipeHandsInstance,
} from "@/features/ai-camera/mediapipeLoader";

const HOLD_DURATION_MS = 1200; // Upgraded from 3.0s -> 1.2s per Master Blueprint

export function HandGestureEngine({
  targetNumber,
  onConfirmNumber,
  maxNumber = 10,
}: {
  targetNumber?: number;
  onConfirmNumber: (count: number, inputMode: "camera_hand" | "touch") => void;
  maxNumber?: number;
}) {
  const [cameraOn, setCameraOn] = useState(false);
  const [touchMode, setTouchMode] = useState(false);
  const [statusText, setStatusText] = useState("Camera chưa bật");
  const [errorText, setErrorText] = useState("");
  const [detectedCount, setDetectedCount] = useState<number | null>(null);
  const [holdProgress, setHoldProgress] = useState(0);
  const [fps, setFps] = useState<number | null>(null);
  const [lowFpsWarning, setLowFpsWarning] = useState(false);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const handsRef = useRef<MediaPipeHandsInstance | null>(null);
  const rafRef = useRef<number | null>(null);
  const busyRef = useRef(false);

  const heldNumberRef = useRef<number | null>(null);
  const heldStartRef = useRef<number>(0);
  const confirmedCooldownRef = useRef<number>(0);
  const frameTimesRef = useRef<number[]>([]);

  const stopCamera = useCallback(() => {
    if (rafRef.current) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    handsRef.current?.close?.();
    handsRef.current = null;
    busyRef.current = false;
    heldNumberRef.current = null;
    setHoldProgress(0);
    setDetectedCount(null);
    setCameraOn(false);
    setStatusText("Camera đã tắt");
  }, []);

  const startCamera = useCallback(async () => {
    setErrorText("");
    setLowFpsWarning(false);
    if (!navigator.mediaDevices?.getUserMedia) {
      setErrorText("Trình duyệt không hỗ trợ Camera. Tự động chuyển sang Chế độ Chạm.");
      setTouchMode(true);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      streamRef.current = stream;
      setTouchMode(false);
      setCameraOn(true);
      setStatusText("Đang khởi tạo AI MediaPipe (tự host)...");
    } catch (err) {
      setErrorText(
        err instanceof Error
          ? `Không mở được camera (${err.message}). Bé có thể dùng Chế độ Chạm bên dưới.`
          : "Không mở được camera."
      );
      setTouchMode(true);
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

    async function init() {
      try {
        const hands = await createSelfHostedHands();
        if (cancelled) return;
        hands.onResults((results) => {
          const now = performance.now();
          frameTimesRef.current.push(now);
          frameTimesRef.current = frameTimesRef.current.filter((t) => now - t < 1500);
          if (frameTimesRef.current.length >= 4) {
            const elapsed =
              (now - frameTimesRef.current[0]) / 1000 || 1;
            const currentFps = Math.round(frameTimesRef.current.length / elapsed);
            setFps(currentFps);
            if (currentFps < 10) setLowFpsWarning(true);
          }

          if (!results.multiHandLandmarks?.length) {
            heldNumberRef.current = null;
            setDetectedCount(null);
            setHoldProgress(0);
            setStatusText("Hãy giơ bàn tay vào khung hình");
            return;
          }

          const count = countFingersFromResults(results);
          setDetectedCount(count);
          setStatusText(`Phát hiện ${count} ngón tay — giữ yên 1.2 giây`);

          const clock = Date.now();
          if (clock < confirmedCooldownRef.current) return;

          if (heldNumberRef.current !== count) {
            heldNumberRef.current = count;
            heldStartRef.current = clock;
            setHoldProgress(0);
            return;
          }

          const heldMs = clock - heldStartRef.current;
          const pct = Math.min(100, Math.round((heldMs / HOLD_DURATION_MS) * 100));
          setHoldProgress(pct);

          if (heldMs >= HOLD_DURATION_MS) {
            confirmedCooldownRef.current = clock + 1600;
            heldNumberRef.current = null;
            setHoldProgress(100);
            onConfirmNumber(count, "camera_hand");
          }
        });
        handsRef.current = hands;
        setStatusText("Sẵn sàng nhận diện ngón tay!");

        const loop = async () => {
          if (cancelled) return;
          const video = videoRef.current;
          if (video && video.readyState >= 2 && handsRef.current && !busyRef.current) {
            busyRef.current = true;
            try {
              await handsRef.current.send({ image: video });
            } catch {
              // skip frame error
            } finally {
              busyRef.current = false;
            }
          }
          rafRef.current = requestAnimationFrame(loop);
        };
        rafRef.current = requestAnimationFrame(loop);
      } catch (err) {
        setErrorText(
          err instanceof Error ? err.message : "Không tải được MediaPipe cục bộ."
        );
        setTouchMode(true);
      }
    }

    init();
    return () => {
      cancelled = true;
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
      busyRef.current = false;
    };
  }, [cameraOn, onConfirmNumber]);

  useEffect(() => () => stopCamera(), [stopCamera]);

  const radius = 26;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - (holdProgress / 100) * circumference;

  return (
    <div className="space-y-4">
      <InAppBrowserGuard
        onSwitchToTouchMode={() => {
          stopCamera();
          setTouchMode(true);
        }}
      />

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          {!cameraOn ? (
            <Button type="button" onClick={startCamera}>
              <Camera className="h-4 w-4" />
              Bật Camera đếm ngón tay (0đ)
            </Button>
          ) : (
            <Button type="button" variant="outline" onClick={stopCamera}>
              <CameraOff className="h-4 w-4" />
              Tắt Camera
            </Button>
          )}
          <Button
            type="button"
            variant={touchMode ? "success" : "secondary"}
            onClick={() => {
              if (!touchMode) stopCamera();
              setTouchMode(!touchMode);
            }}
          >
            <Hand className="h-4 w-4" />
            {touchMode ? "Đang dùng Chế độ Chạm" : "Chuyển Chế độ Chạm"}
          </Button>
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-600">
          {fps !== null && cameraOn && (
            <span className="rounded-md bg-slate-100 px-2 py-1 font-mono">{fps} FPS</span>
          )}
          <span className="font-medium">{statusText}</span>
        </div>
      </div>

      {lowFpsWarning && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          <span>Camera trên thiết bị đang chậm (&lt;10 FPS). Bé có thể bấm Chế độ Chạm để làm bài nhanh hơn!</span>
          <Button
            size="sm"
            variant="warning"
            onClick={() => {
              stopCamera();
              setTouchMode(true);
            }}
          >
            Dùng Chế độ Chạm ngay
          </Button>
        </div>
      )}

      {errorText && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
          {errorText}
        </div>
      )}

      {!touchMode && (
        <div className="relative mx-auto aspect-video max-w-xl overflow-hidden rounded-2xl border-2 border-slate-200 bg-slate-900">
          <video
            ref={videoRef}
            playsInline
            muted
            className="h-full w-full -scale-x-100 object-cover"
          />
          {!cameraOn && (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-slate-900/80 text-white">
              <Camera className="h-10 w-10 text-sky-400" />
              <p className="text-sm font-medium">
                {targetNumber !== undefined
                  ? `Hãy bật Camera và giơ ${targetNumber} ngón tay`
                  : "Bấm Bật Camera để đếm ngón tay 0–10"}
              </p>
            </div>
          )}

          {cameraOn && detectedCount !== null && (
            <div className="absolute right-4 top-4 flex items-center gap-3 rounded-2xl bg-slate-950/80 px-4 py-2 text-white backdrop-blur">
              <svg className="h-16 w-16 -rotate-90" viewBox="0 0 64 64">
                <circle
                  cx="32"
                  cy="32"
                  r={radius}
                  fill="none"
                  stroke="rgba(255,255,255,0.2)"
                  strokeWidth="6"
                />
                <circle
                  cx="32"
                  cy="32"
                  r={radius}
                  fill="none"
                  stroke="#10b981"
                  strokeWidth="6"
                  strokeDasharray={circumference}
                  strokeDashoffset={strokeDashoffset}
                  strokeLinecap="round"
                />
              </svg>
              <div>
                <p className="text-xs text-slate-300">Số ngón tay</p>
                <p className="text-3xl font-extrabold text-emerald-400">{detectedCount}</p>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Touch mode fallback / always available */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4">
        <p className="mb-3 flex items-center gap-1.5 text-sm font-semibold text-slate-700">
          <Sparkles className="h-4 w-4 text-blue-600" />
          Chọn số bằng tay (Chế độ Chạm dự phòng):
        </p>
        <div className="grid grid-cols-6 gap-2 sm:grid-cols-11">
          {Array.from({ length: maxNumber + 1 }, (_, n) => (
            <button
              key={n}
              type="button"
              onClick={() => onConfirmNumber(n, "touch")}
              className="flex h-12 items-center justify-center rounded-xl border border-slate-200 bg-slate-50 text-lg font-bold text-slate-800 transition hover:border-blue-600 hover:bg-blue-50 hover:text-blue-700 cursor-pointer"
            >
              {n}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
