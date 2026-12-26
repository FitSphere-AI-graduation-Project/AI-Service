/**
 * useTryOn.ts — docs/05 §2, §7.
 *
 * The render loop: every animation frame take the camera frame, detect the
 * pose, smooth the landmarks, build the garment quad and composite.
 *
 * Keeps the React component thin: the component renders <video> + <canvas>
 * and passes the refs in; this hook owns the MediaPipe + warp lifecycle.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { OneEuroLandmarkFilter } from "../filters/one_euro_filter";
import { extractAnchors, type Anchors, type Landmark } from "../pose/keypoints";
import { PoseEstimator } from "../pose/pose_estimator";
import { buildQuad, type GarmentQuad } from "../render/mesh";
import { composeFrame } from "../render/compositor";
import { GarmentWarper } from "../render/warp";

export type TryOnStatus =
  | "idle"
  | "starting"
  | "no_camera"
  | "permission_denied"
  | "model_error"
  | "no_person"
  | "too_far"
  | "low_visibility"
  | "running";

export interface TryOnMetrics {
  fps: number;
  firstFrameMs: number | null;
}

export interface UseTryOnOptions {
  video: React.RefObject<HTMLVideoElement | null>;
  canvas: React.RefObject<HTMLCanvasElement | null>;
  /** Garment image (already loaded) + its natural size. */
  garment: CanvasImageSource | null;
  garmentWidth: number;
  garmentHeight: number;
  /** Size chip scale 0.85..1.15. */
  sizeScale?: number;
  mirror?: boolean;
  /** Start the camera + loop automatically (default true). */
  enabled?: boolean;
}

export interface UseTryOnResult {
  status: TryOnStatus;
  error: string | null;
  metrics: TryOnMetrics;
  /** Re-run the camera start (after a failure). */
  retry: () => void;
  /** Stop the camera and release the tracks. */
  stop: () => void;
}

const NEAREST_LANDMARKS = [0, 5, 6, 7, 8, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26];

export function useTryOn(opts: UseTryOnOptions): UseTryOnResult {
  const { video, canvas, garment, garmentWidth, garmentHeight, sizeScale = 1, mirror = false, enabled = true } = opts;
  const [status, setStatus] = useState<TryOnStatus>("idle");
  const [error, setError] = useState<string | null>(null);
  const [metrics, setMetrics] = useState<TryOnMetrics>({ fps: 0, firstFrameMs: null });

  const stopRef = useRef<(() => void) | null>(null);
  const statusRef = useRef<TryOnStatus>("idle");
  const sizeRef = useRef(sizeScale);
  sizeRef.current = sizeScale;
  const mirrorRef = useRef(mirror);
  mirrorRef.current = mirror;
  const retryKey = useRef(0);

  const setStatusSafe = useCallback((s: TryOnStatus) => {
    statusRef.current = s;
    setStatus(s);
  }, []);

  const start = useCallback(async () => {
    const v = video.current;
    const c = canvas.current;
    if (!v || !c) return;

    stopRef.current?.();
    setStatusSafe("starting");
    setError(null);

    // --- camera ---
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" }, audio: false });
    } catch (e) {
      const name = (e as DOMException)?.name ?? "";
      const denied = name === "NotAllowedError" || name === "SecurityError";
      setStatusSafe(denied ? "permission_denied" : "no_camera");
      setError(denied ? "Camera permission was denied." : "No camera was found on this device.");
      return;
    }
    v.srcObject = stream;
    await v.play().catch(() => undefined);

    // --- pose model ---
    const estimator = new PoseEstimator({
      modelUrl: "/models/pose_landmarker_lite.task",
      delegate: "GPU",
    });
    try {
      await estimator.init();
    } catch (e) {
      stream.getTracks().forEach((t) => t.stop());
      setStatusSafe("model_error");
      setError(e instanceof Error ? e.message : "Pose model failed to load.");
      return;
    }

    // --- canvas sized to the frame, DPR capped at 2 ---
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const resize = () => {
      const w = Math.max(1, Math.round(v.videoWidth * dpr));
      const h = Math.max(1, Math.round(v.videoHeight * dpr));
      if (c.width !== w || c.height !== h) {
        c.width = w;
        c.height = h;
      }
    };
    resize();

    // --- warper (rebuilt when the garment changes) ---
    let warper: GarmentWarper | null = null;
    if (garment) {
      warper = new GarmentWarper(garment as TexImageSource, garmentWidth, garmentHeight, c.width, c.height);
    }

    // expose live debug info so the UI can show why the garment is not drawn
    (window as any).__tryonDebug = (window as any).__tryonDebug || {};
    (window as any).__tryonDebug.warperBackend = warper ? warper.backend : null;

    const smoother = new OneEuroLandmarkFilter();
    let lastT = 0;
    let raf = 0;
    let running = true;
    let fpsWindow: number[] = [];
    let lastFpsReport = 0;
    let startedAt = performance.now();
    let firstFrame: number | null = null;
    let badSince: number | null = null;

    // Pose detection is throttled: the compositor still repaints the camera at
    // display rate, but MediaPipe only runs every `detectEveryMs`. On a slow
    // machine this keeps the video smooth and the shirt glued to the body.
    let lastDetectAt = 0;
    let latestQuad: GarmentQuad | null = null;
    let latestLandmarks: Landmark[] | null = null;
    let lastAnchorsStatus: Anchors["status"] = "no_person";
    const detectEveryMs = Number((import.meta as { env?: Record<string, string> }).env?.VITE_DETECT_EVERY_MS ?? 90) || 90;

    const loop = (now: number) => {
      if (!running) return;
      raf = requestAnimationFrame(loop);
      if (v.readyState < 2 || v.videoWidth === 0) return;
      if (c.width !== Math.round(v.videoWidth * dpr) || c.height !== Math.round(v.videoHeight * dpr)) {
        resize();
        // The warper was created before the camera reported its real resolution,
        // so resize its internal canvas to match the output canvas.
        if (warper) {
          warper.resize(c.width, c.height);
        }
      }

      const dt = lastT ? Math.min(0.1, (now - lastT) / 1000) : 1 / 30;
      lastT = now;

      // --- detection (throttled) ---
      if (now - lastDetectAt >= detectEveryMs) {
        lastDetectAt = now;
        const frame = estimator.detect(v, now);
        if (frame) {
          const sm = frame.landmarks.map((p, i) => {
            if (!NEAREST_LANDMARKS.includes(i)) return p;
            const s = smoother.filter(String(i), { x: p.x, y: p.y }, dt);
            return { ...p, x: s.x, y: s.y };
          });
          latestLandmarks = sm;
          const anchors = extractAnchors(sm);
          lastAnchorsStatus = anchors.status;
          latestQuad = anchors.status === "ok" ? buildQuad(anchors, { sizeScale: sizeRef.current }) : null;
          const dbg: any = (window as any).__tryonDebug || {};
          dbg.anchors = anchors.status;
          dbg.shoulderWidth = anchors.shoulderWidth;
          dbg.hasQuad = !!latestQuad;
          dbg.armor = anchors;
          dbg.lm = { ls: sm[11], rs: sm[12], lh: sm[23], rh: sm[24], lk: sm[25], rk: sm[26] };
          (window as any).__tryonDebug = dbg;
        } else {
          latestLandmarks = null;
          lastAnchorsStatus = "no_person";
          latestQuad = null;
        }

        // --- status: keep "no person" for > 1 s before showing a message ---
        if (lastAnchorsStatus !== "ok") {
          if (badSince === null) badSince = now;
          if (now - badSince > 1000 && statusRef.current !== lastAnchorsStatus) {
            setStatusSafe(lastAnchorsStatus as TryOnStatus);
          }
        } else {
          badSince = null;
          if (statusRef.current !== "running") setStatusSafe("running");
        }
      }

      // --- warp + composite (every display frame) ---
      const dbgR = (window as any).__tryonDebug || {};
      dbgR.warper = !!warper;
      dbgR.rendered = !!(warper && latestQuad && warper.render(latestQuad));
      (window as any).__tryonDebug = dbgR;
      if (warper && latestQuad && dbgR.rendered) {
        composeFrame({
          video: v,
          target: c,
          garment: warper.canvas,
          quad: latestQuad,
          landmarks: latestLandmarks,
          mirror: mirrorRef.current,
        });
        if (firstFrame === null) {
          firstFrame = performance.now() - startedAt;
          setMetrics((m) => ({ ...m, firstFrameMs: firstFrame }));
        }
      } else {
        // still draw the camera frame so the video is never frozen
        composeFrame({
          video: v,
          target: c,
          garment: null,
          quad: null,
          landmarks: null,
          mirror: mirrorRef.current,
        });
      }

      // --- fps counter (once a second) ---
      fpsWindow.push(now);
      if (now - lastFpsReport > 1000) {
        const cutoff = now - 1000;
        fpsWindow = fpsWindow.filter((t) => t >= cutoff);
        setMetrics((m) => ({ ...m, fps: fpsWindow.length }));
        lastFpsReport = now;
      }
    };

    raf = requestAnimationFrame(loop);
    setStatusSafe("running");

    stopRef.current = () => {
      running = false;
      cancelAnimationFrame(raf);
      stream.getTracks().forEach((t) => t.stop());
      v.srcObject = null;
      estimator.close();
      warper?.dispose();
      smoother.reset();
      stopRef.current = null;
    };
  }, [video, canvas, garment, garmentWidth, garmentHeight, setStatusSafe]);

  useEffect(() => {
    if (!enabled) return;
    void start();
    return () => stopRef.current?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled, retryKey.current, garment, garmentWidth, garmentHeight]);

  const retry = useCallback(() => {
    retryKey.current += 1;
    void start();
  }, [start]);

  const stop = useCallback(() => {
    stopRef.current?.();
    setStatusSafe("idle");
  }, [setStatusSafe]);

  return { status, error, metrics, retry, stop };
}
