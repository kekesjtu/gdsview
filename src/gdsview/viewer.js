"use strict";

const layout = JSON.parse(document.querySelector("#layout-data").textContent);
const [xmin, ymin, xmax, ymax] = layout.bounds;
const layoutWidth = xmax - xmin;
const layoutHeight = ymax - ymin;
const numberFormat = new Intl.NumberFormat("zh-CN");
const scaleFormat = new Intl.NumberFormat("zh-CN", { maximumSignificantDigits: 3 });
const palette = ["#6ce2bb", "#ffba68", "#77b9ff", "#f293ce", "#d9ed79", "#a99aff", "#fa9183", "#63d6f2"];

const source = document.querySelector("#source");
source.textContent = layout.source;
source.title = layout.source;
const cell = document.querySelector("#cell");
cell.textContent = "cell " + layout.cell;
cell.title = cell.textContent;
document.title = layout.source + " · gdsview";

const canvas = document.querySelector("#layout");
const context = canvas.getContext("2d");
const layerCanvas = document.createElement("canvas");
const layerContext = layerCanvas.getContext("2d");
const layerList = document.querySelector("#layers");
const visibleCount = document.querySelector("#visible-count");
const empty = document.querySelector("#empty");
const scaleBar = document.querySelector("#scale");

const layers = layout.layers.map((layer, index) => {
  const key = layer.layer + " / " + layer.datatype;
  const color = palette[index] ?? "hsl(" + ((index * 137.5) % 360) + " 75% 67%)";
  const item = document.createElement("li");
  item.className = "layer";
  const label = document.createElement("label");
  const checkbox = document.createElement("input");
  checkbox.type = "checkbox";
  checkbox.checked = true;
  checkbox.setAttribute("aria-label", "显示图层 " + key);
  checkbox.addEventListener("change", updateVisibility);
  const swatch = document.createElement("span");
  swatch.className = "swatch";
  swatch.style.backgroundColor = color;
  const name = document.createElement("span");
  name.className = "layer-key";
  name.textContent = key;
  const count = document.createElement("span");
  count.className = "polygon-count";
  count.textContent = numberFormat.format(layer.polygons.length);
  count.title = count.textContent + " 个多边形";
  label.append(checkbox, swatch, name, count);
  const solo = document.createElement("button");
  solo.type = "button";
  solo.textContent = "单看";
  solo.setAttribute("aria-label", "单独查看图层 " + key);
  solo.addEventListener("click", () => {
    for (const current of layers) current.checkbox.checked = current.checkbox === checkbox;
    updateVisibility();
  });
  item.append(label, solo);
  layerList.append(item);
  return { layer, checkbox, color, batches: null };
});

const view = { width: 0, height: 0, ratio: 1 };
const camera = { x: 0, y: 0, scale: 0 };
let frame = null;

function updateVisibility() {
  const visible = layers.filter((layer) => layer.checkbox.checked).length;
  visibleCount.textContent = visible + " / " + layers.length + " 可见";
  empty.hidden = visible !== 0;
  redraw();
}

function fitScale() {
  return 0.86 * Math.min(view.width / layoutWidth, view.height / layoutHeight);
}

function fit() {
  camera.scale = fitScale();
  camera.x = (view.width - layoutWidth * camera.scale) / 2;
  camera.y = (view.height + layoutHeight * camera.scale) / 2;
  redraw();
}

function zoomAt(factor, x, y) {
  const base = fitScale();
  const scale = Math.max(base / 10, Math.min(base * 2000, camera.scale * factor));
  const ratio = scale / camera.scale;
  camera.x = x + (camera.x - x) * ratio;
  camera.y = y + (camera.y - y) * ratio;
  camera.scale = scale;
  redraw();
}

function resize() {
  const { width, height } = canvas.getBoundingClientRect();
  if (!width || !height) return;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = layerCanvas.width = Math.round(width * ratio);
  canvas.height = layerCanvas.height = Math.round(height * ratio);
  if (camera.scale) {
    camera.x += (width - view.width) / 2;
    camera.y += (height - view.height) / 2;
  }
  Object.assign(view, { width, height, ratio });
  if (camera.scale) redraw();
  else fit();
}

function redraw() {
  if (frame === null) frame = requestAnimationFrame(draw);
}

function gridStep() {
  const target = 85 / camera.scale;
  const power = 10 ** Math.floor(Math.log10(target));
  const unit = target / power;
  return power * (unit < 2 ? 1 : unit < 5 ? 2 : 5);
}

function drawGrid(step) {
  context.setTransform(view.ratio, 0, 0, view.ratio, 0, 0);
  context.beginPath();
  const spacing = step * camera.scale;
  const xOffset = camera.x % spacing;
  const yOffset = camera.y % spacing;
  for (let x = xOffset; x < view.width; x += spacing) {
    context.moveTo(x, 0);
    context.lineTo(x, view.height);
  }
  for (let y = yOffset; y < view.height; y += spacing) {
    context.moveTo(0, y);
    context.lineTo(view.width, y);
  }
  context.lineWidth = 1;
  context.strokeStyle = "#223247";
  context.stroke();

  scaleBar.textContent = scaleFormat.format(step) + " µm";
  scaleBar.style.setProperty("--scale-width", spacing + "px");
}

function batchPolygons(polygons) {
  const batches = [];
  const batchSize = 512;
  for (let start = 0; start < polygons.length; start += batchSize) {
    const path = new Path2D();
    let left = Infinity, bottom = Infinity, right = -Infinity, top = -Infinity;
    const end = Math.min(start + batchSize, polygons.length);
    for (let p = start; p < end; p++) {
      const points = polygons[p];
      const originX = points[0];
      const originY = points[1];
      let area = 0;
      for (let i = 2; i < points.length - 2; i += 2) {
        area += (points[i] - originX) * (points[i + 3] - originY)
          - (points[i + 2] - originX) * (points[i + 1] - originY);
      }
      // Give exterior contours the same winding so overlapping polygons remain filled.
      const reverseWinding = area < 0;
      path.moveTo(originX - xmin, originY - ymin);
      for (let i = 0; i < points.length; i += 2) {
        const vertex = reverseWinding && i > 0 ? points.length - i : i;
        const x = points[vertex] - xmin;
        const y = points[vertex + 1] - ymin;
        if (i > 0) path.lineTo(x, y);
        left = Math.min(left, x);
        right = Math.max(right, x);
        bottom = Math.min(bottom, y);
        top = Math.max(top, y);
      }
      path.closePath();
    }
    batches.push({ path, left, bottom, right, top });
  }
  return batches;
}

function draw() {
  frame = null;
  if (!camera.scale) return;
  const { x, y, scale } = camera;
  const { ratio } = view;
  const left = -x / scale;
  const right = (view.width - x) / scale;
  const bottom = (y - view.height) / scale;
  const top = y / scale;

  context.resetTransform();
  context.clearRect(0, 0, canvas.width, canvas.height);
  drawGrid(gridStep());
  context.resetTransform();

  context.globalAlpha = 0.74;
  for (const layer of layers) {
    if (!layer.checkbox.checked) continue;
    if (!layer.batches) {
      layer.batches = batchPolygons(layer.layer.polygons);
      layer.layer.polygons = null;
    }
    layerContext.resetTransform();
    layerContext.clearRect(0, 0, layerCanvas.width, layerCanvas.height);
    layerContext.setTransform(ratio * scale, 0, 0, -ratio * scale, ratio * x, ratio * y);
    layerContext.fillStyle = layer.color;
    for (const batch of layer.batches) {
      if (batch.right < left || batch.left > right || batch.top < bottom || batch.bottom > top) continue;
      layerContext.fill(batch.path);
    }
    context.drawImage(layerCanvas, 0, 0);
  }
  context.globalAlpha = 1;
}

document.querySelector("#show-all").addEventListener("click", () => {
  for (const layer of layers) layer.checkbox.checked = true;
  updateVisibility();
});
document.querySelector("#fit").addEventListener("click", fit);

function zoomCenter(factor) {
  zoomAt(factor, view.width / 2, view.height / 2);
}

document.querySelector("#zoom-in").addEventListener("click", () => zoomCenter(1.4));
document.querySelector("#zoom-out").addEventListener("click", () => zoomCenter(1 / 1.4));
canvas.addEventListener("wheel", (event) => {
  event.preventDefault();
  const rect = canvas.getBoundingClientRect();
  const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? view.height : 1;
  const delta = Math.max(-300, Math.min(300, event.deltaY * unit));
  zoomAt(Math.exp(-delta * 0.002), event.clientX - rect.left, event.clientY - rect.top);
}, { passive: false });

let drag = null;
canvas.addEventListener("pointerdown", (event) => {
  if (event.button !== 0 || drag) return;
  canvas.setPointerCapture(event.pointerId);
  drag = { id: event.pointerId, x: event.clientX, y: event.clientY };
});
canvas.addEventListener("pointermove", (event) => {
  if (drag?.id !== event.pointerId) return;
  camera.x += event.clientX - drag.x;
  camera.y += event.clientY - drag.y;
  drag.x = event.clientX;
  drag.y = event.clientY;
  redraw();
});
canvas.addEventListener("lostpointercapture", (event) => {
  if (drag?.id === event.pointerId) drag = null;
});
canvas.addEventListener("keydown", (event) => {
  switch (event.key) {
    case "ArrowLeft": camera.x += 36; break;
    case "ArrowRight": camera.x -= 36; break;
    case "ArrowUp": camera.y += 36; break;
    case "ArrowDown": camera.y -= 36; break;
    default: return;
  }
  event.preventDefault();
  redraw();
});

new ResizeObserver(resize).observe(canvas);
updateVisibility();
