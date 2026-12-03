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

const DAYS: Record<number, string> = { 2: "Thứ 2", 3: "Thứ 3", 4: "Thứ 4", 5: "Thứ 5", 6: "Thứ 6", 7: "Thứ 7" };

export default function TeacherTimetablePage() {
  const [slots, setSlots] = useState<SlotRow[]>([]);

  useEffect(() => {
    void apiRequest<SlotRow[]>("/api/v1/timetables").then(setSlots).catch(() => {});
  }, []);

  return (
    <RoleShell workspace="teacher" title="Module 11: Thời khóa biểu giảng dạy">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {[2, 3, 4, 5, 6].map((day) => {
          const list = slots.filter((s) => s.day_of_week === day);
          return (
            <Card key={day}>
              <CardHeader>
                <CardTitle>{DAYS[day]}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {list.length === 0 ? (
                  <p className="text-sm text-slate-400">Trống tiết.</p>
                ) : (
                  list.map((s) => (
                    <div key={s.id} className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm">
                      <p className="font-bold">
                        Tiết {s.period_number} — {s.class_name}: {s.subject_name}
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
