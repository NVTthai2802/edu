"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function TeacherMenusAllergyPage() {
  const today = new Date().toISOString().slice(0, 10);
  const [data, setData] = useState<{
    menu_title?: string;
    confirmed_meals_to_cook: number;
    alerts: { student_name: string; class_name: string; matched_allergens: { allergen: string; dishes: string[] }[] }[];
  } | null>(null);

  useEffect(() => {
    void apiRequest<typeof data>(`/api/v1/menus/${today}/allergy-alerts`).then(setData).catch(() => {});
  }, [today]);

  return (
    <RoleShell workspace="teacher" title="Module 9: Thực đơn Bán trú & Cảnh báo Dị ứng lớp">
      <div className="space-y-4">
        <Card>
          <CardHeader>
            <CardTitle>{data?.menu_title || `Thực đơn ngày ${today}`}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <p className="text-sm text-slate-600">
              Số suất ăn xác nhận toàn trường hôm nay: <strong>{data?.confirmed_meals_to_cook ?? 0}</strong>
            </p>
            {(data?.alerts || []).map((a, idx) => (
              <div key={idx} className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-900">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                <div>
                  <p className="font-bold">
                    {a.student_name} (Lớp {a.class_name})
                  </p>
                  <p className="text-xs">
                    Trùng dị ứng: {a.matched_allergens.map((m) => `${m.allergen} (${m.dishes.join(", ")})`).join("; ")}
                  </p>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </RoleShell>
  );
}
