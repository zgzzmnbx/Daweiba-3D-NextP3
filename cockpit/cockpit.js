"use strict";

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const icon = (name) => '<svg aria-hidden="true"><use href="#i-' + name + '"></use></svg>';
const key = "xpeng-e29.cockpit.1";
const paintPicker = $("#paint-picker");
const paints = new Map($$('input[name="paint"]',paintPicker).map(input => [input.value,input]));
const defaults = { locked: true, lights: true, ac: true, temp: 22, fan: 0, limit: 90, mode: "标准", paint: "green" };
const modes = { "节能": "加速响应平缓，优先考虑续航。", "标准": "兼顾日常通勤的响应与舒适度。", "运动": "加速响应更直接，转向手感更沉稳。" };
const demo = Object.freeze({ battery: 82, ratedRange: 820, km: 28.6, minutes: 42, consumption: 13.2 });
const samples = [11.7,11.9,12.3,12.1,11.8,12.6,13.0,12.8,13.4,13.0,12.7,13.1,13.8,14.4,
  13.9,14.1,15.2,15.0,14.1,13.7,13.9,13.1,12.7,13.1,12.4,12.7,13.4,13.3,14.4,14.1,14.5,13.8,
  13.2,13.4,13.0,12.6,12.9,12.1,12.3,12.6,12.0,12.5];
function restore() {
  const result = {...defaults};
  try {
    const data = JSON.parse(localStorage.getItem(key)) || {};
    for (const prop of ["locked","lights","ac"]) if (typeof data[prop] === "boolean") result[prop] = data[prop];
    if (Number.isInteger(data.temp * 2) && typeof data.temp === "number" && data.temp >= 16 && data.temp <= 30) result.temp = data.temp;
    if (Number.isInteger(data.fan) && data.fan >= 0 && data.fan <= 5) result.fan = data.fan;
    if ([80,90,100].includes(data.limit)) result.limit = data.limit;
    if (Object.prototype.hasOwnProperty.call(modes, data.mode)) result.mode = data.mode;
    if (paints.has(data.paint)) result.paint = data.paint;
  } catch { /* Storage may be unavailable in an embedded browser. */ }
  return result;
}
const state = restore();
function update(values) {
  Object.assign(state, values);
  try { localStorage.setItem(key, JSON.stringify(state)); } catch { /* In-memory controls still work. */ }
  paintControls();
  if (panel.open) paintPanel();
}

let feedbackTimer;
function feedback(message) {
  const node = $("#feedback");
  node.textContent = message;
  node.classList.add("visible");
  clearTimeout(feedbackTimer);
  feedbackTimer = setTimeout(() => node.classList.remove("visible"), 1700);
}

const table = $("#turntable");
const car = $("#car");
const frames = 36;
let frame = 0;
let requestNumber = 0;
let framePending = false;
let adjacentTimer;
let retryTimer;
let quickFetch = true;
const loaded = new Map();
function frameURL(index) {
  const finish = state.paint === "silver" ? "" : state.paint + "/";
  return "assets/orbit/" + finish + (state.lights ? "on/" : "off/") + String(index).padStart(2, "0") + ".webp";
}
function preload(url, priority = "high") {
  if (loaded.has(url)) return loaded.get(url);
  const img = new Image();
  img.fetchPriority = priority;
  const started = performance.now();
  const job = new Promise((resolve, reject) => {
    img.onload = () => {
      const elapsed = performance.now() - started;
      if (elapsed > 60) quickFetch = elapsed < 650;
      resolve(img);
    };
    img.onerror = () => { loaded.delete(url); quickFetch = false; reject(new Error("frame unavailable")); };
    img.src = url;
  });
  loaded.set(url, job);
  if (loaded.size > 10) loaded.delete(loaded.keys().next().value);
  return job;
}
function displayFrame(index) {
  frame = (index % frames + frames) % frames;
  const slot = frame;
  ++requestNumber;
  clearTimeout(adjacentTimer);
  clearTimeout(retryTimer);
  const preset = ({0:"前侧", 4:"侧面", 9:"后侧", 13:"正后"})[slot];
  table.setAttribute("aria-valuenow", String(slot * 10));
  table.setAttribute("aria-valuetext", (preset ? preset + "视角，" : "") + slot * 10 + " 度");
  $$("[data-view]").forEach(b => b.setAttribute("aria-pressed", String(Number(b.dataset.view) === slot)));
  if (!framePending) loadCurrentFrame();
}
async function loadCurrentFrame(attempt = 0) {
  const request = requestNumber, slot = frame;
  framePending = true;
  try {
    const img = await preload(frameURL(slot));
    if (request !== requestNumber) return;
    car.src = img.src;
    car.alt = $("#paint-name").textContent + "小鹏 P7，" + table.getAttribute("aria-valuetext") + "，位置灯" + (state.lights ? "点亮" : "关闭");
    if (location.protocol === "file:" || quickFetch) {
      adjacentTimer = setTimeout(async () => {
        for (const delta of [1, -1]) {
          if (request !== requestNumber || (!quickFetch && location.protocol !== "file:")) return;
          try { await preload(frameURL((slot + delta + frames) % frames), "low"); } catch { return; }
        }
      }, 350);
    }
  } catch {
    if (request === requestNumber) {
      if (attempt < 2) retryTimer = setTimeout(() => loadCurrentFrame(attempt + 1), 350 * (attempt + 1));
      else feedback("当前视角图像未能载入");
    }
  } finally {
    framePending = false;
    // A drag or paint change during the download queues only the latest requested view.
    if (request !== requestNumber) loadCurrentFrame();
  }
}
$$("[data-view]").forEach(b => b.addEventListener("click", () => displayFrame(Number(b.dataset.view))));
function paintLabel() {
  const input = paints.get(state.paint);
  const label = input.labels[0];
  input.checked = true;
  $("#paint-name").textContent = label.textContent.trim();
  paintPicker.style.setProperty("--swatch",label.style.getPropertyValue("--swatch"));
  $("summary",paintPicker).setAttribute("aria-label","选择车身颜色，当前为" + label.textContent.trim());
}
paintPicker.addEventListener("change", event => {
  if (!paints.has(event.target.value)) return;
  update({paint:event.target.value});
  paintLabel();
  displayFrame(frame);
});
paintPicker.addEventListener("click", event => {
  if (event.detail && event.target.closest("label") &&
      matchMedia("(max-width: 760px), (max-height: 560px)").matches) {
    // Let the label activate its native radio before returning the compact screen to the car.
    requestAnimationFrame(() => { paintPicker.open = false; });
  }
});
document.addEventListener("pointerdown", event => {
  if (paintPicker.open && !paintPicker.contains(event.target)) paintPicker.open = false;
});
paintPicker.addEventListener("focusout", event => {
  if (event.relatedTarget && !paintPicker.contains(event.relatedTarget)) paintPicker.open = false;
});
paintPicker.addEventListener("keydown", event => {
  if (event.key === "Escape" && paintPicker.open) {
    event.preventDefault();
    paintPicker.open = false;
    $("summary",paintPicker).focus();
  }
});
let drag = null;
table.addEventListener("pointerdown", e => {
  if (!e.isPrimary || e.button !== 0) return;
  drag = { id: e.pointerId, x: e.clientX, start: frame, step: Math.max(9, table.clientWidth / 38) };
  table.setPointerCapture(e.pointerId);
});
table.addEventListener("pointermove", e => {
  if (!drag || e.pointerId !== drag.id) return;
  const next = (drag.start + Math.round((e.clientX - drag.x) / drag.step)) % frames;
  if ((next + frames) % frames !== frame) displayFrame(next);
});
function endDrag(e) {
  if (drag && e.pointerId === drag.id) drag = null;
}
["pointerup","pointercancel","lostpointercapture"].forEach(type => table.addEventListener(type,endDrag));
table.addEventListener("keydown", e => {
  const next = ({ArrowRight:frame+1,ArrowLeft:frame-1,ArrowUp:frame+1,ArrowDown:frame-1,Home:0,End:35})[e.key];
  if (next === undefined) return;
  e.preventDefault();
  displayFrame(next);
});

const panel = $("#panel");
const content = $("#panel-body");
const range = Math.round(demo.battery * demo.ratedRange / 100);
let activePanel = "";
const names = {energy:"续航与充电", trip:"最近行程", climate:"座舱空调", mode:"驾驶模式"};
const fanName = () => state.fan ? state.fan + " 挡风" : "自动";
function paintControls() {
  $("#lock").setAttribute("aria-pressed", state.locked);
  $("#lock use").setAttribute("href",state.locked ? "#i-lock" : "#i-unlock");
  $("#lock-label").textContent = state.locked ? "已锁定" : "已解锁";
  $("#lights").setAttribute("aria-pressed", state.lights);
  $("#light-label").textContent = state.lights ? "已点亮" : "已关闭";
  $("#climate-label").textContent = state.ac ? state.temp.toFixed(1) + " °C · " + fanName() : "已关闭";
  $("#mode-label").textContent = state.mode;
  $("#limit-label").textContent = state.limit + "%";
  $("#range").textContent = range;
}
$("#lock").addEventListener("click", () => {
  update({locked:!state.locked});
  feedback(state.locked ? "模拟车门已锁定" : "模拟车门已解锁");
});
$("#lights").addEventListener("click", () => {
  update({lights:!state.lights});
  displayFrame(frame);
  feedback(state.lights ? "位置灯已点亮" : "位置灯已关闭");
});

function choices(label, prop, options) {
  return '<div class="choices" role="group" aria-label="' + label + '">' + options.map(([value, text]) =>
    '<button type="button" data-prop="' + prop + '" data-value="' + value + '">' + text + '</button>').join("") + '</div>';
}
function row(label, value) {
  return '<div class="panel-row"><span>' + label + '</span><b>' + value + '</b></div>';
}
function showPanel(name) {
  activePanel = name;
  $("#panel-title").textContent = names[name];
  if (name === "energy") {
    content.innerHTML = '<div class="panel-value"><strong>' + range + '</strong><small>km</small></div>' +
      row("当前电量", demo.battery + "%") + row("满电 CLTC 续航",demo.ratedRange + " km") +
      '<p class="panel-caption">充电上限</p>' + choices("充电上限","limit",[[80,"80%"],[90,"90%"],[100,"100%"]]);
  } else if (name === "trip") {
    content.innerHTML = '<div class="panel-value"><strong>28.6</strong><small>km</small></div>' +
      '<p class="panel-caption">行程能耗趋势</p><div class="large-chart"><canvas id="detail-chart" role="img" aria-label="42 分钟内的模拟能耗曲线"></canvas></div>' +
      row("行驶时间", "42 分钟") + row("平均车速", Math.round(demo.km/(demo.minutes/60)) + " km/h") + row("平均能耗","13.2 kWh/100km");
  } else if (name === "climate") {
    content.innerHTML = '<div class="panel-row"><span>空调电源</span><button class="small-toggle" data-action="power"></button></div>' +
      '<p class="panel-caption">设定温度</p><div class="climate-readout"><div class="panel-value"><strong id="temperature"></strong><small>°C</small></div>' +
      '<div class="stepper"><button data-action="cooler" aria-label="降低温度">' + icon("minus") + '</button>' +
      '<button data-action="warmer" aria-label="提高温度">' + icon("plus") + '</button></div></div>' +
      '<p class="panel-caption">风量</p>' + choices("风量","fan",[[0,"自动"],[1,"1"],[2,"2"],[3,"3"],[4,"4"],[5,"5"]]);
  } else {
    content.innerHTML = choices("驾驶模式","mode",Object.keys(modes).map(v => [v,v])) + '<p id="mode-note" class="mode-note"></p>';
  }
  paintPanel();
  panel.showModal();
  const chart = $("#detail-chart");
  if (chart) drawChart(chart);
}
function paintPanel() {
  $$("[data-prop]",content).forEach(b => {
    b.setAttribute("aria-pressed", String(state[b.dataset.prop]) === b.dataset.value);
    if (b.dataset.prop === "fan") b.disabled = !state.ac;
  });
  if (activePanel === "climate") {
    $("#temperature").textContent = state.temp.toFixed(1);
    const power = $('[data-action="power"]');
    power.textContent = state.ac ? "开启" : "关闭";
    power.setAttribute("aria-pressed",state.ac);
    $('[data-action="cooler"]').disabled = !state.ac || state.temp <= 16;
    $('[data-action="warmer"]').disabled = !state.ac || state.temp >= 30;
  }
  if (activePanel === "mode") $("#mode-note").textContent = modes[state.mode];
}
$$("[data-panel]").forEach(b => b.addEventListener("click", () => showPanel(b.dataset.panel)));
content.addEventListener("click", e => {
  const button = e.target.closest("button");
  if (!button || button.disabled) return;
  const {prop, value, action} = button.dataset;
  if (prop) update({[prop]: prop === "mode" ? value : Number(value)});
  if (action === "power") update({ac:!state.ac});
  if (action === "cooler" || action === "warmer") {
    update({temp: Math.max(16, Math.min(30, state.temp + (action === "cooler" ? -.5 : .5)))});
  }
});
panel.addEventListener("close", () => { activePanel = ""; });

function drawChart(canvas) {
  const w=canvas.clientWidth, h=canvas.clientHeight;
  if (!w || !h) return;
  const dpr=Math.min(window.devicePixelRatio || 1, 2);
  canvas.width=Math.round(w*dpr); canvas.height=Math.round(h*dpr);
  const ctx=canvas.getContext("2d");
  if (!ctx) return;
  ctx.scale(dpr,dpr);
  const pts=samples.map((y,i) => [i/(samples.length-1)*w, 3+(15.65-y)/4.8*(h-6)]);
  function trace() {
    ctx.beginPath(); ctx.moveTo(...pts[0]);
    for (let i=1; i<pts.length-1; i++) {
      const [x,y]=pts[i], [nx,ny]=pts[i+1];
      ctx.quadraticCurveTo(x,y,(x+nx)/2,(y+ny)/2);
    }
    ctx.lineTo(...pts[pts.length-1]);
  }
  trace();
  const fill=ctx.createLinearGradient(0,0,0,h);
  fill.addColorStop(0,"rgba(158,142,244,.31)"); fill.addColorStop(1,"rgba(158,142,244,0)");
  ctx.lineTo(w,h); ctx.lineTo(0,h); ctx.closePath(); ctx.fillStyle=fill; ctx.fill();
  trace(); ctx.strokeStyle="#ac9cf6"; ctx.lineWidth=1.8; ctx.stroke();
}

const meter = $("#battery-meter");
for (let i=0; i<36; i++) {
  const p=document.createElement("i");
  if (i<Math.round(demo.battery/100*36)) {
    p.className="lit"; p.style.setProperty("--cell-color","hsl(" + (249-i*.14) + " 58% " + (65+i*.53) + "%)");
  }
  meter.appendChild(p);
}
const miniChart=$("#trip-chart");
const redraw=() => { drawChart(miniChart); if (panel.open && $("#detail-chart")) drawChart($("#detail-chart")); };
if (window.ResizeObserver) new ResizeObserver(redraw).observe($(".telemetry"));
window.addEventListener("resize",redraw);
const full=$("#fullscreen");
if (!document.fullscreenEnabled) full.hidden=true;
full.addEventListener("click", async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch { feedback("当前环境未开放全屏"); }
});
document.addEventListener("fullscreenchange", () => {
  const expanded=!!document.fullscreenElement;
  full.setAttribute("aria-label", expanded ? "退出全屏" : "进入全屏");
  full.title=full.getAttribute("aria-label"); $("use",full).setAttribute("href",expanded ? "#i-exit" : "#i-full");
});
function setClock() {
  const now=new Date();
  $("#clock").textContent = String(now.getHours()).padStart(2,"0") + ":" + String(now.getMinutes()).padStart(2,"0");
  $("#clock").dateTime = now.toISOString();
}
setClock(); setInterval(setClock,12000);
paintLabel(); paintControls();
displayFrame(new URLSearchParams(location.search).get("view") === "rear" ? 13 : 0);
redraw();
