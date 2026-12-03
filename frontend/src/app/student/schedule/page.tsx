"use client";

import React, { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface SlotRow {
  id: string;
  class_name: string;
  subject_name: string;
  teacher_name: string;
  day_of_week: number;
  period_number: number;
  room_name: string | null;
}

const DAY_NAMES: Record<number, string> = {
  2: "Thứ Hai",
  3: "Thứ Ba",
  4: "Thứ Tư",
  5: "Thứ Năm",
  6: "Thứ Sáu",
  7: "Thứ Bảy",
};

export default function StudentSchedulePage() {
  const [slots, setSlots] = useState<SlotRow[]>([]);

  useEffect(() => {
    void apiRequest<SlotRow[]>("/api/v1/timetables").then(setSlots).catch(() => {});
  }, []);

  return (
    <RoleShell workspace="student" title="Thời khóa biểu của lớp">
      <div className="font-kid grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {[2, 3, 4, 5, 6].map((day) => {
          const daySlots = slots.filter((s) => s.day_of_week === day);
          return (
            <Card key={day}>
              <CardHeader>
                <CardTitle>{DAY_NAMES[day]}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {daySlots.length === 0 ? (
                  <p className="text-sm text-slate-400">Không có tiết.</p>
                ) : (
                  daySlots.map((s) => (
                    <div key={s.id} className="rounded-xl bg-sky-50 px-3 py-2 text-sm">
                      <p className="font-bold text-slate-900">
                        Tiết {s.period_number}: {s.subject_name}
                      </p>
                      <p className="text-xs text-slate-500">
                        {s.teacher_name} • {s.room_name}
                      </p>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          );
        })}
      </div>
    </RoleShell>
  );
}
