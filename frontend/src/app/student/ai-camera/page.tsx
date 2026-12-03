"use client";

import React, { useState } from "react";
import { Sparkles } from "lucide-react";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { HandGestureEngine } from "@/features/ai-camera/HandGestureEngine";
import { AirDrawEngine } from "@/features/ai-camera/AirDrawEngine";
import { speakVietnamese } from "@/features/speech/speech";

export default function StudentAiCameraPage() {
  const [targetNum, setTargetNum] = useState(4);
  const [feedback, setFeedback] = useState("");

  return (
    <RoleShell workspace="student" title="Góc Camera AI của bé">
      <div className="font-kid space-y-6">
        <Card className="border-sky-200">
          <CardHeader>
            <CardTitle className="text-xl">
              Thử thách 1: Hãy giơ đúng {targetNum} ngón tay!
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <HandGestureEngine
              targetNumber={targetNum}
              onConfirmNumber={(n) => {
                if (n === targetNum) {
                  setFeedback(`Tuyệt vời! Bé đã giơ đúng ${n} ngón tay!`);
                  speakVietnamese(`Tuyệt vời! Bé đã giơ đúng ${n} ngón tay!`);
                  setTargetNum((prev) => ((prev + 3) % 9) + 1);
                } else {
                  setFeedback(`Bé vừa chọn ${n}. Mình cần ${targetNum} ngón tay nhé!`);
                  speakVietnamese(`Bé vừa chọn ${n}, thử lại nhé!`);
                }
              }}
            />
            {feedback && (
              <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-base font-bold text-emerald-900">
                <Sparkles className="h-5 w-5 text-emerald-600" />
                {feedback}
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="border-sky-200">
          <CardHeader>
            <CardTitle className="text-xl">
              Thử thách 2: Vẽ hình trên không (Hình tròn / Tam giác / Ngôi sao)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <AirDrawEngine modelKey="shape" targetLabel="Hình tròn" />
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
