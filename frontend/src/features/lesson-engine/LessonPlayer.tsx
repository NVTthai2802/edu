"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Mic, MicOff, Sparkles, Volume2 } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent } from "@/components/ui/card";
import { HandGestureEngine } from "@/features/ai-camera/HandGestureEngine";
import { AirDrawEngine } from "@/features/ai-camera/AirDrawEngine";
import { SnapshotCameraGuard } from "@/features/ai-camera/SnapshotCameraGuard";
import {
  createSpeechRecognition,
  isSpeechRecognitionSupported,
  speakVietnamese,
} from "@/features/speech/speech";

export interface ActivityPayload {
  id: string;
  kc_id: string;
  title: string;
  template_type: string;
  difficulty_level: number;
  payload_json: Record<string, unknown>;
}

export interface AttemptResultOut {
  attempt_id: string;
  p_mastery: number;
  mastery_percent: number;
  tt27_level: string;
}

export function LessonPlayer({
  activity,
  onCompleted,
}: {
  activity: ActivityPayload;
  onCompleted?: (res: AttemptResultOut) => void;
}) {
  const { user } = useAuth();
  const [startedAt] = useState(() => Date.now());
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<{ ok: boolean; text: string } | null>(null);
  const [masteryResult, setMasteryResult] = useState<AttemptResultOut | null>(null);

  // Template-specific states
  const [selectedOption, setSelectedOption] = useState<string>("");
  const [stepIndex, setStepIndex] = useState(0);
  const [stepAnswer, setStepAnswer] = useState("");
  const [bucketAssignments, setBucketAssignments] = useState<Record<string, string>>({});
  const [blankAnswers, setBlankAnswers] = useState<Record<number, string>>({});
  const [spokenText, setSpokenText] = useState("");
  const [listening, setListening] = useState(false);

  useEffect(() => {
    setFeedback(null);
    setMasteryResult(null);
    setSelectedOption("");
    setStepIndex(0);
    setStepAnswer("");
    setBucketAssignments({});
    setBlankAnswers({});
    setSpokenText("");
  }, [activity.id]);

  async function recordAttempt(params: {
    score: number;
    error_code: string;
    input_mode: "touch" | "camera_hand" | "camera_airdraw" | "camera_snapshot" | "voice";
    detail_json?: Record<string, unknown>;
  }) {
    setSubmitting(true);
    try {
      const res = await apiRequest<AttemptResultOut>("/api/v1/attempts", {
        method: "POST",
        body: {
          student_id: user?.kid_mode_student?.id || user?.student_id || null,
          activity_id: activity.id,
          score: params.score,
          max_score: 100,
          response_time_ms: Math.max(500, Date.now() - startedAt),
          hints_used: 0,
          error_code: params.error_code,
          input_mode: params.input_mode,
          detail_json: params.detail_json || null,
        },
      });
      setMasteryResult(res);
      onCompleted?.(res);
    } finally {
      setSubmitting(false);
    }
  }

  const p = activity.payload_json;
  const type = activity.template_type;

  // 1. Multiple Choice
  if (type === "multiple_choice") {
    const options = (p.options as { id: string; text: string; is_correct: boolean; error_code?: string }[]) || [];
    return (
      <div className="space-y-4">
        <div className="flex items-start justify-between gap-2">
          <p className="text-lg font-bold text-slate-900">{String(p.question || activity.title)}</p>
          <Button
            type="button"
            size="sm"
            variant="secondary"
            onClick={() => speakVietnamese(String(p.question || activity.title))}
          >
            <Volume2 className="h-4 w-4" />
            Đọc đề
          </Button>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          {options.map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setSelectedOption(opt.id)}
              className={`rounded-2xl border-2 p-4 text-left text-base font-semibold transition cursor-pointer ${
                selectedOption === opt.id
                  ? "border-blue-600 bg-blue-50 text-blue-900"
                  : "border-slate-200 bg-white hover:border-slate-300"
              }`}
            >
              {opt.text}
            </button>
          ))}
        </div>
        <Button
          size="kid"
          disabled={!selectedOption || submitting}
          onClick={() => {
            const chosen = options.find((o) => o.id === selectedOption);
            if (!chosen) return;
            const ok = chosen.is_correct;
            setFeedback({
              ok,
              text: ok ? "Hoan hô! Con trả lời chính xác!" : "Chưa đúng rồi, con xem lại đáp án nhé!",
            });
            speakVietnamese(ok ? "Hoan hô! Con trả lời chính xác!" : "Chưa đúng, thử lại nhé!");
            void recordAttempt({
              score: ok ? 100 : 20,
              error_code: chosen.error_code || (ok ? "correct" : "wrong_choice"),
              input_mode: "touch",
            });
          }}
        >
          Kiểm tra kết quả
        </Button>
        <PlayerFeedback feedback={feedback} mastery={masteryResult} />
      </div>
    );
  }

  // 2. Math Step Solver
  if (type === "math_step_solver") {
    const steps = (p.steps as { prompt: string; expected: number; error_code?: string }[]) || [];
    const currentStep = steps[stepIndex];
    return (
      <div className="space-y-4">
        <div className="rounded-2xl bg-blue-50 p-4 text-center">
          <p className="text-xs font-semibold uppercase text-blue-700">Phép tính cần giải</p>
          <p className="mt-1 text-3xl font-extrabold text-slate-900">{String(p.expression || "")}</p>
        </div>
        {currentStep ? (
          <div className="space-y-3">
            <p className="text-base font-bold text-slate-800">
              Bước {stepIndex + 1}/{steps.length}: {currentStep.prompt}
            </p>
            <div className="flex gap-2">
              <Input
                type="number"
                value={stepAnswer}
                onChange={(e) => setStepAnswer(e.target.value)}
                placeholder="Nhập số..."
                className="max-w-xs text-lg font-bold"
              />
              <Button
                onClick={() => {
                  const val = Number(stepAnswer);
                  if (val === currentStep.expected) {
                    if (stepIndex + 1 < steps.length) {
                      setStepIndex(stepIndex + 1);
                      setStepAnswer("");
                      setFeedback({ ok: true, text: "Bước này đúng rồi! Tiếp tục bước tiếp theo." });
                    } else {
                      setFeedback({ ok: true, text: "Tuyệt vời! Con đã giải đúng toàn bộ các bước!" });
                      speakVietnamese("Tuyệt vời! Con đã giải đúng!");
                      void recordAttempt({ score: 100, error_code: "correct", input_mode: "touch" });
                    }
                  } else {
                    setFeedback({
                      ok: false,
                      text: `Chưa đúng ở bước ${stepIndex + 1}, con kiểm tra lại phép cộng/trừ có nhớ nhé!`,
                    });
                    void recordAttempt({
                      score: 30,
                      error_code: currentStep.error_code || "step_error",
                      input_mode: "touch",
                    });
                  }
                }}
              >
                Xác nhận bước
              </Button>
            </div>
          </div>
        ) : null}
        <PlayerFeedback feedback={feedback} mastery={masteryResult} />
      </div>
    );
  }

  // 3. Drag & Drop / Classify into Buckets
  if (type === "drag_drop_classify") {
    const buckets = (p.buckets as { id: string; label: string }[]) || [];
    const items = (p.items as { id: string; text: string; bucket_id: string }[]) || [];
    return (
      <div className="space-y-4">
        <p className="text-lg font-bold text-slate-900">{String(p.prompt || activity.title)}</p>
        <div className="space-y-2.5">
          {items.map((item) => (
            <div
              key={item.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3"
            >
              <span className="text-base font-bold text-slate-900">{item.text}</span>
              <div className="flex gap-2">
                {buckets.map((b) => (
                  <Button
                    key={b.id}
                    size="sm"
                    variant={bucketAssignments[item.id] === b.id ? "default" : "outline"}
                    onClick={() =>
                      setBucketAssignments((prev) => ({ ...prev, [item.id]: b.id }))
                    }
                  >
                    {b.label}
                  </Button>
                ))}
              </div>
            </div>
          ))}
        </div>
        <Button
          size="kid"
          disabled={Object.keys(bucketAssignments).length < items.length || submitting}
          onClick={() => {
            const correctCount = items.filter((it) => bucketAssignments[it.id] === it.bucket_id).length;
            const pct = Math.round((correctCount / Math.max(1, items.length)) * 100);
            const ok = correctCount === items.length;
            setFeedback({
              ok,
              text: ok
                ? "Xuất sắc! Con phân loại đúng tất cả!"
                : `Con phân loại đúng ${correctCount}/${items.length} từ.`,
            });
            void recordAttempt({
              score: pct,
              error_code: ok ? "correct" : "classification_mismatch",
              input_mode: "touch",
            });
          }}
        >
          Chấm bài phân loại
        </Button>
        <PlayerFeedback feedback={feedback} mastery={masteryResult} />
      </div>
    );
  }

  // 4. Fill Blank Sequence
  if (type === "fill_blank_sequence") {
    const seq = (p.sequence as string[]) || [];
    const answers = (p.answers as string[]) || [];
    let blankCounter = -1;
    return (
      <div className="space-y-4">
        <p className="text-lg font-bold text-slate-900">{String(p.prompt || activity.title)}</p>
        <div className="flex flex-wrap items-center gap-3">
          {seq.map((token, idx) => {
            if (token === "__") {
              blankCounter += 1;
              const bIdx = blankCounter;
              return (
                <Input
                  key={idx}
                  value={blankAnswers[bIdx] || ""}
                  onChange={(e) =>
                    setBlankAnswers((prev) => ({ ...prev, [bIdx]: e.target.value }))
                  }
                  placeholder="?"
                  className="h-12 w-20 text-center text-lg font-extrabold"
                />
              );
            }
            return (
              <span
                key={idx}
                className="flex h-12 min-w-12 items-center justify-center rounded-xl border border-slate-200 bg-slate-100 px-3 text-lg font-extrabold text-slate-800"
              >
                {token}
              </span>
            );
          })}
        </div>
        <Button
          size="kid"
          disabled={submitting}
          onClick={() => {
            const correctCount = answers.filter(
              (ans, idx) => (blankAnswers[idx] || "").trim().toLowerCase() === ans.trim().toLowerCase()
            ).length;
            const pct = Math.round((correctCount / Math.max(1, answers.length)) * 100);
            const ok = correctCount === answers.length;
            setFeedback({
              ok,
              text: ok ? "Chính xác! Dãy số hoàn chỉnh rồi!" : `Đúng ${correctCount}/${answers.length} ô trống.`,
            });
            void recordAttempt({
              score: pct,
              error_code: ok ? "correct" : String(p.error_code || "sequence_error"),
              input_mode: "touch",
            });
          }}
        >
          Kiểm tra dãy số
        </Button>
        <PlayerFeedback feedback={feedback} mastery={masteryResult} />
      </div>
    );
  }

  // 5. Camera Hand Count (0đ MediaPipe + Touch Fallback)
  if (type === "camera_hand_count") {
    const targetNum = Number(p.target_number ?? 5);
    return (
      <div className="space-y-4">
        <p className="text-lg font-bold text-slate-900">{String(p.prompt || activity.title)}</p>
        <HandGestureEngine
          targetNumber={targetNum}
          onConfirmNumber={(count, mode) => {
            const ok = count === targetNum;
            setFeedback({
              ok,
              text: ok ? `Đúng rồi! Đáp án là ${targetNum}!` : `Bé vừa chọn ${count}, cần ${targetNum} nhé!`,
            });
            speakVietnamese(ok ? `Đúng rồi! Đáp án là ${targetNum}` : `Thử lại nhé`);
            void recordAttempt({
              score: ok ? 100 : 25,
              error_code: ok ? "correct" : "finger_count_mismatch",
              input_mode: mode,
            });
          }}
        />
        <PlayerFeedback feedback={feedback} mastery={masteryResult} />
      </div>
    );
  }

  // 6. Camera Air Draw (MediaPipe + ONNX quickdraw/best)
  if (type === "camera_air_draw") {
    const targetLabel = String(p.target_label || "Hinh tron");
    const displayLabel = String(p.display_label || targetLabel);
    const modelKey = (p.model_key as "shape" | "number" | "letter") || "shape";
    return (
      <div className="space-y-4">
        <p className="text-lg font-bold text-slate-900">{String(p.prompt || activity.title)}</p>
        <AirDrawEngine
          modelKey={modelKey}
          targetLabel={displayLabel}
          onRecognized={(pred, mode) => {
            const norm = (s: string | null) =>
              (s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
            const ok = norm(pred.label).includes(norm(targetLabel)) || norm(targetLabel).includes(norm(pred.label));
            setFeedback({
              ok,
              text: ok
                ? `Giỏi quá! Máy ONNX nhận ra đúng ${displayLabel}!`
                : `Máy ONNX đoán là "${pred.label || "chưa rõ"}". Thử vẽ lại nét rõ hơn nhé!`,
            });
            void recordAttempt({
              score: ok ? 100 : 40,
              error_code: ok ? "correct" : "shape_mismatch",
              input_mode: mode,
              detail_json: { predicted: pred.label, confidence: pred.confidence },
            });
          }}
        />
        <PlayerFeedback feedback={feedback} mastery={masteryResult} />
      </div>
    );
  }

  // 7. Reading Aloud (Web Speech STT + Backend Vietnamese Evaluator)
  if (type === "reading_aloud") {
    const refText = String(p.reference_text || "");
    const sttSupported = isSpeechRecognitionSupported();
    return (
      <div className="space-y-4">
        <p className="text-base font-semibold text-slate-700">{String(p.prompt || activity.title)}</p>
        <Card className="border-sky-200 bg-sky-50/70">
          <CardContent className="flex flex-wrap items-center justify-between gap-3 pt-5">
            <p className="text-xl font-bold text-slate-900">{refText}</p>
            <Button size="sm" variant="secondary" onClick={() => speakVietnamese(refText)}>
              <Volume2 className="h-4 w-4" />
              Nghe đọc mẫu
            </Button>
          </CardContent>
        </Card>
        <div className="flex flex-wrap gap-2">
          {sttSupported && (
            <Button
              type="button"
              variant={listening ? "danger" : "default"}
              onClick={() => {
                if (listening) {
                  setListening(false);
                  return;
                }
                const rec = createSpeechRecognition({ lang: "vi-VN" });
                if (!rec) return;
                setListening(true);
                rec.onresult = (ev: unknown) => {
                  const event = ev as { results: ArrayLike<ArrayLike<{ transcript: string }>> };
                  const parts: string[] = [];
                  for (let i = 0; i < event.results.length; i += 1) {
                    parts.push(event.results[i][0].transcript);
                  }
                  setSpokenText(parts.join(" "));
                };
                rec.onerror = () => setListening(false);
                rec.onend = () => setListening(false);
                rec.start();
              }}
            >
              {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              {listening ? "Đang nghe..." : "Bấm nói vào Micro"}
            </Button>
          )}
        </div>
        <div className="space-y-2">
          <label className="text-xs font-semibold text-slate-600">
            Văn bản nhận được (hoặc gõ thử để kiểm tra):
          </label>
          <Input
            value={spokenText}
            onChange={(e) => setSpokenText(e.target.value)}
            placeholder="Nội dung bé vừa đọc..."
          />
        </div>
        <Button
          size="kid"
          disabled={!spokenText.trim() || submitting}
          onClick={async () => {
            const evalRes = await apiRequest<{
              accuracy: number;
              feedback: string;
              error_code: string;
            }>("/api/v1/ai/speech/evaluate-reading", {
              method: "POST",
              body: { reference_text: refText, spoken_text: spokenText },
            });
            const ok = evalRes.accuracy >= 70;
            setFeedback({ ok, text: `${evalRes.feedback} (${evalRes.accuracy}%)` });
            speakVietnamese(evalRes.feedback);
            await recordAttempt({
              score: evalRes.accuracy,
              error_code: evalRes.error_code,
              input_mode: "voice",
              detail_json: evalRes,
            });
          }}
        >
          Chấm điểm đọc
        </Button>
        <PlayerFeedback feedback={feedback} mastery={masteryResult} />
      </div>
    );
  }

  // 8. Notebook Snapshot (AR Framing + Gemini/Fallback Vision + Python Verifier)
  return (
    <div className="space-y-4">
      <p className="text-lg font-bold text-slate-900">{String(p.prompt || activity.title)}</p>
      <SnapshotCameraGuard
        studentId={user?.kid_mode_student?.id || user?.student_id}
        activityId={activity.id}
        expectedExpression={String(p.expected_expression || "")}
        onGraded={(res) => {
          setFeedback({ ok: res.verification.is_correct, text: res.verification.feedback });
          void recordAttempt({
            score: res.verification.is_correct ? 100 : 30,
            error_code: res.verification.error_code,
            input_mode: "camera_snapshot",
          });
        }}
      />
      <PlayerFeedback feedback={feedback} mastery={masteryResult} />
    </div>
  );
}

function PlayerFeedback({
  feedback,
  mastery,
}: {
  feedback: { ok: boolean; text: string } | null;
  mastery: AttemptResultOut | null;
}) {
  if (!feedback && !mastery) return null;
  return (
    <div className="space-y-2 pt-2">
      {feedback && (
        <div
          className={`flex items-center gap-2 rounded-xl border px-4 py-3 text-base font-bold ${
            feedback.ok
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-amber-200 bg-amber-50 text-amber-900"
          }`}
        >
          <CheckCircle2 className="h-5 w-5 shrink-0" />
          <span>{feedback.text}</span>
        </div>
      )}
      {mastery && (
        <div className="flex items-center gap-2 rounded-xl border border-blue-200 bg-blue-50 px-4 py-2.5 text-xs font-semibold text-blue-900">
          <Sparkles className="h-4 w-4 text-blue-700" />
          <span>
            Mức độ thành thạo BKT cập nhật: <strong>{mastery.mastery_percent}%</strong> • Xếp mức Thông tư 27:{" "}
            <strong>{mastery.tt27_level}</strong>
          </span>
        </div>
      )}
    </div>
  );
}
