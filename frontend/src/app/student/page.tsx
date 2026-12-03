"use client";

import React from "react";
import Link from "next/link";
import { Camera, Sparkles, Volume2 } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { speakVietnamese } from "@/features/speech/speech";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export default function StudentKidModeHomePage() {
  const { user } = useAuth();

  return (
    <RoleShell workspace="student" title={`Chào ${user?.full_name || "bé"}!`}>
      <div className="font-kid space-y-6">
        <Card className="border-sky-200 bg-white">
          <CardContent className="flex flex-wrap items-center justify-between gap-4 pt-5">
            <div className="space-y-1">
              <p className="text-xl font-extrabold text-slate-900">
                Chào mừng con đến với Góc học tập Thông minh!
              </p>
              <p className="text-base text-slate-600">
                Hôm nay con có thể luyện đếm ngón tay và vẽ hình trên không cùng Camera AI.
              </p>
            </div>
            <Button
              size="kid"
              variant="secondary"
              onClick={() =>
                speakVietnamese(
                  `Chào ${user?.full_name || "bé"}, chúc con một buổi học thật vui nhé!`
                )
              }
            >
              <Volume2 className="h-5 w-5" />
              Nghe lời chào
            </Button>
          </CardContent>
        </Card>

        <div className="grid gap-5 sm:grid-cols-2">
          <Card className="border-emerald-200 bg-white">
            <CardContent className="space-y-4 pt-5">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-700">
                <Camera className="h-6 w-6" />
              </div>
              <div>
                <h2 className="text-xl font-extrabold text-slate-900">
                  Học Toán & Hình học qua Camera AI
                </h2>
                <p className="mt-1 text-sm text-slate-600">
                  Giơ ngón tay đếm số 0–10 hoặc vẽ hình tròn, tam giác, ngôi sao trên không!
                </p>
              </div>
              <Link href="/student/ai-camera">
                <Button size="kid" variant="success" className="w-full">
                  <Sparkles className="h-5 w-5" />
                  Chơi cùng Camera AI ngay
                </Button>
              </Link>
            </CardContent>
          </Card>
        </div>
      </div>
    </RoleShell>
  );
}
