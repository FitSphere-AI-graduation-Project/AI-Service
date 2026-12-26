/**
 * pose_estimator.ts — docs/05 §2, §10.
 *
 * Wraps MediaPipe PoseLandmarker (BlazePose lite, WASM) and returns 33
 * normalised landmarks for the current video frame. Runs fully client-side.
 *
 * The wasm fileset and the `.task` model are served from `public/models/`
 * (fetched by scripts/fetch_models.sh, never committed).
 */
import { FilesetResolver, PoseLandmarker } from "@mediapipe/tasks-vision";
import type { Landmark } from "./keypoints";

export interface PoseEstimatorOptions {
  /** Base URL where the wasm files live (default: "/models"). */
  wasmBase?: string;
  /** URL of the pose_landmarker task file (default: "/models/pose_landmarker_lite.task"). */
  modelUrl?: string;
  /** MediaPipe delegate. GPU preferred; CPU is the fallback. */
  delegate?: "GPU" | "CPU";
  numPoses?: number;
  minPoseDetectionConfidence?: number;
  minPosePresenceConfidence?: number;
  minTrackingConfidence?: number;
}

export interface PoseFrame {
  landmarks: Landmark[];
  /** world-space landmarks (metres), same 33-point order. */
  worldLandmarks: Landmark[];
  timestampMs: number;
}

const DEFAULTS: Required<
  Pick<PoseEstimatorOptions, "wasmBase" | "modelUrl" | "delegate" | "numPoses">
> = {
  wasmBase: "/models",
  modelUrl: "/models/pose_landmarker_lite.task",
  delegate: "GPU",
  numPoses: 1,
};

/**
 * Thin wrapper around MediaPipe PoseLandmarker. One instance per camera feed.
 * Call `init()` once, then `detect(video, tsMs)` once per frame, then `close()`.
 */
export class PoseEstimator {
  private landmarker: PoseLandmarker | null = null;
  private readonly opts: Required<PoseEstimatorOptions>;

  constructor(opts: PoseEstimatorOptions = {}) {
    this.opts = {
      ...DEFAULTS,
      ...opts,
    } as Required<PoseEstimatorOptions>;
  }

  get isReady(): boolean {
    return this.landmarker !== null;
  }

  /** Load wasm + model. Throws if the model file is missing or the browser can't run wasm. */
  async init(): Promise<void> {
    if (this.landmarker) return;
    if (typeof WebAssembly === "undefined") {
      throw new Error("pose_estimator: WebAssembly is not available");
    }
    const fileset = await FilesetResolver.forVisionTasks(this.opts.wasmBase);
    const build = (delegate: "GPU" | "CPU") =>
      PoseLandmarker.createFromOptions(fileset, {
        baseOptions: {
          modelAssetPath: this.opts.modelUrl,
          delegate,
        },
        runningMode: "VIDEO",
        numPoses: this.opts.numPoses,
        minPoseDetectionConfidence: this.opts.minPoseDetectionConfidence ?? 0.5,
        minPosePresenceConfidence: this.opts.minPosePresenceConfidence ?? 0.5,
        minTrackingConfidence: this.opts.minTrackingConfidence ?? 0.5,
      });
    try {
      this.landmarker = await build(this.opts.delegate);
    } catch (e) {
      // GPU delegate is unavailable on some laptops (no WebGL2 / blocklisted
      // driver). Fall back to CPU once instead of failing the whole try-on.
      if (this.opts.delegate === "GPU") {
        this.landmarker = await build("CPU");
      } else {
        throw e;
      }
    }
  }

  /**
   * Run one detection on the current frame. Returns null when no pose is
   * found (the caller then shows "no person" and hides the overlay).
   */
  detect(source: HTMLVideoElement | HTMLCanvasElement | ImageBitmap, timestampMs: number): PoseFrame | null {
    const lm = this.landmarker;
    if (!lm) return null;
    const res = lm.detectForVideo(source, timestampMs);
    const pose = res.landmarks?.[0];
    if (!pose || pose.length < 33) return null;
    const world = res.worldLandmarks?.[0] ?? [];
    return {
      landmarks: pose.map((p) => ({ x: p.x, y: p.y, z: p.z, visibility: p.visibility })),
      worldLandmarks: world.map((p) => ({ x: p.x, y: p.y, z: p.z, visibility: p.visibility })),
      timestampMs,
    };
  }

  close(): void {
    this.landmarker?.close();
    this.landmarker = null;
  }
}
