"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Plus, Utensils } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateVi } from "@/lib/utils";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatCard } from "@/components/shared/StatCard";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface MenuRow {
  id: string;
  menu_date: string;
  title: string;
  items: { id: string; meal_slot: string; dish_name: string; calories_kcal: number; allergen_tags: string[] }[];
}

interface AllergyReport {
  menu_date: string;
  confirmed_meals_to_cook: number;
  alerts_count: number;
  alerts: {
    student_code: string;
    student_name: string;
    class_name: string;
    matched_allergens: { allergen: string; dishes: string[] }[];
  }[];
}

export default function AdminMenusPage() {
  const [targetDate, setTargetDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [menus, setMenus] = useState<MenuRow[]>([]);
  const [allergyReport, setAllergyReport] = useState<AllergyReport | null>(null);
  const [dishName, setDishName] = useState("");
  const [allergens, setAllergens] = useState("");

  const load = useCallback(async (dt: string) => {
    const [ms, al] = await Promise.all([
      apiRequest<MenuRow[]>("/api/v1/menus").catch(() => []),
      apiRequest<AllergyReport>(`/api/v1/menus/${dt}/allergy-alerts`).catch(() => null),
    ]);
    setMenus(ms);
    setAllergyReport(al);
  }, []);

  useEffect(() => {
    void load(targetDate);
  }, [targetDate, load]);

  async function saveQuickDish(e: React.FormEvent) {
    e.preventDefault();
    if (!dishName.trim()) return;
    await apiRequest("/api/v1/menus", {
      method: "POST",
      body: {
        menu_date: targetDate,
        title: `Thực đơn ngày ${targetDate}`,
        items: [
          {
            meal_slot: "lunch",
            dish_name: dishName,
            calories_kcal: 550,
            allergen_tags: allergens.split(",").map((s) => s.trim()).filter(Boolean),
          },
        ],
      },
    });
    setDishName("");
    setAllergens("");
    await load(targetDate);
  }

  return (
    <RoleShell workspace="admin" title="Module 9: Thực đơn Bán trú & Cảnh báo Dị ứng Tự động">
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className="text-xs font-semibold text-slate-600">Ngày kiểm tra thực đơn</label>
            <Input type="date" value={targetDate} onChange={(e) => setTargetDate(e.target.value)} />
          </div>
          <StatCard
            title="Suất ăn chốt nấu (từ Mod 13)"
            value={allergyReport?.confirmed_meals_to_cook ?? 0}
            icon={Utensils}
            tone="emerald"
          />
          <StatCard
            title="Cảnh báo dị ứng (từ Mod 16)"
            value={allergyReport?.alerts_count ?? 0}
            icon={AlertTriangle}
            tone="rose"
          />
        </div>

        {allergyReport && allergyReport.alerts.length > 0 && (
          <Card className="border-rose-200 bg-rose-50/60">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-rose-800">
                <AlertTriangle className="h-5 w-5" />
                Cảnh báo Bếp & GVCN: Học sinh trùng dị ứng thực đơn ngày {formatDateVi(targetDate)}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {allergyReport.alerts.map((a) => (
                <div key={a.student_code} className="rounded-xl border border-rose-200 bg-white px-4 py-2.5 text-sm">
                  <p className="font-bold text-slate-900">
                    {a.student_name} ({a.student_code} — Lớp {a.class_name})
                  </p>
                  <p className="text-xs text-rose-700">
                    Dị ứng: {a.matched_allergens.map((m) => `${m.allergen} (món: ${m.dishes.join(", ")})`).join("; ")}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader>
            <CardTitle>Cập nhật nhanh món ăn cho ngày {formatDateVi(targetDate)}</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={saveQuickDish} className="grid gap-3 sm:grid-cols-3">
              <Input value={dishName} onChange={(e) => setDishName(e.target.value)} placeholder="Tên món ăn (vd: Cá hồi sốt cam)" required />
              <Input value={allergens} onChange={(e) => setAllergens(e.target.value)} placeholder="Chất gây dị ứng (cách nhau dấu phẩy)" />
              <Button type="submit">
                <Plus className="h-4 w-4" />
                Lưu thực đơn ngày
              </Button>
            </form>
          </CardContent>
        </Card>

        <div className="grid gap-4 md:grid-cols-2">
          {menus.map((m) => (
            <Card key={m.id}>
              <CardHeader>
                <CardTitle>{m.title}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {m.items.map((it) => (
                  <div key={it.id} className="flex items-center justify-between rounded-lg border border-slate-100 px-3 py-2 text-sm">
                    <div>
                      <span className="font-semibold">{it.dish_name}</span>
                      <p className="text-xs text-slate-500">{it.meal_slot} • {it.calories_kcal} kcal</p>
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {it.allergen_tags.map((t) => <Badge key={t} tone="danger">{t}</Badge>)}
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </RoleShell>
  );
}
