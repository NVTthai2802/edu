"use client";

import React from "react";
import { RoleShell } from "@/components/shared/RoleShell";
import { RealtimeChatPane } from "@/components/shared/RealtimeChatPane";

export default function TeacherChatPage() {
  return (
    <RoleShell workspace="teacher" title="Module 22: Trao đổi Realtime với Phụ huynh">
      <RealtimeChatPane />
    </RoleShell>
  );
}
