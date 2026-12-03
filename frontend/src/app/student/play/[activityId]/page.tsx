"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { LessonPlayer, type ActivityPayload } from "@/features/lesson-engine/LessonPlayer";

export default function StudentPlayActivityPage() {
  const params = useParams<{ activityId: string }>();
  const [activity, setActivity] = useState<ActivityPayload | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!params?.activityId) return;
    apiRequest<ActivityPayload>(`/api/v1/activities/${params.activityId}`)
      .then(setActivity)
      .catch((err) => setError(err instanceof Error ? err.message : "Không tải được bài tập."));
  }, [params?.activityId]);

  return (
    <RoleShell workspace="student" title={activity?.title || "Làm bài tập tương tác"}>
      <div className="font-kid space-y-4">
        <Link href="/student">
          <Button variant="outline" size="sm">
            <ArrowLeft className="h-4 w-4" />
            Quay lại danh sách bài
          </Button>
        </Link>

        {error && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
            {error}
          </div>
        )}

        {activity && (
          <Card className="border-sky-200">
            <CardHeader>
              <CardTitle className="text-xl">{activity.title}</CardTitle>
            </CardHeader>
            <CardContent>
              <LessonPlayer activity={activity} />
            </CardContent>
          </Card>
        )}
      </div>
    </RoleShell>
  );
}
