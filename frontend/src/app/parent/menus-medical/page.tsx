"use client";

import React, { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import { formatDateVi } from "@/lib/utils";
import { useAuth } from "@/lib/auth";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Select } from "@/components/ui/input";

export default function ParentMenusMedicalPage() {
  const { user } = useAuth();
  const [selectedChild, setSelectedChild] = useState("");
  const [menus, setMenus] = useState<{ id: string; menu_date: string; title: string; items: { id: string; meal_slot: string; dish_name: string; allergen_tags: string[] }[] }[]>([]);
  const [profiles, setProfiles] = useState<{ bmi: number | null; height_cm: number | null; weight_kg: number | null; allergies: string[] }[]>([]);
  const [visits, setVisits] = useState<{ id: string; visit_at: string; symptoms: string; action_taken: string }[]>([]);

  useEffect(() => {
    if (user?.children?.length && !selectedChild) setSelectedChild(user.children[0].id);
    void apiRequest<typeof menus>("/api/v1/menus").then(setMenus).catch(() => {});
  }, [user, selectedChild]);

  useEffect(() => {
    if (!selectedChild) return;
    void Promise.all([
      apiRequest<typeof profiles>(`/api/v1/medical/profiles?student_id=${selectedChild}`).then(setProfiles).catch(() => {}),
      apiRequest<typeof visits>(`/api/v1/medical/visits?student_id=${selectedChild}`).then(setVisits).catch(() => {}),
    ]);
  }, [selectedChild]);

  const prof = profiles[0];

  return (
    <RoleShell workspace="parent" title="Module 9 & 16: Thực đơn Bán trú & Sổ Y tế của con">
      <div className="space-y-6">
        <div className="max-w-xs">
          <Select value={selectedChild} onChange={(e) => setSelectedChild(e.target.value)}>
            {(user?.children || []).map((c) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
          </Select>
        </div>

        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Hồ sơ Y tế của bé</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              {prof ? (
                <>
                  <p>Chiều cao: <strong>{prof.height_cm ?? "—"} cm</strong> • Cân nặng: <strong>{prof.weight_kg ?? "—"} kg</strong> • BMI: <strong>{prof.bmi ?? "—"}</strong></p>
                  <div className="flex flex-wrap gap-1.5">
                    {prof.allergies.map((a) => <Badge key={a} tone="danger">Dị ứng: {a}</Badge>)}
                  </div>
                </>
              ) : (
                <p className="text-slate-500">Chưa có hồ sơ y tế.</p>
              )}
              <div className="border-t border-slate-100 pt-3 space-y-2">
                <p className="text-xs font-semibold uppercase text-slate-500">Lượt khám Phòng Y tế</p>
                {visits.length === 0 ? (
                  <p className="text-xs text-slate-500">Chưa có lượt khám nào.</p>
                ) : (
                  visits.map((v) => (
                    <div key={v.id} className="rounded-lg bg-slate-50 p-2.5 text-xs">
                      <p className="font-bold">{formatDateVi(v.visit_at)}: {v.symptoms}</p>
                      <p className="text-slate-600">Xử lý: {v.action_taken}</p>
                    </div>
                  ))
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Thực đơn Bán trú gần nhất</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {menus.slice(0, 2).map((m) => (
                <div key={m.id} className="space-y-1.5 rounded-xl border border-slate-200 p-3">
                  <p className="font-bold text-sm">{m.title}</p>
                  {m.items.map((it) => (
                    <div key={it.id} className="flex items-center justify-between text-xs">
                      <span>{it.meal_slot}: {it.dish_name}</span>
                      <div className="flex gap-1">{it.allergen_tags.map((t) => <Badge key={t} tone="warning">{t}</Badge>)}</div>
                    </div>
                  ))}
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </RoleShell>
  );
}
