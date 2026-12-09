import { useRef, useState } from "react";

export const layerIds = [
  "left_photo",
  "right_photo",
  "visualizer",
  "left_name",
  "right_name",
  "captions",
] as const;
export type LayerId = (typeof layerIds)[number];
export type VideoFormat = "landscape" | "portrait" | "square";
export type Layer = {
  x: number;
  y: number;
  w: number;
  h: number;
  visible: boolean;
  locked: boolean;
  font_size: number;
  text: string;
  fit: "cover" | "contain";
  focal_x: number;
  focal_y: number;
};
export type Layout = {
  version: 1;
  format: VideoFormat;
  elements: Record<LayerId, Layer>;
  order: LayerId[];
  background_image: string | null;
  background_fit: "cover" | "contain";
  background_x: number;
  background_y: number;
  background_dim: number;
};
export const formats = {
  landscape: { width: 1280, height: 720, label: "Landscape · 16:9" },
  portrait: { width: 720, height: 1280, label: "Portrait · 9:16" },
  square: { width: 1080, height: 1080, label: "Square · 1:1" },
};
export const layerNames: Record<LayerId, string> = {
  left_photo: "Host 1 photo",
  right_photo: "Host 2 photo",
  left_name: "Host 1 name",
  right_name: "Host 2 name",
  captions: "Captions",
  visualizer: "Audio visualizer",
};
const layer = (
  x: number,
  y: number,
  w: number,
  h: number,
  font_size = 25,
  text = "",
): Layer => ({
  x,
  y,
  w,
  h,
  font_size,
  text,
  visible: true,
  locked: false,
  fit: "cover",
  focal_x: 50,
  focal_y: 50,
});
export function defaultLayout(format: VideoFormat = "landscape"): Layout {
  let elements: Record<LayerId, Layer>;
  if (format === "portrait")
    elements = {
      left_photo: layer(8, 8, 38, 24),
      right_photo: layer(54, 8, 38, 24),
      left_name: layer(8, 33, 38, 5, 25, "HOST 1"),
      right_name: layer(54, 33, 38, 5, 25, "HOST 2"),
      visualizer: layer(15, 43, 70, 10),
      captions: layer(8, 59, 84, 30, 38),
    };
  else if (format === "square")
    elements = {
      left_photo: layer(7, 12, 37, 37),
      right_photo: layer(56, 12, 37, 37),
      left_name: layer(7, 5, 37, 6, 28, "HOST 1"),
      right_name: layer(56, 5, 37, 6, 28, "HOST 2"),
      visualizer: layer(25, 52, 50, 12),
      captions: layer(7, 70, 86, 24, 42),
    };
  else
    elements = {
      left_photo: layer(7, 14, 29, 51),
      right_photo: layer(64, 14, 29, 51),
      left_name: layer(7, 6, 29, 7, 25, "HOST 1"),
      right_name: layer(64, 6, 29, 7, 25, "HOST 2"),
      visualizer: layer(33, 52, 34, 15),
      captions: layer(6, 76, 88, 20, 46),
    };
  return {
    version: 1,
    format,
    elements,
    order: [...layerIds],
    background_image: null,
    background_fit: "cover",
    background_x: 50,
    background_y: 50,
    background_dim: 0.15,
  };
}
export function constrainLayer(value: Layer): Layer {
  const w = Math.min(100, Math.max(3, value.w));
  const h = Math.min(100, Math.max(3, value.h));
  return {
    ...value,
    w,
    h,
    x: Math.max(0, Math.min(100 - w, value.x)),
    y: Math.max(0, Math.min(100 - h, value.y)),
  };
}
export function validLayout(value: unknown): value is Layout {
  const layout = value as Layout;
  return (
    !!layout &&
    layout.version === 1 &&
    !!formats[layout.format] &&
    Array.isArray(layout.order) &&
    layout.order.length === 6 &&
    new Set(layout.order).size === 6 &&
    layout.order.every((id) => layerIds.includes(id)) &&
    layerIds.every((id) => {
      const item = layout.elements?.[id];
      return (
        item &&
        ["x", "y", "w", "h", "font_size", "focal_x", "focal_y"].every((key) =>
          Number.isFinite(item[key]),
        ) &&
        item.x >= 0 &&
        item.y >= 0 &&
        item.w >= 3 &&
        item.h >= 3 &&
        item.x + item.w <= 100.001 &&
        item.y + item.h <= 100.001 &&
        item.font_size >= 12 &&
        item.font_size <= 120 &&
        typeof item.text === "string" &&
        item.text.length <= 80 &&
        typeof item.visible === "boolean" &&
        typeof item.locked === "boolean" &&
        ["cover", "contain"].includes(item.fit) &&
        item.focal_x >= 0 &&
        item.focal_x <= 100 &&
        item.focal_y >= 0 &&
        item.focal_y <= 100
      );
    }) &&
    ["cover", "contain"].includes(layout.background_fit) &&
    [layout.background_x, layout.background_y].every(
      (n) => Number.isFinite(n) && n >= 0 && n <= 100,
    ) &&
    Number.isFinite(layout.background_dim) &&
    layout.background_dim >= 0 &&
    layout.background_dim <= 1 &&
    (layout.background_image === null ||
      (typeof layout.background_image === "string" &&
        /^(?:[a-f0-9]{32}|preset-left|preset-right)$/.test(
          layout.background_image,
        )))
  );
}

export function useLayoutHistory() {
  const [layout, setLayout] = useState<Layout>(() => defaultLayout());
  const history = useRef<Layout[]>([]);
  const future = useRef<Layout[]>([]);
  const current = useRef(layout);
  const [, refresh] = useState(0);
  const assign = (value: Layout) => {
    current.current = value;
    setLayout(value);
  };
  function commit(value: Layout) {
    if (JSON.stringify(value) === JSON.stringify(current.current)) return;
    history.current = [...history.current.slice(-49), current.current];
    future.current = [];
    assign(value);
  }
  function begin() {
    history.current = [...history.current.slice(-49), current.current];
    future.current = [];
    refresh((n) => n + 1);
  }
  function undo() {
    const previous = history.current.pop();
    if (previous) {
      future.current.push(current.current);
      assign(previous);
    }
  }
  function redo() {
    const next = future.current.pop();
    if (next) {
      history.current.push(current.current);
      assign(next);
    }
  }
  return {
    layout,
    commit,
    begin,
    update: assign,
    undo,
    redo,
    canUndo: history.current.length > 0,
    canRedo: future.current.length > 0,
  };
}
