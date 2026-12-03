"use client";

import React, { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface SurveyRow {
  id: string;
  title: string;
  description: string | null;
}

interface AnalyticsOut {
  survey_id: string;
  title: string;
  total_responses: number;
  questions: {
    question_id: string;
    prompt: string;
    options: { option: string; count: number; percent: number }[];
  }[];
}

export default function AdminSurveysPage() {
  const [surveys, setSurveys] = useState<SurveyRow[]>([]);
  const [analytics, setAnalytics] = useState<AnalyticsOut | null>(null);

  useEffect(() => {
    void apiRequest<SurveyRow[]>("/api/v1/surveys").then((rows) => {
      setSurveys(rows);
      if (rows[0]) {
        void apiRequest<AnalyticsOut>(`/api/v1/surveys/${rows[0].id}/analytics`).then(setAnalytics);
      }
    });
  }, []);

  return (
    <RoleShell workspace="admin" title="Module 18: Khảo sát & Biểu đồ Thống kê Tự động">
      <div className="space-y-6">
        <div className="grid gap-4 md:grid-cols-2">
          {surveys.map((s) => (
            <Card
              key={s.id}
              className="cursor-pointer hover:border-blue-500"
              onClick={() => void apiRequest<AnalyticsOut>(`/api/v1/surveys/${s.id}/analytics`).then(setAnalytics)}
            >
              <CardHeader>
                <CardTitle>{s.title}</CardTitle>
                <CardDescription>{s.description}</CardDescription>
              </CardHeader>
            </Card>
          ))}
        </div>

        {analytics && (
          <Card>
            <CardHeader>
              <CardTitle>Thống kê: {analytics.title} ({analytics.total_responses} lượt trả lời)</CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              {analytics.questions.map((q) => (
                <div key={q.question_id} className="space-y-2">
                  <p className="text-sm font-bold text-slate-900">{q.prompt}</p>
                  <div className="h-52">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={q.options}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="option" />
                        <YAxis allowDecimals={false} />
                        <Tooltip />
                        <Bar dataKey="count" name="Lượt chọn" fill="#1d4ed8" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        )}
      </div>
    </RoleShell>
  );
}
