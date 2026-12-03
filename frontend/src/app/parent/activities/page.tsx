"use client";

import React, { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import { formatDateVi } from "@/lib/utils";
import { useAuth } from "@/lib/auth";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/input";

export default function ParentActivitiesPage() {
  const { user } = useAuth();
  const [selectedChild, setSelectedChild] = useState("");
  const [events, setEvents] = useState<{ id: string; title: string; location: string | null; event_date: string }[]>([]);
  const [clubs, setClubs] = useState<{ id: string; name: string; schedule_text: string; enrolled_count: number; max_capacity: number }[]>([]);
  const [surveys, setSurveys] = useState<{ id: string; title: string; questions: { id: string; prompt: string; options: string[] }[] }[]>([]);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState("");

  useEffect(() => {
    if (user?.children?.length && !selectedChild) setSelectedChild(user.children[0].id);
    void Promise.all([
      apiRequest<typeof events>("/api/v1/events").then(setEvents).catch(() => {}),
      apiRequest<typeof clubs>("/api/v1/clubs").then(setClubs).catch(() => {}),
      apiRequest<typeof surveys>("/api/v1/surveys").then(setSurveys).catch(() => {}),
    ]);
  }, [user, selectedChild]);

  return (
    <RoleShell workspace="parent" title="Module 12, 18, 21: Sự kiện, CLB Ngoại khóa & Khảo sát">
      <div className="space-y-6">
        <div className="max-w-xs">
          <Select value={selectedChild} onChange={(e) => setSelectedChild(e.target.value)}>
            {(user?.children || []).map((c) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
          </Select>
        </div>

        {msg && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900">
            {msg}
          </div>
        )}

        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Sự kiện & Dã ngoại</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {events.map((ev) => (
                <div key={ev.id} className="rounded-xl border border-slate-200 p-3 text-sm space-y-2">
                  <p className="font-bold">{ev.title}</p>
                  <p className="text-xs text-slate-500">{ev.location} • {formatDateVi(ev.event_date)}</p>
                  <Button
                    size="sm"
                    variant="success"
                    disabled={!selectedChild}
                    onClick={async () => {
                      await apiRequest(`/api/v1/events/${ev.id}/consent`, {
                        method: "POST",
                        body: { student_id: selectedChild, consent_status: "approved" },
                      });
                      setMsg("Đã xác nhận đồng ý cho con tham gia sự kiện!");
                    }}
                  >
                    Đồng ý cho con tham gia
                  </Button>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Đăng ký Câu lạc bộ ngoại khóa</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {clubs.map((c) => (
                <div key={c.id} className="flex items-center justify-between rounded-xl border border-slate-200 p-3 text-sm">
                  <div>
                    <p className="font-bold">{c.name}</p>
                    <p className="text-xs text-slate-500">{c.schedule_text} ({c.enrolled_count}/{c.max_capacity})</p>
                  </div>
                  <Button
                    size="sm"
                    disabled={!selectedChild}
                    onClick={async () => {
                      await apiRequest(`/api/v1/clubs/${c.id}/enroll`, {
                        method: "POST",
                        body: { student_id: selectedChild },
                      });
                      setMsg(`Đã đăng ký ${c.name} cho bé!`);
                    }}
                  >
                    Đăng ký
                  </Button>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        {surveys[0] && (
          <Card>
            <CardHeader>
              <CardTitle>Phiếu khảo sát: {surveys[0].title}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {surveys[0].questions.map((q) => (
                <div key={q.id} className="space-y-2">
                  <p className="text-sm font-bold">{q.prompt}</p>
                  <div className="flex flex-wrap gap-2">
                    {q.options.map((opt) => (
                      <Button
                        key={opt}
                        size="sm"
                        variant={answers[q.id] === opt ? "default" : "outline"}
                        onClick={() => setAnswers((prev) => ({ ...prev, [q.id]: opt }))}
                      >
                        {opt}
                      </Button>
                    ))}
                  </div>
                </div>
              ))}
              <Button
                onClick={async () => {
                  await apiRequest(`/api/v1/surveys/${surveys[0].id}/responses`, {
                    method: "POST",
                    body: { answers },
                  });
                  setMsg("Cảm ơn Quý phụ huynh đã hoàn thành khảo sát!");
                }}
              >
                Gửi phiếu khảo sát
              </Button>
            </CardContent>
          </Card>
        )}
      </div>
    </RoleShell>
  );
}
