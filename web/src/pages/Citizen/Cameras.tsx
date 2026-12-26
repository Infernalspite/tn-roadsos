/* The camera detector, shown as one recorded run: the public demo's host cannot run it.
   The clip and its counts are written by deploy/record_camera.py. */
import { useReducedMotion } from "framer-motion";
import { useEffect, useState } from "react";
import still from "../../assets/camera-demo.jpg";
import clip from "../../assets/camera-demo.webm";
import { Card, DemoTag } from "../../components/common/ui";
import { CAMERA_DEMO } from "../../data/cameraDemo";
import { useT, useTitle } from "../../hooks";

export default function Cameras() {
  const t = useT();
  const reduced = useReducedMotion();
  const [src, setSrc] = useState<string>();
  useTitle(t("cameras_title"));

  // Fetched whole, because Safari will not play a video from a server without byte ranges.
  useEffect(() => {
    let url = "";
    fetch(clip).then(r => r.blob()).then(blob => setSrc(url = URL.createObjectURL(blob))).catch(() => setSrc(clip));
    return () => { if (url) URL.revokeObjectURL(url); };
  }, []);

  const figures = [["cameras_people", CAMERA_DEMO.people], ["cameras_vehicles", CAMERA_DEMO.vehicles], ["cameras_alerts", CAMERA_DEMO.alerts]] as const;

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <header>
        <h1 className="text-2xl font-extrabold">{t("cameras_title")}</h1>
        <p className="mt-1 text-muted">{t("cameras_body")}</p>
      </header>

      <Card className="overflow-hidden p-0">
        <video src={src} poster={still} controls muted loop playsInline autoPlay={!reduced} aria-label={t("cameras_recorded")} className="block aspect-[4/3] w-full bg-black" />
        <div className="space-y-3 p-4 sm:p-5">
          <DemoTag>{t("cameras_recorded")}</DemoTag>
          <p className="text-sm">{t("cameras_clip")}</p>
          <dl className="grid grid-cols-3 gap-2 text-center">
            {figures.map(([key, value]) => (
              <div key={key} className="flex flex-col-reverse justify-end rounded-2xl bg-hl p-3">
                <dt className="text-[11px] leading-tight text-muted">{t(key)}</dt>
                <dd className="font-display text-2xl font-extrabold tabular-nums">{value}</dd>
              </div>
            ))}
          </dl>
          <p className="text-[12px] text-muted">{t("cameras_counts")}</p>
        </div>
      </Card>

      <p className="text-sm text-muted">{t("cameras_live")}</p>
      <p className="text-[12px] text-muted">OpenCV sample video {CAMERA_DEMO.clip} (Apache 2.0) · YOLOX-s by Megvii (Apache 2.0)</p>
    </div>
  );
}
