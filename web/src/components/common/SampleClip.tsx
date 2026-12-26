/* A recorded run of the detector on a sample clip, made by deploy/record_camera.py.
   It stands in on the control room's camera screen until a real feed is connected. */
import { useReducedMotion } from "framer-motion";
import { useEffect, useState } from "react";
import still from "../../assets/camera-demo.jpg";
import clip from "../../assets/camera-demo.webm";

export function SampleClip({ label }: { label: string }) {
  const reduced = useReducedMotion();
  const [src, setSrc] = useState<string>();

  // Fetched whole, because Safari will not play a video from a server without byte ranges.
  useEffect(() => {
    let url = "";
    fetch(clip).then(r => r.blob()).then(blob => setSrc(url = URL.createObjectURL(blob))).catch(() => setSrc(clip));
    return () => { if (url) URL.revokeObjectURL(url); };
  }, []);

  return <video src={src} poster={still} controls muted loop playsInline autoPlay={!reduced} aria-label={label} className="h-full w-full object-contain" />;
}
