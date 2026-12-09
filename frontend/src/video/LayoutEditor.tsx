import React, { useRef, useState } from "react";
import {
  Eye,
  EyeOff,
  LockKeyhole,
  LockKeyholeOpen,
  Move,
  Undo2,
  Redo2,
  Upload,
  Save,
  FolderOpen,
} from "lucide-react";
import {
  constrainLayer,
  defaultLayout,
  formats,
  Layer,
  LayerId,
  layerNames,
  Layout,
  VideoFormat,
} from "./layout";

type EditorProps = {
  layout: Layout;
  selected: LayerId | null;
  onSelect: (id: LayerId | null) => void;
  onChange: (layout: Layout) => void;
  onBegin: () => void;
  onUpdate: (layout: Layout) => void;
  disabled: boolean;
  snap: boolean;
  background: string;
  color: string;
  accent: string;
  images: { left: string; right: string };
  caption: string;
  speaker?: string;
  visualizer: React.ReactNode;
};

export function LayoutCanvas(props: EditorProps) {
  const {
    layout,
    selected,
    onSelect,
    onChange,
    onBegin,
    onUpdate,
    disabled,
    snap,
  } = props;
  const scene = useRef<HTMLDivElement>(null);
  const drag = useRef<{
    id: LayerId;
    corner: string;
    x: number;
    y: number;
    start: Layout;
    begun: boolean;
    width: number;
    height: number;
  } | null>(null);
  const [guides, setGuides] = useState<{ x?: number; y?: number }>({});
  const size = formats[layout.format];
  function start(event: React.PointerEvent, id: LayerId, corner = "") {
    if (disabled || event.button !== 0) return;
    event.stopPropagation();
    onSelect(id);
    event.currentTarget.closest<HTMLElement>("[data-layer]")?.focus();
    if (layout.elements[id].locked) return;
    event.preventDefault();
    const bounds = scene.current!.getBoundingClientRect();
    drag.current = {
      id,
      corner,
      x: event.clientX,
      y: event.clientY,
      start: layout,
      begun: false,
      width: bounds.width,
      height: bounds.height,
    };
    scene.current!.setPointerCapture(event.pointerId);
  }
  function move(event: React.PointerEvent) {
    const action = drag.current;
    if (!action || disabled) return;
    const dx = ((event.clientX - action.x) / action.width) * 100;
    const dy = ((event.clientY - action.y) / action.height) * 100;
    if (!action.begun && Math.abs(dx) + Math.abs(dy) < 0.3) return;
    if (!action.begun) {
      onBegin();
      action.begun = true;
    }
    const initial = action.start.elements[action.id];
    let next = { ...initial };
    if (action.corner) {
      const left = action.corner.includes("w");
      const top = action.corner.includes("n");
      const edgeX = left
        ? Math.max(0, Math.min(initial.x + initial.w - 3, initial.x + dx))
        : Math.min(100, Math.max(initial.x + 3, initial.x + initial.w + dx));
      const edgeY = top
        ? Math.max(0, Math.min(initial.y + initial.h - 3, initial.y + dy))
        : Math.min(100, Math.max(initial.y + 3, initial.y + initial.h + dy));
      next = {
        ...next,
        x: left ? edgeX : initial.x,
        y: top ? edgeY : initial.y,
        w: left ? initial.x + initial.w - edgeX : edgeX - initial.x,
        h: top ? initial.y + initial.h - edgeY : edgeY - initial.y,
      };
    } else {
      next = constrainLayer({ ...next, x: initial.x + dx, y: initial.y + dy });
      const found: { x?: number; y?: number } = {};
      if (snap && !event.altKey) {
        for (const axis of ["x", "y"] as const) {
          const length = axis === "x" ? "w" : "h";
          const targets = [
            0,
            50,
            100,
            ...layout.order
              .filter((id) => id !== action.id && layout.elements[id].visible)
              .flatMap((id) => {
                const item = layout.elements[id];
                return [
                  item[axis],
                  item[axis] + item[length] / 2,
                  item[axis] + item[length],
                ];
              }),
          ];
          let best = 1.1;
          let delta = 0;
          for (const offset of [0, next[length] / 2, next[length]])
            for (const target of targets) {
              const difference = target - next[axis] - offset;
              if (Math.abs(difference) < best) {
                best = Math.abs(difference);
                delta = difference;
                found[axis] = target;
              }
            }
          next[axis] += delta;
        }
      }
      setGuides(found);
    }
    next = constrainLayer(next);
    onUpdate({
      ...action.start,
      elements: { ...action.start.elements, [action.id]: next },
    });
  }
  function end(event: React.PointerEvent, cancelled = false) {
    if (cancelled && drag.current?.begun) onUpdate(drag.current.start);
    drag.current = null;
    setGuides({});
    if (scene.current?.hasPointerCapture(event.pointerId))
      scene.current.releasePointerCapture(event.pointerId);
  }
  return (
    <div
      ref={scene}
      className="video-scene layout-canvas"
      aria-label="Editable video canvas"
      style={{
        aspectRatio: `${size.width} / ${size.height}`,
        background: props.background,
      }}
      onPointerMove={move}
      onPointerUp={(event) => end(event)}
      onPointerCancel={(event) => end(event, true)}
      onPointerDown={() => onSelect(null)}
    >
      {layout.background_image && (
        <div className="layout-backdrop" aria-hidden="true">
          <img
            src={`/api/video/image/${layout.background_image}`}
            style={{
              objectFit: layout.background_fit,
              objectPosition: `${layout.background_x}% ${layout.background_y}%`,
            }}
            alt=""
          />
          <div style={{ background: `rgba(0,0,0,${layout.background_dim})` }} />
        </div>
      )}
      {layout.order.map((id, index) => {
        const item = layout.elements[id];
        const photo = id.endsWith("_photo");
        const left = id === "left_photo";
        const text = id === "captions" ? props.caption : item.text;
        return (
          <div
            key={id}
            data-layer={id}
            role="button"
            aria-label={`Move ${layerNames[id]}`}
            aria-pressed={selected === id}
            tabIndex={disabled || !item.visible ? -1 : 0}
            className={`layout-layer ${selected === id ? "is-selected" : ""} ${item.locked ? "is-locked" : ""}`}
            style={{
              left: `${item.x}%`,
              top: `${item.y}%`,
              width: `${item.w}%`,
              height: `${item.h}%`,
              zIndex: index + 1,
              display: item.visible ? undefined : "none",
            }}
            onPointerDown={(event) => start(event, id)}
            onFocus={() => onSelect(id)}
            onKeyDown={(event) => {
              if (event.key === "Escape") {
                onSelect(null);
                event.currentTarget.blur();
              }
              if (
                item.locked ||
                disabled ||
                !["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(
                  event.key,
                )
              )
                return;
              event.preventDefault();
              const step = event.shiftKey ? 10 : 1;
              const x =
                item.x +
                ((event.key === "ArrowLeft"
                  ? -step
                  : event.key === "ArrowRight"
                    ? step
                    : 0) *
                  100) /
                  size.width;
              const y =
                item.y +
                ((event.key === "ArrowUp"
                  ? -step
                  : event.key === "ArrowDown"
                    ? step
                    : 0) *
                  100) /
                  size.height;
              onChange({
                ...layout,
                elements: {
                  ...layout.elements,
                  [id]: constrainLayer({ ...item, x, y }),
                },
              });
            }}
          >
            <div
              className={`layout-content ${photo ? "layout-photo" : id === "visualizer" ? "layout-wave" : "layout-text"}`}
              style={{
                color: props.color,
                fontSize: `${(item.font_size / size.width) * 100}cqw`,
                padding:
                  !photo && id !== "visualizer"
                    ? `${(3 / size.width) * 100}cqw ${(6 / size.width) * 100}cqw`
                    : undefined,
                outline: photo
                  ? `${0.3}cqw solid ${props.speaker === (left ? "HOST 1" : "HOST 2") ? props.accent : "#64748b"}`
                  : undefined,
              }}
            >
              {photo ? (
                <img
                  draggable={false}
                  src={`/api/video/image/${props.images[left ? "left" : "right"]}`}
                  alt=""
                  style={{
                    objectFit: item.fit,
                    objectPosition: `${item.focal_x}% ${item.focal_y}%`,
                  }}
                />
              ) : id === "visualizer" ? (
                props.visualizer
              ) : (
                <span>{text}</span>
              )}
            </div>
            {selected === id && !disabled && (
              <>
                <span className="layer-selection-name">
                  {layerNames[id]}
                  {item.locked ? " · Locked" : ""}
                </span>
                {!item.locked &&
                  ["nw", "ne", "sw", "se"].map((corner) => (
                    <span
                      key={corner}
                      className={`resize-handle ${corner}`}
                      onPointerDown={(event) => start(event, id, corner)}
                      aria-hidden="true"
                    />
                  ))}
              </>
            )}
          </div>
        );
      })}
      {guides.x !== undefined && (
        <span
          className="snap-guide vertical"
          style={{ left: `${guides.x}%` }}
        />
      )}
      {guides.y !== undefined && (
        <span
          className="snap-guide horizontal"
          style={{ top: `${guides.y}%` }}
        />
      )}
    </div>
  );
}

export function LayoutToolbar({
  undo,
  redo,
  canUndo,
  canRedo,
  snap,
  setSnap,
  save,
  load,
  disabled,
}: {
  undo: () => void;
  redo: () => void;
  canUndo: boolean;
  canRedo: boolean;
  snap: boolean;
  setSnap: (value: boolean) => void;
  save: () => void;
  load: () => void;
  disabled: boolean;
}) {
  return (
    <div className="layout-toolbar" aria-label="Layout tools">
      <span>
        <Move size={14} /> Drag to arrange
      </span>
      <div>
        <button
          className="icon-button"
          aria-label="Undo layout"
          title="Undo layout"
          disabled={disabled || !canUndo}
          onClick={undo}
        >
          <Undo2 size={16} />
        </button>
        <button
          className="icon-button"
          aria-label="Redo layout"
          title="Redo layout"
          disabled={disabled || !canRedo}
          onClick={redo}
        >
          <Redo2 size={16} />
        </button>
        <button
          className={`btn btn-quiet ${snap ? "selected" : ""}`}
          aria-pressed={snap}
          disabled={disabled}
          onClick={() => setSnap(!snap)}
        >
          Snap
        </button>
        <button
          className="icon-button"
          aria-label="Save design"
          title="Save design on this browser"
          disabled={disabled}
          onClick={save}
        >
          <Save size={16} />
        </button>
        <button
          className="icon-button"
          aria-label="Load saved design"
          title="Load saved design"
          disabled={disabled}
          onClick={load}
        >
          <FolderOpen size={16} />
        </button>
      </div>
    </div>
  );
}

export function LayoutInspector({
  layout,
  selected,
  onSelect,
  onChange,
  uploadBackground,
}: {
  layout: Layout;
  selected: LayerId | null;
  onSelect: (id: LayerId) => void;
  onChange: (value: Layout) => void;
  uploadBackground: (file: File) => void;
}) {
  const file = useRef<HTMLInputElement>(null);
  const item = selected ? layout.elements[selected] : null;
  const update = (change: Partial<Layer>) => {
    if (item && selected)
      onChange({
        ...layout,
        elements: {
          ...layout.elements,
          [selected]: constrainLayer({ ...item, ...change }),
        },
      });
  };
  const numeric = (label: string, key: "x" | "y" | "w" | "h") => (
    <label>
      {label} %
      <input
        className="field"
        type="number"
        step="0.1"
        min={key === "w" || key === "h" ? 3 : 0}
        max={100}
        value={Math.round(item![key] * 100) / 100}
        disabled={item!.locked}
        onChange={(e) => {
          if (e.target.value !== "" && Number.isFinite(e.target.valueAsNumber))
            update({ [key]: e.target.valueAsNumber });
        }}
      />
    </label>
  );
  return (
    <>
      <section className="inspector-section">
        <h2>Video format</h2>
        <select
          className="field"
          aria-label="Video format"
          value={layout.format}
          onChange={(e) => {
            const preset = defaultLayout(e.target.value as VideoFormat);
            // A format change applies a suitable arrangement, keeping text, crop and visibility.
            for (const id of layout.order)
              preset.elements[id] = {
                ...layout.elements[id],
                ...Object.fromEntries(
                  ["x", "y", "w", "h", "font_size"].map((key) => [
                    key,
                    preset.elements[id][key],
                  ]),
                ),
              };
            onChange({
              ...layout,
              format: preset.format,
              elements: preset.elements,
            });
          }}
        >
          {Object.entries(formats).map(([id, format]) => (
            <option key={id} value={id}>
              {format.label}
            </option>
          ))}
        </select>
        <p className="muted">
          Changing format rearranges the layers. Undo restores your previous
          layout.
        </p>
      </section>
      <section className="inspector-section">
        <h2>Layers</h2>
        <p className="muted">
          Select on the canvas or below. The top layer appears in front.
        </p>
        {selected && item && (
          <div className="layer-properties">
            <strong>{layerNames[selected]}</strong>
            {selected === "captions" && (
              <p className="muted">
                Move the caption area here. Edit its words and timings in the
                Captions tab.
              </p>
            )}
            <div className="layout-dimensions">
              {numeric("X", "x")}
              {numeric("Y", "y")}
              {numeric("Width", "w")}
              {numeric("Height", "h")}
            </div>
            <fieldset disabled={item.locked}>
              <div
                className="alignment-controls"
                aria-label="Align selected layer"
              >
                {(
                  [
                    "Left",
                    "Center",
                    "Right",
                    "Top",
                    "Middle",
                    "Bottom",
                  ] as const
                ).map((align) => (
                  <button
                    className="btn btn-quiet"
                    key={align}
                    onClick={() =>
                      update(
                        align === "Left"
                          ? { x: 0 }
                          : align === "Center"
                            ? { x: (100 - item.w) / 2 }
                            : align === "Right"
                              ? { x: 100 - item.w }
                              : align === "Top"
                                ? { y: 0 }
                                : align === "Middle"
                                  ? { y: (100 - item.h) / 2 }
                                  : { y: 100 - item.h },
                      )
                    }
                  >
                    {align}
                  </button>
                ))}
              </div>
              <div className="layer-order-controls">
                {["Send backward", "Bring forward"].map((label, direction) => (
                  <button
                    className="btn btn-quiet"
                    key={label}
                    disabled={
                      layout.order.indexOf(selected) === (direction ? 5 : 0)
                    }
                    onClick={() => {
                      const order = [...layout.order];
                      const at = order.indexOf(selected);
                      const to = at + (direction ? 1 : -1);
                      [order[at], order[to]] = [order[to], order[at]];
                      onChange({ ...layout, order });
                    }}
                  >
                    {label}
                  </button>
                ))}
              </div>
              {selected.endsWith("_name") && (
                <label className="field-label">
                  Display name
                  <input
                    className="field"
                    maxLength={80}
                    value={item.text}
                    onChange={(e) => update({ text: e.target.value })}
                  />
                </label>
              )}
              {(selected.endsWith("_name") || selected === "captions") && (
                <label className="field-label">
                  Font size
                  <input
                    className="field"
                    type="number"
                    min={12}
                    max={120}
                    value={item.font_size}
                    onChange={(e) => {
                      if (e.target.value !== "")
                        update({
                          font_size: Math.max(
                            12,
                            Math.min(120, +e.target.value),
                          ),
                        });
                    }}
                  />
                </label>
              )}
              {selected.endsWith("_photo") && (
                <>
                  <label className="field-label">
                    Image framing
                    <select
                      className="field"
                      value={item.fit}
                      onChange={(e) =>
                        update({ fit: e.target.value as Layer["fit"] })
                      }
                    >
                      <option value="cover">Fill frame (crop)</option>
                      <option value="contain">Fit whole image</option>
                    </select>
                  </label>
                  {(["focal_x", "focal_y"] as const).map((key, i) => (
                    <label className="range-field" key={key}>
                      {i ? "Vertical focus" : "Horizontal focus"}
                      <input
                        type="range"
                        min={0}
                        max={100}
                        value={item[key]}
                        onChange={(e) => update({ [key]: +e.target.value })}
                      />
                    </label>
                  ))}
                </>
              )}
            </fieldset>
            {item.locked && (
              <p className="muted">Unlock this layer to move or edit it.</p>
            )}
          </div>
        )}
        <div className="layout-layer-list">
          {[...layout.order].reverse().map((id) => (
            <div key={id} className={selected === id ? "selected" : ""}>
              <button
                className="layer-pick"
                aria-pressed={selected === id}
                onClick={() => onSelect(id)}
              >
                {layerNames[id]}
              </button>
              <button
                className="icon-button"
                aria-label={`${layout.elements[id].visible ? "Hide" : "Show"} ${layerNames[id]}`}
                onClick={() =>
                  onChange({
                    ...layout,
                    elements: {
                      ...layout.elements,
                      [id]: {
                        ...layout.elements[id],
                        visible: !layout.elements[id].visible,
                      },
                    },
                  })
                }
              >
                {layout.elements[id].visible ? (
                  <Eye size={15} />
                ) : (
                  <EyeOff size={15} />
                )}
              </button>
              <button
                className="icon-button"
                aria-label={`${layout.elements[id].locked ? "Unlock" : "Lock"} ${layerNames[id]}`}
                onClick={() =>
                  onChange({
                    ...layout,
                    elements: {
                      ...layout.elements,
                      [id]: {
                        ...layout.elements[id],
                        locked: !layout.elements[id].locked,
                      },
                    },
                  })
                }
              >
                {layout.elements[id].locked ? (
                  <LockKeyhole size={15} />
                ) : (
                  <LockKeyholeOpen size={15} />
                )}
              </button>
            </div>
          ))}
        </div>
        <button
          className="text-button"
          onClick={() => {
            const defaults = defaultLayout(layout.format);
            const elements = { ...layout.elements };
            for (const id of layout.order)
              if (!elements[id].locked)
                elements[id] = {
                  ...elements[id],
                  x: defaults.elements[id].x,
                  y: defaults.elements[id].y,
                  w: defaults.elements[id].w,
                  h: defaults.elements[id].h,
                };
            onChange({ ...layout, elements });
          }}
        >
          Reset unlocked positions
        </button>
      </section>
      <section className="inspector-section">
        <h2>Background image</h2>
        <div className="button-stack">
          <button
            className="btn btn-secondary"
            onClick={() => file.current?.click()}
          >
            <Upload size={16} />
            {layout.background_image
              ? "Replace background"
              : "Upload background"}
          </button>
          <input
            ref={file}
            type="file"
            hidden
            accept=".png,.jpg,.jpeg,.webp"
            aria-label="Upload background image"
            onChange={(e) => {
              const image = e.target.files?.[0];
              if (image) uploadBackground(image);
              e.target.value = "";
            }}
          />
          {layout.background_image && (
            <button
              className="text-button"
              onClick={() => onChange({ ...layout, background_image: null })}
            >
              Remove background image
            </button>
          )}
        </div>
        {layout.background_image && (
          <>
            <label className="field-label">
              Background framing
              <select
                className="field"
                value={layout.background_fit}
                onChange={(e) =>
                  onChange({
                    ...layout,
                    background_fit: e.target.value as "cover" | "contain",
                  })
                }
              >
                <option value="cover">Fill frame (crop)</option>
                <option value="contain">Fit whole image</option>
              </select>
            </label>
            {(["background_x", "background_y", "background_dim"] as const).map(
              (key, i) => (
                <label className="range-field" key={key}>
                  {
                    [
                      "Horizontal position",
                      "Vertical position",
                      "Darken image",
                    ][i]
                  }
                  <input
                    type="range"
                    min={0}
                    max={i === 2 ? 1 : 100}
                    step={i === 2 ? 0.01 : 1}
                    value={layout[key]}
                    onChange={(e) =>
                      onChange({ ...layout, [key]: +e.target.value })
                    }
                  />
                </label>
              ),
            )}
          </>
        )}
        <p className="muted">
          PNG, JPG or WebP · up to 12 MB. Your color fills any empty space.
        </p>
      </section>
    </>
  );
}
