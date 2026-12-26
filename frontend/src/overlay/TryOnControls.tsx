/**
 * TryOnControls.tsx — docs/05 §7.
 *
 * Bottom sheet: size chips, colour swatches, mirror, capture.
 * Every control is a single tap (NFR-2: one-handed, sitting or standing),
 * keyboard reachable with visible focus, and exposes aria state.
 */
import { useRef } from "react";

export interface TryOnControlsProps {
  /** Size chip scale: S 0.9 / M 1.0 / L 1.05 / XL 1.1 */
  size: "S" | "M" | "L" | "XL";
  onSize: (s: "S" | "M" | "L" | "XL") => void;
  /** Colour variants: label + image url. */
  colours: { label: string; url: string }[];
  colourIndex: number;
  onColour: (i: number) => void;
  mirror: boolean;
  onMirror: (v: boolean) => void;
  /** Called with the composited PNG blob. */
  onCapture?: (blob: Blob | null) => void;
  /** Take the capture from this canvas (the composed frame). */
  canvas: React.RefObject<HTMLCanvasElement | null>;
  /** Current label, shown in a live region for screen readers. */
  status: string;
  disabled?: boolean;
}

export const SIZE_SCALE: Record<TryOnControlsProps["size"], number> = {
  S: 0.9,
  M: 1.0,
  L: 1.05,
  XL: 1.1,
};

export function sizeScaleOf(s: TryOnControlsProps["size"]): number {
  return SIZE_SCALE[s];
}

export function TryOnControls(props: TryOnControlsProps) {
  const { size, onSize, colours, colourIndex, onColour, mirror, onMirror, onCapture, canvas, status, disabled } = props;
  const sizes: TryOnControlsProps["size"][] = ["S", "M", "L", "XL"];
  const btn = useRef<HTMLButtonElement>(null);

  const capture = () => {
    const c = canvas.current;
    if (!c) return;
    c.toBlob((blob) => onCapture?.(blob), "image/png");
  };

  return (
    <div
      className="tryon-controls"
      role="toolbar"
      aria-label="Try-On controls"
      style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center" }}
    >
      <div role="radiogroup" aria-label="Size" style={{ display: "flex", gap: 6 }}>
        {sizes.map((s) => (
          <button
            key={s}
            type="button"
            role="radio"
            aria-checked={size === s}
            disabled={disabled}
            onClick={() => onSize(s)}
            style={{ minWidth: 44, minHeight: 44, fontWeight: size === s ? 600 : 400 }}
          >
            {s}
          </button>
        ))}
      </div>

      <div role="radiogroup" aria-label="Colour" style={{ display: "flex", gap: 6 }}>
        {colours.map((c, i) => (
          <button
            key={c.label}
            type="button"
            role="radio"
            aria-checked={i === colourIndex}
            aria-label={c.label}
            disabled={disabled}
            onClick={() => onColour(i)}
            style={{
              width: 36,
              height: 36,
              borderRadius: 18,
              border: i === colourIndex ? "2px solid currentColor" : "1px solid rgba(0,0,0,.2)",
              backgroundImage: `url(${c.url})`,
              backgroundSize: "cover",
              backgroundPosition: "center",
            }}
          />
        ))}
      </div>

      <button
        type="button"
        aria-pressed={mirror}
        aria-label="Mirror the camera"
        disabled={disabled}
        onClick={() => onMirror(!mirror)}
        style={{ minHeight: 44 }}
      >
        {mirror ? "Mirror: on" : "Mirror: off"}
      </button>

      <button
        ref={btn}
        type="button"
        aria-label="Capture the try-on photo"
        disabled={disabled}
        onClick={capture}
        style={{ minHeight: 44 }}
      >
        Capture
      </button>

      <span aria-live="polite" role="status" style={{ fontSize: 12 }}>
        {status}
      </span>
    </div>
  );
}
