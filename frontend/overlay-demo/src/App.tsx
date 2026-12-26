import { TryOnOverlay } from "@lib/overlay/TryOnOverlay";

const colours = [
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
  return (
    <div style={{ padding: 16, fontFamily: "system-ui, sans-serif" }}>
      <h1>FitSphere AI — Live Try-On (P1 demo)</h1>
      <p>
        Allow the camera, stand 1.5–4 m from it, and the garment follows your shoulders.
        Size / garment / colour / mirror / capture are the controls below the video.
      </p>
      <TryOnOverlay colours={colours} onCapture={downloadCapture} />
    </div>
  );
}
