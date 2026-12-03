"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Play, Sparkles, Target, Volume2 } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { speakVietnamese } from "@/features/speech/speech";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

interface ActivityItem {
  id: string;
  title: string;
  template_type: string;
  difficulty_level: number;
}

interface StudyPlanRow {
  id: string;
  ability_cluster: string;
  parent_digest_text: string;
  items: { id: string; activity_id: string; activity_title: string; template_type: string; reason: string }[];
}

const TEMPLATE_LABELS: Record<string, string> = {
  multiple_choice: "Trắc nghiệm",
  math_step_solver: "Đặt tính từng bước",
  drag_drop_classify: "Phân loại",
  fill_blank_sequence: "Điền dãy số",
  camera_hand_count: "Camera Đếm ngón tay",
  camera_air_draw: "Camera Vẽ không khí",
  reading_aloud: "Luyện đọc giọng nói",
  notebook_snapshot: "Chụp vở AI",
};

export default function StudentKidModeHomePage() {
  const { user } = useAuth();
  const [activities, setActivities] = useState<ActivityItem[]>([]);
  const [plans, setPlans] = useState<StudyPlanRow[]>([]);

  useEffect(() => {
    void Promise.all([
      apiRequest<ActivityItem[]>("/api/v1/activities?status=published").then(setActivities).catch(() => {}),
      apiRequest<StudyPlanRow[]>("/api/v1/study-plans").then(setPlans).catch(() => {}),
    ]);
  }, []);

  return (
    <RoleShell workspace="student" title={`Góc học tập của ${user?.full_name || "bé"}`}>
      <div className="font-kid space-y-6">
        <Card className="border-sky-200 bg-white">
          <CardContent className="flex flex-wrap items-center justify-between gap-4 pt-5">
            <div className="space-y-1">
              <p className="text-xl font-extrabold text-slate-900">
                Hôm nay bé muốn chinh phục thử thách nào?
              </p>
              <p className="text-base text-slate-600">
                Có {activities.length} bài tập tương tác SGK Kết nối tri thức & Camera AI sẵn sàng!
              </p>
            </div>
            <Button
              size="kid"
              variant="secondary"
              onClick={() =>
                speakVietnamese(`Chào ${user?.full_name || "bé"}, mình cùng làm bài tập hôm nay nhé!`)
              }
            >
              <Volume2 className="h-5 w-5" />
              Nghe lời chào
            </Button>
          </CardContent>
        </Card>

        {plans.length > 0 && (
          <Card className="border-emerald-200 bg-emerald-50/50">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-lg">
                <Target className="h-5 w-5 text-emerald-700" />
                Lộ trình ôn tập tuần này cô giáo đã duyệt ({plans[0].ability_cluster})
              </CardTitle>
              <CardDescription>{plans[0].parent_digest_text}</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-3 sm:grid-cols-2">
              {plans[0].items.map((item) => (
                <div key={item.id} className="flex items-center justify-between rounded-xl border border-emerald-200 bg-white p-3.5">
                  <div>
                    <p className="font-bold text-slate-900">{item.activity_title}</p>
                    <p className="text-xs text-slate-500">{item.reason}</p>
                  </div>
                  <Link href={`/student/play/${item.activity_id}`}>
                    <Button size="sm" variant="success">
                      <Play className="h-3.5 w-3.5" />
                      Làm bài
                    </Button>
                  </Link>
                </div>
              ))}
            </CardContent>
          </Card>
        )}

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {activities.map((act) => (
            <Card key={act.id} className="border-sky-200 transition hover:border-blue-400">
              <CardContent className="flex h-full flex-col justify-between gap-4 pt-5">
                <div className="space-y-2">
                  <Badge tone="primary">{TEMPLATE_LABELS[act.template_type] || act.template_type}</Badge>
                  <h2 className="text-lg font-extrabold text-slate-900">{act.title}</h2>
                </div>
                <Link href={`/student/play/${act.id}`}>
                  <Button size="kid" className="w-full">
                    <Sparkles className="h-5 w-5" />
                    Bắt đầu chơi học
                  </Button>
                </Link>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </RoleShell>
  );
}
