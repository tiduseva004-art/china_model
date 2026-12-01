// Keyboard & mouse cheat-sheet.
import { icon } from "../ui/icon.js";

const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");
const MOD = isMac ? "⌘" : "Ctrl";

const ROWS = [
  ["Move", [
    [["Drag", "←↑→↓", "WASD"], "Pan the map"],
    [["Scroll", "+", "–"], "Zoom in and out"],
    [["Double-click"], "Zoom in on a spot"],
    [["Two fingers"], "Pinch to zoom, drag to pan (touch)"],
    [["Minimap"], "Click or drag to jump"],
  ]],
  ["Explore", [
    [["Click city"], "Open the city screen"],
    [["Click land"], "Open that state"],
    [["/", `${MOD} K`], "Search cities and states"],
    [["L", "Shift L"], "Next / previous lens"],
    [["Legend"], "Hover or drag the scale to show only that range"],
    [["R"], "Show or hide resources"],
    [["Timeline"], "Drag the year slider 2015–2024 to replay real yearbook series; press ▶ to play"],
  ]],
  ["Panels", [
    [["?"], "This help"],
    [["Esc"], "Close help, search, Almanac, then the panel"],
  ]],
];

export function initHelp() {
  const modal = document.getElementById("help");
  if (!modal) return { open() {}, close() {}, get isOpen() { return false; } };
  const card = modal.querySelector(".help-card");
  let restore = null;
  card.innerHTML = `
    <button class="icon-btn help-close" data-close aria-label="Close help">${icon("close", "✕", { size: 13 })}</button>
    <h2 id="help-title">${icon("help", "?", { size: 22 })}<span>Controls</span></h2>
    <div class="help-cols">${ROWS.map(([title, rows]) => `
      <section><h3>${title}</h3>${rows.map(([keys, what]) => `
        <div class="help-row"><span class="keys">${keys.map((k) => `<kbd>${k}</kbd>`).join("")}</span><span>${what}</span></div>`).join("")}
      </section>`).join("")}</div>
    <div class="help-disclaimer" role="note" style="margin:14px 0 10px;padding:10px 12px;border:1px solid rgba(201,164,92,.4);border-radius:8px;background:rgba(201,164,92,.08);font-size:12.5px;line-height:1.7">
      <b style="color:#c9a45c">🎮 游戏化模拟声明</b><br>
      本作品是一款基于公开统计数据构建的<b>策略游戏式交互地图</b>，属于<b>游戏化模拟与可视化科普</b>，<b>不代表真实国土面积，不构成任何行政区划或边界的主张依据</b>。
      六边形网格为游戏化抽象表达（单格约 25 km），地图投影、格网覆盖与界线绘制（含南海诸岛与断续线示意）均为示意画法，与实际地理存在简化与偏差。
      所有数字均标注公开出处（详见<b>年鉴</b>与<b>来源</b>面板），跨年与估算口径已在对应位置说明。
      相关勘误之处，恳请批评指正——欢迎通过 GitHub 提交 Issue 或数据修正建议，我们将持续校订。
    </div>
    <p class="help-foot">每个数字都来自公开数据：打开 <b>年鉴</b> 查看出处。
      地址栏的链接始终可以重新打开当前视图。
      本项目基于 usaciv（MIT）架构，源码随项目目录分发。</p>`;

  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restore && document.contains(restore)) restore.focus();
    restore = null;
  };
  modal.addEventListener("click", (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  });
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    e.preventDefault(); // the only focusable control is the close button
    card.querySelector("[data-close]").focus();
  });

  return {
    open() {
      if (!modal.hidden) return;
      restore = document.activeElement;
      modal.hidden = false;
      card.querySelector("[data-close]").focus();
    },
    close,
    toggle() { modal.hidden ? this.open() : close(); },
    get isOpen() { return !modal.hidden; },
  };
}
