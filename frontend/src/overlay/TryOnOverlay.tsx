/**
 * TryOnOverlay.tsx — docs/05 §1, §7, §9.
 *
 * The live try-on surface: <video> (hidden, the canvas shows the composed
 * frame) + <canvas>, the controls, and the failure UX. The heavy lifting
 * lives in useTryOn; this component only wires the refs, the garment image,
 * and the user-facing messages.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { TryOnControls, sizeScaleOf, type TryOnControlsProps } from "./TryOnControls";
import { useTryOn, type TryOnStatus } from "./useTryOn";

export interface GarmentColour {
  label: string;
  url: string;
}

export interface TryOnOverlayProps {
  /** One or more colour variants; index 0 is the default. */
  colours?: GarmentColour[];
  /** Called when the user captures a photo. */
  onCapture?: (blob: Blob | null) => void;
  /** Optional CTA rendered when the camera is unavailable. */
  onFallbackToPhoto?: () => void;
  /** Start the camera automatically (default true). */
  autoStart?: boolean;
}

const MESSAGES: Partial<Record<TryOnStatus, string>> = {
  no_camera: "No camera found on this device.",
  permission_denied: "Camera permission was denied.",
  model_error: "The try-on model could not load.",
  no_person: "Show your upper body to the camera.",
  too_far: "Move closer to the camera.",
  low_visibility: "Step into better light / face the camera.",
};

const DEFAULT_COLOURS: GarmentColour[] = [{ label: "Blue", url: "/garments/garment_shirt_blue.png" }];

function loadImage(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("garment image failed: " + url));
    img.src = url;
  });
}

export function TryOnOverlay({ colours, onCapture, onFallbackToPhoto, autoStart = true }: TryOnOverlayProps) {
  const variants = colours && colours.length > 0 ? colours : DEFAULT_COLOURS;
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  const [colourIndex, setColourIndex] = useState(0);
  const [size, setSize] = useState<TryOnControlsProps["size"]>("M");
  const [mirror, setMirror] = useState(true);
  const [garment, setGarment] = useState<HTMLImageElement | null>(null);

  const current = variants[Math.min(colourIndex, variants.length - 1)];

  // load the selected garment image whenever the colour changes
  useEffect(() => {
    if (!current) return;
    let alive = true;
    setGarment(null);
    loadImage(current.url)
      .then((img) => {
        if (alive) setGarment(img);
      })
      .catch(() => {
        if (alive) setGarment(null);
      });
    return () => {
      alive = false;
    };
  }, [current]);

  const hook = useTryOn({
    video: videoRef,
    canvas: canvasRef,
    garment,
    garmentWidth: garment?.naturalWidth ?? 1,
    garmentHeight: garment?.naturalHeight ?? 1,
    sizeScale: sizeScaleOf(size),
    mirror,
    enabled: autoStart,
  });

  const statusText = useMemo(() => {
    if (hook.error) return hook.error;
    if (hook.status === "running") {
      const base = hook.metrics.fps ? `${hook.metrics.fps} fps` : "Starting…";
      const d = (window as any).__tryonDebug;
      if (d) {
        return `${base} · ${d.anchors ?? "?"} · quad:${d.hasQuad ? "yes" : "no"} · draw:${d.rendered ? "yes" : "no"} · gl:${d.warperBackend ?? "?"}`;
      }
      return base;
    }
    return MESSAGES[hook.status] ?? "";
  }, [hook.error, hook.status, hook.metrics.fps]);

  const failed = hook.status === "no_camera" || hook.status === "permission_denied" || hook.status === "model_error";

  return (
    <div className="tryon-overlay" style={{ position: "relative", maxWidth: 720 }}>
      <div className="tryon-stage" style={{ position: "relative", aspectRatio: "4 / 3", background: "#111", borderRadius: 12, overflow: "hidden" }}>
        <video
          ref={videoRef}
          playsInline
          muted
          aria-hidden
          style={{ position: "absolute", width: 1, height: 1, opacity: 0 }}
        />
        <canvas
          ref={canvasRef}
          aria-label="Live try-on preview"
          style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover" }}
        />
        {failed && (
          <div role="alert" style={{ position: "absolute", inset: 0, display: "grid", placeItems: "center", textAlign: "center", padding: 24 }}>
            <div>
              <p>{MESSAGES[hook.status]}</p>
              <button type="button" onClick={hook.retry} style={{ minHeight: 44 }}>
                Try again
              </button>
              {onFallbackToPhoto && (
                <button type="button" onClick={onFallbackToPhoto} style={{ minHeight: 44, marginLeft: 8 }}>
                  Upload a photo instead
                </button>
              )}
            </div>
          </div>
        )}
      </div>

      <TryOnControls
        size={size}
        onSize={setSize}
        colours={variants}
        colourIndex={colourIndex}
        onColour={setColourIndex}
        mirror={mirror}
        onMirror={setMirror}
        onCapture={onCapture}
        canvas={canvasRef}
        status={statusText}
        disabled={failed || hook.status === "starting"}
      />
    </div>
  );
}
