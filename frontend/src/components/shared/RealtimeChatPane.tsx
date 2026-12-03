"use client";

import React, { useEffect, useState } from "react";
import { Send } from "lucide-react";
import { apiRequest, getWsUrl } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface ConversationRow {
  id: string;
  title: string;
}

interface MessageRow {
  id: string;
  sender_user_id: string;
  sender_name: string;
  body: string;
  created_at: string;
}

export function RealtimeChatPane() {
  const { token, user } = useAuth();
  const [convs, setConvs] = useState<ConversationRow[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [messages, setMessages] = useState<MessageRow[]>([]);
  const [body, setBody] = useState("");
  const [wsConnected, setWsConnected] = useState(false);

  useEffect(() => {
    void apiRequest<ConversationRow[]>("/api/v1/conversations").then((rows) => {
      setConvs(rows);
      if (rows[0]) setSelectedId(rows[0].id);
    });
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    void apiRequest<MessageRow[]>(`/api/v1/conversations/${selectedId}/messages`)
      .then(setMessages)
      .catch(() => {});
  }, [selectedId]);

  useEffect(() => {
    if (!token) return;
    const ws = new WebSocket(getWsUrl(token));
    ws.onopen = () => setWsConnected(true);
    ws.onclose = () => setWsConnected(false);
    ws.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data);
        if (data.type === "chat_message" && data.conversation_id === selectedId) {
          setMessages((prev) => {
            if (prev.some((m) => m.id === data.message.id)) return prev;
            return [...prev, data.message];
          });
        }
      } catch {
        // ignore invalid json
      }
    };
    return () => ws.close();
  }, [token, selectedId]);

  async function send(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedId || !body.trim()) return;
    const msg = body.trim();
    setBody("");
    await apiRequest(`/api/v1/conversations/${selectedId}/messages`, {
      method: "POST",
      body: { body: msg },
    });
    // Refresh in case WS wasn't connected
    const refreshed = await apiRequest<MessageRow[]>(`/api/v1/conversations/${selectedId}/messages`);
    setMessages(refreshed);
  }

  return (
    <div className="grid gap-4 md:grid-cols-12">
      <Card className="md:col-span-4">
        <CardHeader>
          <CardTitle className="flex items-center justify-between text-sm">
            <span>Hội thoại</span>
            <span className={`text-xs ${wsConnected ? "text-emerald-600" : "text-slate-400"}`}>
              {wsConnected ? "● Realtime WS" : "○ Polling"}
            </span>
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {convs.map((c) => (
            <button
              key={c.id}
              type="button"
              onClick={() => setSelectedId(c.id)}
              className={`w-full rounded-xl border px-3 py-2.5 text-left text-sm font-medium cursor-pointer ${
                selectedId === c.id ? "border-blue-600 bg-blue-50 text-blue-900" : "border-slate-200 hover:bg-slate-50"
              }`}
            >
              {c.title}
            </button>
          ))}
        </CardContent>
      </Card>

      <Card className="md:col-span-8">
        <CardHeader>
          <CardTitle className="text-sm">
            {convs.find((c) => c.id === selectedId)?.title || "Chọn hội thoại"}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="max-h-80 space-y-2.5 overflow-y-auto rounded-xl border border-slate-100 bg-slate-50 p-3">
            {messages.map((m) => {
              const mine = m.sender_user_id === user?.id;
              return (
                <div key={m.id} className={`flex flex-col ${mine ? "items-end" : "items-start"}`}>
                  <span className="mb-0.5 text-[11px] text-slate-500">{m.sender_name}</span>
                  <div
                    className={`max-w-[80%] rounded-2xl px-3.5 py-2 text-sm ${
                      mine ? "bg-blue-700 text-white" : "border border-slate-200 bg-white text-slate-900"
                    }`}
                  >
                    {m.body}
                  </div>
                </div>
              );
            })}
          </div>
          <form onSubmit={send} className="flex gap-2">
            <Input value={body} onChange={(e) => setBody(e.target.value)} placeholder="Nhập tin nhắn trao đổi..." />
            <Button type="submit">
              <Send className="h-4 w-4" />
              Gửi
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
