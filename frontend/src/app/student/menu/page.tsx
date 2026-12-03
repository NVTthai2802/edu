"use client";

import React, { useEffect, useState } from "react";
import { Utensils } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function StudentMenuPage() {
  const [menus, setMenus] = useState<{ id: string; title: string; items: { id: string; meal_slot: string; dish_name: string; calories_kcal: number }[] }[]>([]);
  useEffect(() => {
    void apiRequest<typeof menus>("/api/v1/menus").then(setMenus).catch(() => {});
  }, []);
  return (
    <RoleShell workspace="student" title="Thực đơn vui hôm nay của bé">
      <div className="font-kid grid gap-4 sm:grid-cols-3">
        {(menus[0]?.items || []).map((it) => (
          <Card key={it.id} className="border-amber-200 bg-white">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-lg">
                <Utensils className="h-5 w-5 text-amber-600" />
                {it.meal_slot === "breakfast" ? "Bữa sáng" : it.meal_slot === "lunch" ? "Bữa trưa" : "Bữa xế"}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-lg font-extrabold text-slate-900">{it.dish_name}</p>
              <p className="mt-1 text-xs text-slate-500">Năng lượng: {it.calories_kcal} kcal</p>
            </CardContent>
          </Card>
        ))}
      </div>
    </RoleShell>
  );
}
