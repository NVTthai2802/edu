"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, Check, Copy, ExternalLink } from "lucide-react";
import { Button } from "@/components/ui/button";

export function detectInAppBrowser(userAgent: string): string | null {
  const ua = userAgent || "";
  if (/Zalo/i.test(ua)) return "Zalo";
  if (/FBAN|FBAV|FB_IAB/i.test(ua)) return "Facebook / Messenger";
  if (/Instagram/i.test(ua)) return "Instagram";
  return null;
}

export function InAppBrowserGuard({
  onSwitchToTouchMode,
}: {
  onSwitchToTouchMode?: () => void;
}) {
  const [inAppName, setInAppName] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (typeof navigator !== "undefined") {
      setInAppName(detectInAppBrowser(navigator.userAgent));
    }
  }, []);

  if (!inAppName) return null;

  const currentUrl = typeof window !== "undefined" ? window.location.href : "";

  function openExternalBrowser() {
    if (typeof window === "undefined") return;
    if (/Android/i.test(navigator.userAgent)) {
      const noProto = currentUrl.replace(/^https?:\/\//, "");
      window.location.href = `intent://${noProto}#Intent;scheme=https;package=com.android.chrome;end`;
    } else {
      navigator.clipboard?.writeText(currentUrl).then(() => setCopied(true)).catch(() => {});
    }
  }

  return (
    <div className="mb-4 rounded-xl border border-amber-300 bg-amber-50 p-4 text-amber-950">
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
        <div className="flex-1 space-y-2">
          <p className="text-sm font-bold">
            Bạn đang mở trang trong trình duyệt tích hợp của {inAppName}
          </p>
          <p className="text-xs text-amber-900">
            Trình duyệt trong {inAppName} thường chặn quyền Camera hoặc làm chậm AI. Hãy bấm mở bằng Chrome / Safari để dùng Camera mượt mà nhất.
          </p>
          <div className="flex flex-wrap gap-2 pt-1">
            <Button size="sm" variant="warning" onClick={openExternalBrowser}>
              <ExternalLink className="h-4 w-4" />
              Mở bằng Chrome / Safari
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                navigator.clipboard?.writeText(currentUrl).then(() => {
                  setCopied(true);
                  setTimeout(() => setCopied(false), 2000);
                });
              }}
            >
              {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
              {copied ? "Đã sao chép link" : "Sao chép đường dẫn"}
            </Button>
            {onSwitchToTouchMode && (
              <Button size="sm" variant="secondary" onClick={onSwitchToTouchMode}>
                Chuyển sang Chế độ Chạm
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
