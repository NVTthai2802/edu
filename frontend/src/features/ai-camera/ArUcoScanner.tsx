"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import jsQR from "jsqr";
import { Camera, CameraOff, ScanLine } from "lucide-react";
import { Button } from "@/components/ui/button";

/**
 * Classroom Marker / QR Card Scanner supporting classroom answer-card polling
 * (works with printed QR/ArUco-labeled A/B/C/D cards via camera).
 */
export function ArUcoScanner({
  onCardDetected,
}: {
  onCardDetected: (cardValue: string) => void;
}) {
  const [active, setActive] = useState(false);
  const [lastDetected, setLastDetected] = useState<string | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const rafRef = useRef<number | null>(null);

  const stop = useCallback(() => {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    rafRef.current = null;
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setActive(false);
  }, []);

  async function start() {
    if (!navigator.mediaDevices?.getUserMedia) return;
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: "environment" },
      audio: false,
    });
    streamRef.current = stream;
    setActive(true);
  }

  useEffect(() => {
    if (!active || !videoRef.current || !streamRef.current) return;
    const video = videoRef.current;
    video.srcObject = streamRef.current;
    video.play().catch(() => {});

    const scan = () => {
      const canvas = canvasRef.current;
      if (video.readyState === video.HAVE_ENOUGH_DATA && canvas) {
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        const ctx = canvas.getContext("2d");
        if (ctx) {
          ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
          const img = ctx.getImageData(0, 0, canvas.width, canvas.height);
          const code = jsQR(img.data, img.width, img.height);
          if (code?.data && code.data !== lastDetected) {
            setLastDetected(code.data);
            onCardDetected(code.data);
          }
        }
      }
      rafRef.current = requestAnimationFrame(scan);
    };
    rafRef.current = requestAnimationFrame(scan);
    return () => {
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    };
  }, [active, lastDetected, onCardDetected]);

  useEffect(() => () => stop(), [stop]);

  return (
    <div className="space-y-3">
      {!active ? (
        <Button type="button" variant="outline" onClick={start}>
          <Camera className="h-4 w-4" />
          Quét thẻ lớp học (ArUco / QR Card)
        </Button>
      ) : (
        <Button type="button" variant="outline" onClick={stop}>
          <CameraOff className="h-4 w-4" />
          Dừng quét thẻ
        </Button>
      )}

      {active && (
        <div className="relative aspect-video max-w-md overflow-hidden rounded-xl border border-slate-200 bg-slate-900">
          <video ref={videoRef} playsInline muted className="h-full w-full object-cover" />
          <canvas ref={canvasRef} className="hidden" />
          <div className="pointer-events-none absolute inset-4 flex items-end justify-center rounded-lg border border-sky-400/70 p-2">
            <span className="flex items-center gap-1 rounded bg-slate-900/80 px-2 py-1 text-xs text-white">
              <ScanLine className="h-3.5 w-3.5 text-sky-400" />
              {lastDetected ? `Đã nhận thẻ: ${lastDetected}` : "Đưa thẻ đáp án trước camera"}
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
