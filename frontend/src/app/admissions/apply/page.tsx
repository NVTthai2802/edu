"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, GraduationCap, Send } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateVi } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";

interface PublicCampaign {
  id: string;
  title: string;
  target_grade_level: number;
  quota: number;
  opens_at: string;
  closes_at: string;
  status: string;
  applications_count: number;
}

interface SubmittedApplication {
  id: string;
  applicant_name: string;
  parent_name: string;
  parent_phone: string;
  status: string;
  created_at: string;
}

export default function PublicAdmissionsApplyPage() {
  const [campaigns, setCampaigns] = useState<PublicCampaign[]>([]);
  const [campaignId, setCampaignId] = useState("");
  const [applicantName, setApplicantName] = useState("");
  const [dob, setDob] = useState("2020-05-15");
  const [gender, setGender] = useState("male");
  const [applicationType, setApplicationType] = useState("grade_1");
  const [parentName, setParentName] = useState("");
  const [parentPhone, setParentPhone] = useState("");
  const [parentEmail, setParentEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [submitted, setSubmitted] = useState<SubmittedApplication | null>(null);

  useEffect(() => {
    apiRequest<{ items: PublicCampaign[] }>("/api/v1/admissions/campaigns/public", { token: null })
      .then((res) => {
        setCampaigns(res.items);
        if (res.items.length > 0) setCampaignId(res.items[0].id);
      })
      .catch(() => setCampaigns([]));
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!campaignId) {
      setError("Hiện chưa có đợt tuyển sinh đang mở.");
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      const res = await apiRequest<SubmittedApplication>("/api/v1/admissions/applications", {
        method: "POST",
        token: null,
        body: {
          campaign_id: campaignId,
          applicant_name: applicantName,
          dob: dob || null,
          gender,
          application_type: applicationType,
          parent_name: parentName,
          parent_phone: parentPhone,
          parent_email: parentEmail || null,
        },
      });
      setSubmitted(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể nộp hồ sơ.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 px-4 py-10">
      <div className="mx-auto max-w-2xl space-y-6">
        <div className="flex items-center justify-between">
          <Link href="/" className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-blue-700">
            <ArrowLeft className="h-4 w-4" />
            Trang chủ
          </Link>
          <Link href="/login">
            <Button variant="outline" size="sm">Đăng nhập nhà trường</Button>
          </Link>
        </div>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-700 text-white">
                <GraduationCap className="h-6 w-6" />
              </div>
              <div>
                <CardTitle>Module 7: Đăng ký Tuyển sinh Trực tuyến</CardTitle>
                <CardDescription>
                  Nộp hồ sơ dự tuyển Lớp 1 hoặc chuyển trường trực tuyến không cần tài khoản trước
                </CardDescription>
              </div>
            </div>
          </CardHeader>
          <CardContent>
            {submitted ? (
              <div className="space-y-4 rounded-xl border border-emerald-200 bg-emerald-50 p-5">
                <div className="flex items-center gap-2 text-emerald-800">
                  <CheckCircle2 className="h-5 w-5" />
                  <h3 className="text-base font-bold">Đã tiếp nhận hồ sơ thành công!</h3>
                </div>
                <div className="space-y-1 text-sm text-emerald-900">
                  <p>Mã hồ sơ: <span className="font-mono font-bold">{submitted.id}</span></p>
                  <p>Học sinh: <strong>{submitted.applicant_name}</strong></p>
                  <p>Phụ huynh liên hệ: <strong>{submitted.parent_name}</strong> ({submitted.parent_phone})</p>
                  <p>Ngày nộp: {formatDateVi(submitted.created_at)}</p>
                </div>
                <div className="flex flex-wrap gap-2 pt-2">
                  <Button
                    variant="outline"
                    onClick={() => {
                      setSubmitted(null);
                      setApplicantName("");
                      setParentName("");
                      setParentPhone("");
                      setParentEmail("");
                    }}
                  >
                    Nộp thêm hồ sơ khác
                  </Button>
                  <Link href="/">
                    <Button>Về trang chủ</Button>
                  </Link>
                </div>
              </div>
            ) : (
              <form onSubmit={handleSubmit} className="space-y-4">
                <div className="space-y-1.5">
                  <label className="text-sm font-semibold text-slate-700">Đợt tuyển sinh đang mở</label>
                  {campaigns.length === 0 ? (
                    <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
                      Chưa có đợt tuyển sinh nào ở trạng thái Mở.
                    </p>
                  ) : (
                    <select
                      value={campaignId}
                      onChange={(e) => setCampaignId(e.target.value)}
                      className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                    >
                      {campaigns.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.title} — Khối {c.target_grade_level} (Chỉ tiêu {c.quota}, Đã nộp {c.applications_count})
                        </option>
                      ))}
                    </select>
                  )}
                </div>

                {campaigns.length > 0 && (
                  <div className="flex flex-wrap gap-2 text-xs">
                    {campaigns
                      .filter((c) => c.id === campaignId)
                      .map((c) => (
                        <Badge key={c.id} tone="primary">
                          Nhận hồ sơ từ {formatDateVi(c.opens_at)} đến {formatDateVi(c.closes_at)}
                        </Badge>
                      ))}
                  </div>
                )}

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <label className="text-sm font-medium text-slate-700">Họ và tên học sinh *</label>
                    <Input
                      value={applicantName}
                      onChange={(e) => setApplicantName(e.target.value)}
                      placeholder="vd: Nguyễn Thảo Chi"
                      required
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-sm font-medium text-slate-700">Ngày sinh</label>
                    <Input type="date" value={dob} onChange={(e) => setDob(e.target.value)} />
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <label className="text-sm font-medium text-slate-700">Giới tính</label>
                    <select
                      value={gender}
                      onChange={(e) => setGender(e.target.value)}
                      className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                    >
                      <option value="male">Nam</option>
                      <option value="female">Nữ</option>
                      <option value="unknown">Khác</option>
                    </select>
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-sm font-medium text-slate-700">Hình thức dự tuyển</label>
                    <select
                      value={applicationType}
                      onChange={(e) => setApplicationType(e.target.value)}
                      className="h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm"
                    >
                      <option value="grade_1">Tuyển sinh vào Lớp 1</option>
                      <option value="transfer">Chuyển trường giữa năm</option>
                    </select>
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <label className="text-sm font-medium text-slate-700">Họ và tên Phụ huynh *</label>
                    <Input
                      value={parentName}
                      onChange={(e) => setParentName(e.target.value)}
                      placeholder="vd: Nguyễn Văn Bình"
                      required
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-sm font-medium text-slate-700">Số điện thoại liên hệ *</label>
                    <Input
                      value={parentPhone}
                      onChange={(e) => setParentPhone(e.target.value)}
                      placeholder="0912345678"
                      required
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label className="text-sm font-medium text-slate-700">Email Phụ huynh (không bắt buộc)</label>
                  <Input
                    type="email"
                    value={parentEmail}
                    onChange={(e) => setParentEmail(e.target.value)}
                    placeholder="phuhuynh@example.com"
                  />
                </div>

                {error && (
                  <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
                    {error}
                  </div>
                )}

                <Button type="submit" className="w-full" disabled={submitting || !campaignId}>
                  <Send className="h-4 w-4" />
                  {submitting ? "Đang gửi hồ sơ..." : "Nộp hồ sơ dự tuyển"}
                </Button>
              </form>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
