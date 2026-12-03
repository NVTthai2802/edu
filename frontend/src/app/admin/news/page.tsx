"use client";

import React, { useEffect, useState } from "react";
import { Check, Plus, X } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { RoleShell } from "@/components/shared/RoleShell";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";

interface NewsPostRow {
  id: string;
  title: string;
  content: string;
  author_name: string;
  comments: { id: string; author_name: string; content: string; moderation_status: string }[];
}

export default function AdminNewsPage() {
  const [posts, setPosts] = useState<NewsPostRow[]>([]);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");

  async function load() {
    const rows = await apiRequest<NewsPostRow[]>("/api/v1/news").catch(() => []);
    setPosts(rows);
  }

  useEffect(() => {
    void load();
  }, []);

  async function createPost(e: React.FormEvent) {
    e.preventDefault();
    await apiRequest("/api/v1/news", { method: "POST", body: { title, content, scope: "school" } });
    setTitle("");
    setContent("");
    await load();
  }

  async function moderate(commentId: string, decision: "approved" | "rejected") {
    await apiRequest(`/api/v1/news/comments/${commentId}/moderate?decision=${decision}`, { method: "PATCH" });
    await load();
  }

  return (
    <RoleShell workspace="admin" title="Module 22: Bản tin Trường & Kiểm duyệt Bình luận">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Đăng bản tin mới</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={createPost} className="space-y-3">
              <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Tiêu đề bản tin" required />
              <Textarea value={content} onChange={(e) => setContent(e.target.value)} placeholder="Nội dung bản tin..." required />
              <Button type="submit">
                <Plus className="h-4 w-4" />
                Đăng bản tin
              </Button>
            </form>
          </CardContent>
        </Card>

        {posts.map((p) => (
          <Card key={p.id}>
            <CardHeader>
              <CardTitle>{p.title}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <p className="text-sm text-slate-700">{p.content}</p>
              <div className="space-y-2 border-t border-slate-100 pt-3">
                <p className="text-xs font-semibold uppercase text-slate-500">Bình luận ({p.comments.length})</p>
                {p.comments.map((cm) => (
                  <div key={cm.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs">
                    <span>
                      <strong>{cm.author_name}:</strong> {cm.content}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <StatusBadge status={cm.moderation_status} />
                      {cm.moderation_status === "pending" && (
                        <>
                          <Button size="sm" variant="success" onClick={() => void moderate(cm.id, "approved")}>
                            <Check className="h-3 w-3" />
                          </Button>
                          <Button size="sm" variant="danger" onClick={() => void moderate(cm.id, "rejected")}>
                            <X className="h-3 w-3" />
                          </Button>
                        </>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </RoleShell>
  );
}
