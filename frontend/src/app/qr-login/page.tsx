"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import jsQR from "jsqr";
import { ArrowLeft, Camera, CameraOff, QrCode, Sparkles } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

export default function StudentQrLoginPage() {
  const { loginWithQr } = useAuth();
  const router = useRouter();
  const [tokenInput, setTokenInput] = useState("");
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const rafRef = useRef<number | null>(null);

  const stopScanner = useCallback(() => {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    rafRef.current = null;
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setScanning(false);
  }, []);

  const submitQr = useCallback(
    async (rawToken: string) => {
      if (!rawToken.trim()) return;
      setSubmitting(true);
      setError("");
      try {
        await loginWithQr(rawToken.trim());
        stopScanner();
        router.push("/student");
      } catch (err) {
        setError(err instanceof Error ? err.message : "Thẻ QR không hợp lệ.");
      } finally {
        setSubmitting(false);
      }
    },
    [loginWithQr, router, stopScanner]
  );

  async function startScanner() {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Trình duyệt chưa hỗ trợ camera. Bé có thể nhập mã thẻ bên dưới.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
        audio: false,
      });
      streamRef.current = stream;
      setScanning(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không mở được camera.");
    }
  }

  useEffect(() => {
    if (!scanning || !videoRef.current || !streamRef.current) return;
    const video = videoRef.current;
    video.srcObject = streamRef.current;
    video.play().catch(() => {});

    const tick = () => {
      const canvas = canvasRef.current;
      if (video.readyState === video.HAVE_ENOUGH_DATA && canvas) {
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        const ctx = canvas.getContext("2d");
        if (ctx) {
          ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
          const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
          const code = jsQR(imageData.data, imageData.width, imageData.height);
          if (code?.data) {
            void submitQr(code.data);
            return;
          }
        }
      }
      rafRef.current = requestAnimationFrame(tick);
    };
    rafRef.current = requestAnimationFrame(tick);

    return () => {
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    };
  }, [scanning, submitQr]);

  useEffect(() => () => stopScanner(), [stopScanner]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-sky-50/70 px-4 py-10">
      <Card className="w-full max-w-lg">
        <CardHeader>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-600 text-white">
                <QrCode className="h-5 w-5" />
              </div>
              <div>
                <CardTitle className="font-kid text-xl">Đăng nhập bằng Thẻ QR</CardTitle>
                <CardDescription>Đưa thẻ học sinh trước camera để vào lớp ngay</CardDescription>
              </div>
            </div>
            <Link href="/login">
              <Button variant="ghost" size="sm">
                <ArrowLeft className="h-4 w-4" />
                Quay lại
              </Button>
            </Link>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="relative aspect-video overflow-hidden rounded-2xl border-2 border-slate-200 bg-slate-900">
            <video ref={videoRef} playsInline muted className="h-full w-full object-cover" />
            <canvas ref={canvasRef} className="hidden" />
            {!scanning && (
              <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 text-white">
                <QrCode className="h-12 w-12 text-emerald-400" />
                <Button variant="success" onClick={startScanner}>
                  <Camera className="h-4 w-4" />
                  Bật Camera quét thẻ QR
                </Button>
              </div>
            )}
            {scanning && (
              <Button
                size="sm"
                variant="outline"
                onClick={stopScanner}
                className="absolute right-3 top-3"
              >
                <CameraOff className="h-4 w-4" />
                Dừng quét
              </Button>
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void submitQr(tokenInput);
            }}
            className="space-y-3 border-t border-slate-100 pt-4"
          >
            <label className="text-sm font-medium text-slate-700">
              Hoặc nhập mã trên thẻ học sinh
            </label>
            <div className="flex gap-2">
              <Input
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value)}
                placeholder="VD: DEMO_QR_MINHAN_3A1"
              />
              <Button type="submit" disabled={submitting}>
                Vào học
              </Button>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                size="sm"
                variant="secondary"
                onClick={() => void submitQr("DEMO_QR_MINHAN_3A1")}
              >
                <Sparkles className="h-3.5 w-3.5" />
                Thử thẻ bé Minh An (3A1)
              </Button>
              <Button
                type="button"
                size="sm"
                variant="secondary"
                onClick={() => void submitQr("DEMO_QR_BAOCHAU_1A1")}
              >
                <Sparkles className="h-3.5 w-3.5" />
                Thử thẻ bé Bảo Châu (1A1)
              </Button>
            </div>
          </form>

          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
              {error}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
