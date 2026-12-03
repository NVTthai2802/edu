"use client";

export interface HandLandmark {
  x: number;
  y: number;
  z?: number;
}

export interface MediaPipeResults {
  multiHandLandmarks?: HandLandmark[][];
}

export interface MediaPipeHandsInstance {
  setOptions: (options: Record<string, unknown>) => void;
  onResults: (cb: (results: MediaPipeResults) => void) => void;
  send: (input: { image: HTMLVideoElement }) => Promise<void>;
  close?: () => void;
}

const MEDIAPIPE_LOCAL_BASE = "/mediapipe/hands";
const MEDIAPIPE_HANDS_SCRIPT = `${MEDIAPIPE_LOCAL_BASE}/hands.js`;

const loadedScripts = new Map<string, Promise<void>>();

function loadScript(src: string): Promise<void> {
  if (typeof window === "undefined") return Promise.reject(new Error("Browser required"));
  const existingPromise = loadedScripts.get(src);
  if (existingPromise) return existingPromise;

  const promise = new Promise<void>((resolve, reject) => {
    const existing = document.querySelector(`script[src="${src}"]`) as HTMLScriptElement | null;
    if (existing) {
      if (existing.dataset.loaded === "true") {
        resolve();
        return;
      }
      existing.addEventListener("load", () => resolve(), { once: true });
      existing.addEventListener("error", () => reject(new Error(`Failed to load ${src}`)), {
        once: true,
      });
      return;
    }

    const script = document.createElement("script");
    script.src = src;
    script.async = true;
    script.onload = () => {
      script.dataset.loaded = "true";
      resolve();
    };
    script.onerror = () => reject(new Error(`Không tải được MediaPipe tại ${src}`));
    document.head.appendChild(script);
  });

  loadedScripts.set(src, promise);
  return promise;
}

export async function createSelfHostedHands(): Promise<MediaPipeHandsInstance> {
  await loadScript(MEDIAPIPE_HANDS_SCRIPT);
  const w = window as unknown as {
    Hands?: new (opts: { locateFile: (file: string) => string }) => MediaPipeHandsInstance;
  };
  if (!w.Hands) {
    throw new Error("Không khởi tạo được MediaPipe Hands.");
  }
  const hands = new w.Hands({
    locateFile: (file: string) => `${MEDIAPIPE_LOCAL_BASE}/${file}`,
  });
  hands.setOptions({
    maxNumHands: 2,
    modelComplexity: 1,
    minDetectionConfidence: 0.65,
    minTrackingConfidence: 0.55,
  });
  return hands;
}

function landmarkDistance(a: HandLandmark, b: HandLandmark): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

export function countRaisedFingers(landmarks: HandLandmark[] | undefined): number {
  if (!landmarks || landmarks.length < 21) return 0;

  const fingerPairs: [number, number][] = [
    [8, 6],
    [12, 10],
    [16, 14],
    [20, 18],
  ];
  let count = fingerPairs.filter(
    ([tip, pip]) => landmarks[tip].y < landmarks[pip].y - 0.035
  ).length;

  const thumbAwayFromPalm = Math.abs(landmarks[4].x - landmarks[2].x) > 0.08;
  const thumbExtended =
    thumbAwayFromPalm &&
    landmarkDistance(landmarks[4], landmarks[0]) > landmarkDistance(landmarks[3], landmarks[0]);

  if (thumbExtended) count += 1;
  return count;
}

export function countFingersFromResults(results: MediaPipeResults): number {
  return (results.multiHandLandmarks || [])
    .slice(0, 2)
    .reduce((total, landmarks) => total + countRaisedFingers(landmarks), 0);
}
