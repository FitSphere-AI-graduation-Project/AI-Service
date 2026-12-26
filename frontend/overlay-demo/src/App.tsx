import { useState } from "react";
import { TryOnOverlay, type GarmentColour } from "@lib/overlay/TryOnOverlay";

const SAMPLES: GarmentColour[] = [
  { label: "T-shirt Blue", url: "/garments/garment_shirt_blue.png" },
  { label: "T-shirt White", url: "/garments/garment_shirt_white.png" },
  { label: "Dress Red", url: "/garments/garment_dress_red.png" },
];

function downloadCapture(blob: Blob | null) {
  if (!blob) return;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  const stamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
  a.href = url;
  a.download = `fitsphere-tryon-${stamp}.png`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function App() {
  const [uploaded, setUploaded] = useState<GarmentColour | null>(null);
  const [inTryOn, setInTryOn] = useState(false);

  const onFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const url = URL.createObjectURL(file);
    setUploaded({ label: file.name, url });
    setInTryOn(false);
  };

  const chosen = uploaded ? [uploaded, ...SAMPLES] : SAMPLES;

  if (inTryOn) {
    return (
      <div style={{ padding: 16, fontFamily: "system-ui, sans-serif" }}>
        <h1>FitSphere AI — Live Try-On (P1 demo)</h1>
        <p style={{ color: "#555", fontSize: 13 }}>
          Allow the camera, stand 1.5–4 m from it, and the garment follows your shoulders.
        </p>
        <button
          type="button"
          onClick={() => setInTryOn(false)}
          style={{ marginBottom: 12, minHeight: 40, padding: "0 14px" }}
        >
          ← Back to garment list
        </button>
        <TryOnOverlay key={chosen[0].url} colours={chosen} onCapture={downloadCapture} />
      </div>
    );
  }

  return (
    <div style={{ padding: 16, fontFamily: "system-ui, sans-serif", maxWidth: 900 }}>
      <h1>FitSphere AI — Try it on</h1>
      <p style={{ color: "#555", fontSize: 13 }}>
        Upload a photo of the garment you want to try on, then press <b>Try on</b>.
      </p>

      <label
        style={{
          display: "block",
          border: "2px dashed #9aa0a6",
          borderRadius: 12,
          padding: 16,
          textAlign: "center",
          cursor: "pointer",
          marginBottom: 16,
          background: "#fafafa",
        }}
      >
        <input type="file" accept="image/*" onChange={onFile} style={{ display: "inline-block" }} />
        <div style={{ marginTop: 8, fontSize: 13, color: "#333" }}>
          {uploaded ? `Selected: ${uploaded.label}` : "No photo yet — choose a shirt image from your device"}
        </div>
      </label>

      {uploaded && (
        <div style={{ marginBottom: 16, textAlign: "center" }}>
          <img
            src={uploaded.url}
            alt="uploaded garment"
            style={{ maxHeight: 220, maxWidth: "100%", borderRadius: 12, border: "1px solid #ddd", background: "#fff" }}
          />
          <div>
            <button
              type="button"
              onClick={() => setInTryOn(true)}
              style={{
                marginTop: 10,
                minHeight: 48,
                padding: "0 28px",
                fontSize: 16,
                fontWeight: 600,
                color: "#fff",
                background: "#1a73e8",
                border: "none",
                borderRadius: 24,
                cursor: "pointer",
              }}
            >
              ▶ Try on
            </button>
          </div>
        </div>
      )}

      <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
        {SAMPLES.map((s) => (
          <div key={s.label} style={{ textAlign: "center", fontSize: 12 }}>
            <img
              src={s.url}
              alt={s.label}
              onClick={() => {
                setUploaded(s);
                setInTryOn(false);
              }}
              style={{ width: 90, height: 110, objectFit: "contain", border: "1px solid #ddd", borderRadius: 8, cursor: "pointer", background: "#fff" }}
            />
            <div>{s.label}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
