/* The one map in the product. Its base is drawn from the OpenStreetMap data kept in this repository,
   so it works with no network; street tiles are added only when zoomed close in. */
import L from "leaflet";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { CircleMarker, MapContainer, Marker, Pane, Polygon, Polyline, TileLayer, Tooltip, useMap, useMapEvents, ZoomControl } from "react-leaflet";
import { useReference } from "../../context/reference";
import { TN_CENTRE } from "../../utils/geo";
import { cx } from "../common/ui";
import { pinIcon, type PinKind } from "./icons";

export interface Pin {
  id: string; lat: number; lon: number; kind: PinKind; label: string; tone?: string; size?: number;
  soft?: boolean; pulse?: boolean; picked?: boolean; glide?: boolean; onClick?: () => void; top?: boolean;
}
export interface Line { id: string; points: [number, number][]; colour?: string; dashed?: boolean; width?: number }

const STREETS_FROM = 11;

/* The map draws on a canvas, which cannot read CSS variables: look each colour up for the theme
   in force, and draw again when the theme's class on <html> changes. */
function useCssColour() {
  const [, setSkin] = useState("");
  useEffect(() => {
    const root = document.documentElement;
    const watch = new MutationObserver(() => setSkin(root.className));
    watch.observe(root, { attributes: true, attributeFilter: ["class"] });
    setSkin(root.className);
    return () => watch.disconnect();
  }, []);
  return (colour: string) => {
    const name = /^var\((--[\w-]+)\)$/.exec(colour)?.[1];
    return name ? getComputedStyle(document.documentElement).getPropertyValue(name).trim() : colour;
  };
}

function Base() {
  const css = useCssColour();
  const shapes = useReference(s => s.map);
  const [zoom, setZoom] = useState(useMap().getZoom());
  useMapEvents({ zoomend: e => setZoom(e.target.getZoom()) });
  const outline = useMemo(() => shapes?.outline.map(ring => ring.map(([lon, lat]) => [lat, lon] as [number, number])) ?? [], [shapes]);
  const roads = useMemo(() => shapes?.roads.map(road => road.map(([lon, lat]) => [lat, lon] as [number, number])) ?? [], [shapes]);
  return (
    <>
      {/* Below the street tiles, so they cover it when they load and it stays when they cannot. */}
      <Pane name="rs-land" style={{ zIndex: 150 }}>
        {outline.length > 0 && <Polygon positions={outline} interactive={false} pathOptions={{ color: css("var(--map-border)"), weight: 1.2, fillColor: css("var(--map-land)"), fillOpacity: 1 }} />}
        {zoom < STREETS_FROM && roads.length > 0 && <Polyline positions={roads} interactive={false} smoothFactor={2} pathOptions={{ color: css("var(--map-road)"), weight: zoom < 9 ? 0.6 : 1.2 }} />}
      </Pane>
      {zoom >= STREETS_FROM && (
        <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" maxZoom={19} referrerPolicy="strict-origin-when-cross-origin"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors' />
      )}
    </>
  );
}

/* Keeps the map the right size, and moves it smoothly when something is chosen. */
function Camera({ focus, fit, zoom }: { focus?: { lat: number; lon: number } | null; fit?: [number, number][]; zoom: number }) {
  const map = useMap();
  const key = focus ? `${focus.lat.toFixed(4)},${focus.lon.toFixed(4)}` : "";
  const fitKey = fit?.map(p => p[0].toFixed(3) + p[1].toFixed(3)).join("|") ?? "";
  useEffect(() => {
    const box = map.getContainer();
    const watch = new ResizeObserver(() => map.invalidateSize({ animate: false }));
    watch.observe(box);
    const on = () => box.classList.add("zooming"), off = () => box.classList.remove("zooming");
    map.on("zoomstart", on).on("zoomend", off);
    return () => { watch.disconnect(); map.off("zoomstart", on).off("zoomend", off); };
  }, [map]);
  useEffect(() => {
    if (fit && fit.length > 1) map.flyToBounds(L.latLngBounds(fit), { padding: [60, 60], maxZoom: 15, duration: 0.8 });
    else if (focus) map.flyTo([focus.lat, focus.lon], zoom, { duration: 0.8 });
  }, [key, fitKey]);
  return null;
}

function Clicks({ onClick, onView }: { onClick?: (lat: number, lon: number) => void; onView?: (zoom: number, bounds: L.LatLngBounds) => void }) {
  const map = useMapEvents({
    click: e => onClick?.(e.latlng.lat, e.latlng.lng),
    moveend: () => onView?.(map.getZoom(), map.getBounds()),
  });
  useEffect(() => { onView?.(map.getZoom(), map.getBounds()); }, []);
  return null;
}

export interface Spot { id: string; lat: number; lon: number; colour: string; radius: number; label?: string }

export function RoadMap({ pins = [], lines = [], dots = [], focus, fit, focusZoom = 14, centre = TN_CENTRE, zoom = 7, onClick, onView, className, children, interactive = true }: {
  pins?: Pin[]; lines?: Line[]; dots?: Spot[]; focus?: { lat: number; lon: number } | null; fit?: [number, number][]; focusZoom?: number;
  centre?: [number, number]; zoom?: number; onClick?: (lat: number, lon: number) => void;
  onView?: (zoom: number, bounds: L.LatLngBounds) => void; className?: string; children?: ReactNode; interactive?: boolean;
}) {
  const css = useCssColour();
  return (
    <div className={cx("relative isolate h-full w-full overflow-hidden", className)}>
      <MapContainer center={centre} zoom={zoom} preferCanvas zoomControl={false} minZoom={6} zoomSnap={0.5}
        dragging={interactive} scrollWheelZoom={interactive} doubleClickZoom={interactive} touchZoom={interactive} keyboard={interactive}
        attributionControl>
        <Base />
        {interactive && <ZoomControl position="bottomright" />}
        <Camera focus={focus} fit={fit} zoom={focusZoom} />
        <Clicks onClick={onClick} onView={onView} />
        {lines.map(line => (
          <Polyline key={line.id} positions={line.points} interactive={false}
            pathOptions={{ color: css(line.colour ?? "var(--accent)"), weight: line.width ?? 4, opacity: 0.9, dashArray: line.dashed ? "8 10" : undefined, lineCap: "round" }} />
        ))}
        {dots.map(dot => (
          <CircleMarker key={dot.id} center={[dot.lat, dot.lon]} radius={dot.radius}
            pathOptions={{ color: css(dot.colour), weight: 1, fillColor: css(dot.colour), fillOpacity: 0.65 }}>
            {dot.label && <Tooltip direction="top">{dot.label}</Tooltip>}
          </CircleMarker>
        ))}
        {pins.map(pin => (
          <Marker key={pin.id} position={[pin.lat, pin.lon]} icon={pinIcon(pin)} title={pin.label} alt={pin.label}
            zIndexOffset={pin.top || pin.picked ? 1000 : 0} eventHandlers={pin.onClick ? { click: pin.onClick } : undefined}>
            <Tooltip direction="top" offset={[0, -(pin.size ?? 30) / 2]}>{pin.label}</Tooltip>
          </Marker>
        ))}
      </MapContainer>
      {children}
    </div>
  );
}
