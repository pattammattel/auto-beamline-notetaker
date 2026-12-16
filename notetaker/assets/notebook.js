// Beamline notebook: people edit the generated lines and add notes, pictures and code anywhere:
// between sections, or inside a section right after any line.
// Edits are kept in this browser (localStorage); "Save notebook" downloads a new HTML file with them.
(function () {
  "use strict";
  const main = document.getElementById("notebook");
  const banner = document.getElementById("banner");
  const title = document.querySelector(".toolbar h1");
  const storeKey = "beamline-notebook:" + main.dataset.id;
  const LABELS = { text: "Note", image: "Picture", code: "Code" };
  const MAX_PICTURE_PX = 1600; // phone photos are shrunk to this size (longest side) and stored as JPEG

  // ---------- 1. blocks people add ----------
  function uid() {
    return "u" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  }

  function stamp() {
    return new Date().toLocaleString([], { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
  }

  function blockContent(kind) {
    if (kind === "text") {
      return '<div class="text" contenteditable="true"></div>';
    }
    if (kind === "image") {
      return '<div class="drop">Drop a picture here, paste it (Ctrl+V / ⌘V) or <button data-pick>choose a file</button>' +
        '<div class="hint">Phone photos: AirDrop / email them to this computer, then drop or choose them.</div></div>' +
        '<div class="caption" contenteditable="true"></div>';
    }
    return '<textarea spellcheck="false" placeholder="Code, e.g. a scan command or an analysis snippet"></textarea>';
  }

  // a full-width cell between sections
  function newCell(kind) {
    const cell = document.createElement("section");
    cell.className = "cell user";
    cell.dataset.kind = kind;
    cell.dataset.cell = uid();
    cell.innerHTML = `<div class="label">${LABELS[kind]} · added ${stamp()}</div>` + blockContent(kind);
    return cell;
  }

  // a line inside a section, right after a generated line
  function newLine(kind) {
    const li = document.createElement("li");
    li.className = "item user";
    li.dataset.kind = kind;
    li.dataset.cell = uid();
    li.innerHTML = `<span class="t added" title="added ${stamp()}">${LABELS[kind]}</span>` +
      `<div class="body">${blockContent(kind)}</div>`;
    return li;
  }

  function focusBlock(block, kind) {
    const target = block.querySelector(kind === "image" ? "[data-pick]" : ".text, textarea");
    if (target) target.focus();
    block.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  function insertCell(kind, after) {
    const cell = newCell(kind);
    if (after) after.after(cell); else main.appendChild(cell);
    decorateCell(cell);
    focusBlock(cell, kind);
    saveLocal();
  }

  function insertLine(kind, afterLine) {
    const li = newLine(kind);
    let last = afterLine; // after earlier additions to the same line, so they stay in the order added
    while (last.nextElementSibling && last.nextElementSibling.classList.contains("user")) last = last.nextElementSibling;
    last.after(li);
    decorateLine(li);
    focusBlock(li, kind);
    saveLocal();
  }

  // ---------- 2. controls (class "ctl": removed when saving) ----------
  function button(text, tip, onClick) {
    const b = document.createElement("button");
    b.textContent = text;
    b.title = tip;
    b.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); onClick(); });
    return b;
  }

  function decorateCell(cell) {
    cell.querySelectorAll(":scope > .ctl").forEach((c) => c.remove());
    const tools = document.createElement("div");
    tools.className = "ctl tools";
    if (cell.classList.contains("user")) {
      tools.append(
        button("↑", "Move up", () => { const p = sibling(cell, -1, "cell"); if (p) { p.before(cell); fixInserts(); saveLocal(); } }),
        button("↓", "Move down", () => { const n = sibling(cell, 1, "cell"); if (n) { n.after(cell); fixInserts(); saveLocal(); } }),
        button("✕", "Delete", () => { if (confirm("Delete this " + LABELS[cell.dataset.kind].toLowerCase() + "?")) { removeInsert(cell); cell.remove(); saveLocal(); } }));
      wireBlock(cell);
    } else {
      tools.append(button(cell.classList.contains("hidden-cell") ? "Show" : "Hide", "Hide or show this section", () => {
        cell.classList.toggle("hidden-cell");
        decorateCell(cell);
        saveLocal();
      }));
      cell.querySelectorAll("li.item").forEach(decorateLine);
    }
    cell.prepend(tools);
    addInsertAfter(cell);
  }

  function decorateLine(li) {
    li.querySelectorAll(":scope > .ctl").forEach((c) => c.remove());
    const tools = document.createElement("span");
    tools.className = "ctl line-tools";
    if (li.classList.contains("user")) {
      tools.append(button("✕", "Delete", () => { if (confirm("Delete this " + LABELS[li.dataset.kind].toLowerCase() + "?")) { li.remove(); saveLocal(); } }));
      wireBlock(li);
    } else {
      if (isEditable(li)) tools.append(button("✎ Edit", "Edit this line (the original is kept)", () => startEdit(li)));
      for (const kind of ["text", "image", "code"]) {
        tools.append(button("+ " + LABELS[kind], `Add a ${LABELS[kind].toLowerCase()} right after this line`, () => insertLine(kind, li)));
      }
    }
    li.append(tools);
  }

  function addInsertAfter(cell) {
    removeInsert(cell);
    const bar = document.createElement("div");
    bar.className = "ctl insert";
    for (const kind of ["text", "image", "code"]) {
      bar.append(button("+ " + LABELS[kind], `Add a ${LABELS[kind].toLowerCase()} between sections`, () => insertCell(kind, bar)));
    }
    cell.after(bar);
  }

  function removeInsert(cell) {
    const next = cell.nextElementSibling;
    if (next && next.classList.contains("insert")) next.remove();
  }

  function fixInserts() {
    main.querySelectorAll(":scope > .ctl.insert").forEach((b) => b.remove());
    main.querySelectorAll(":scope > .cell").forEach(addInsertAfter);
  }

  function sibling(node, step, cls) {
    let s = step < 0 ? node.previousElementSibling : node.nextElementSibling;
    while (s && !s.classList.contains(cls)) s = step < 0 ? s.previousElementSibling : s.nextElementSibling;
    return s;
  }

  // ---------- 3. editing generated lines ----------
  function isEditable(li) {
    return !li.classList.contains("positions") && !li.classList.contains("image") && !li.classList.contains("code");
  }

  function editableBody(li) {
    // for errors only the first line is edited, not the fold-out report
    return li.querySelector(":scope > .body");
  }

  function startEdit(li) {
    const body = editableBody(li);
    if (!li.dataset.original) li.dataset.original = body.innerHTML;
    li.classList.add("editing");
    body.contentEditable = "true";
    body.focus();
    const range = document.createRange();
    range.selectNodeContents(body);
    range.collapse(false);
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
    body.addEventListener("blur", () => finishEdit(li), { once: true });
    body.addEventListener("keydown", function onKey(e) {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); body.blur(); }
      if (e.key === "Escape") { body.innerHTML = li.dataset.original; body.blur(); }
      if (!li.classList.contains("editing")) body.removeEventListener("keydown", onKey);
    });
  }

  function finishEdit(li) {
    const body = editableBody(li);
    body.removeAttribute("contenteditable");
    li.classList.remove("editing");
    const changed = body.innerHTML !== li.dataset.original;
    li.classList.toggle("edited", changed);
    if (changed) {
      const original = document.createElement("div");
      original.innerHTML = li.dataset.original;
      li.title = "Original: " + original.textContent.trim();
    } else {
      li.removeAttribute("title");
      delete li.dataset.original;
    }
    saveLocal();
  }

  // ---------- 4. pictures: choose, drop, paste (phone photos shrunk) ----------
  function readImage(file, done) {
    if (!file || !(file.type.startsWith("image/") || /\.(heic|heif)$/i.test(file.name))) return;
    const reader = new FileReader();
    reader.onload = () => {
      const img = new Image();
      img.onload = () => {
        const scale = Math.min(1, MAX_PICTURE_PX / Math.max(img.width, img.height));
        if (scale === 1 && file.size < 1.5e6) { done(reader.result); return; }
        const canvas = document.createElement("canvas");
        canvas.width = Math.round(img.width * scale);
        canvas.height = Math.round(img.height * scale);
        canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
        done(canvas.toDataURL("image/jpeg", 0.85));
      };
      img.onerror = () => alert("This browser cannot show this picture (" + file.name + "). " +
        "For iPhone HEIC photos use Safari, or send them as JPEG ('Most Compatible').");
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  }

  function setPicture(block, dataUrl) {
    let img = block.querySelector("img.picture");
    if (!img) {
      img = document.createElement("img");
      img.className = "picture";
      block.querySelector(".drop").replaceWith(img);
    }
    img.src = dataUrl;
    saveLocal();
  }

  function imageFrom(list) {
    return [...(list || [])].find((f) => f.type.startsWith("image/") || /\.(heic|heif)$/i.test(f.name));
  }

  function wireBlock(block) {
    if (block.dataset.wired) return;
    block.dataset.wired = "1";
    const kind = block.dataset.kind;
    if (kind === "image") {
      block.addEventListener("click", (e) => {
        if (!e.target.matches("[data-pick]")) return;
        const input = document.createElement("input");
        input.type = "file";
        input.accept = "image/*,.heic,.heif";
        input.onchange = () => readImage(input.files[0], (url) => setPicture(block, url));
        input.click();
      });
      block.addEventListener("dragover", (e) => { e.preventDefault(); const d = block.querySelector(".drop"); if (d) d.classList.add("over"); });
      block.addEventListener("dragleave", () => { const d = block.querySelector(".drop"); if (d) d.classList.remove("over"); });
      block.addEventListener("drop", (e) => { e.preventDefault(); readImage(imageFrom(e.dataTransfer.files), (url) => setPicture(block, url)); });
      block.addEventListener("paste", (e) => {
        const file = imageFrom(e.clipboardData.files);
        if (file) { e.preventDefault(); readImage(file, (url) => setPicture(block, url)); }
      });
      block.tabIndex = 0;
    }
    if (kind === "text") {
      block.querySelector(".text").addEventListener("paste", (e) => {
        const file = imageFrom(e.clipboardData.files);
        if (!file) return;
        e.preventDefault();
        readImage(file, (url) => { document.execCommand("insertHTML", false, `<img src="${url}">`); saveLocal(); });
      });
    }
    if (kind === "code") {
      const area = block.querySelector("textarea");
      const fit = () => { area.style.height = "auto"; area.style.height = (area.scrollHeight + 2) + "px"; };
      area.addEventListener("input", () => { area.textContent = area.value; fit(); saveLocal(); });
      requestAnimationFrame(fit);
    }
  }

  // ---------- 5. keep edits: this browser, and "Save notebook" ----------
  function cleanCopy(node) {
    const copy = node.cloneNode(true);
    copy.querySelectorAll(".ctl, #notes-stamp").forEach((c) => c.remove());
    copy.querySelectorAll("[data-wired]").forEach((c) => c.removeAttribute("data-wired"));
    copy.querySelectorAll("[contenteditable]").forEach((c) => {
      if (!c.matches(".text, .caption, .toolbar h1")) c.removeAttribute("contenteditable");
    });
    copy.querySelectorAll(".drop.over").forEach((c) => c.classList.remove("over"));
    const areas = node.querySelectorAll("textarea");
    copy.querySelectorAll("textarea").forEach((a, i) => { a.textContent = areas[i].value; });
    return copy;
  }

  function anchorOf(node) {
    // what an added block follows: a generated line, an added line, or a section
    const prev = node.matches("li") ? node.previousElementSibling : sibling(node, -1, "cell");
    if (!prev) return null;
    return prev.dataset.item ? { item: prev.dataset.item } : { cell: prev.dataset.cell };
  }

  let saveTimer = null;
  function saveLocal(now) {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(writeLocal, now === true ? 0 : 400);
  }

  function writeLocal() {
    saveTimer = null;
    {
      const state = { added: [], edits: {}, hidden: [], title: title.textContent };
      main.querySelectorAll(".cell.user, li.item.user").forEach((block) => {
        state.added.push({ id: block.dataset.cell, after: anchorOf(block), html: cleanCopy(block).outerHTML });
      });
      main.querySelectorAll("li.item.edited").forEach((li) => {
        state.edits[li.dataset.item] = { html: editableBody(li).innerHTML, original: li.dataset.original };
      });
      main.querySelectorAll(".cell.hidden-cell").forEach((c) => state.hidden.push(c.dataset.cell));
      try {
        localStorage.setItem(storeKey, JSON.stringify(state));
      } catch (err) {
        showBanner("Too much to keep in this browser (large pictures?). Use <b>Save notebook</b> to keep your edits.");
      }
    }
  }

  // ---------- 5b. newest notes: "Update now" and "Live" (reload what the GUI wrote) ----------
  const viewKey = "beamline-notebook-view:" + main.dataset.id;
  const LIVE_MS = 4000;
  let liveTimer = null;

  function busyEditing() {
    const a = document.activeElement;
    return (a && (a.isContentEditable || a.matches("textarea, input"))) || main.querySelector("li.editing");
  }

  function reloadNewest() {
    if (saveTimer) { clearTimeout(saveTimer); writeLocal(); } // keep the latest edits
    const open = [...main.querySelectorAll("details")].map((d, i) => (d.open ? i : -1)).filter((i) => i >= 0);
    sessionStorage.setItem(viewKey, JSON.stringify({ y: window.scrollY, open, live: !!liveTimer,
      big: document.body.classList.contains("big-images") }));
    location.reload();
  }

  // the notetaker writes <this file>.stamp.js with the time of the newest notes; a <script> tag can read a
  // file next to the page (fetch cannot, for pages opened from disk)
  function checkStamp() {
    const old = document.getElementById("notes-stamp");
    if (old) old.remove();
    const tag = document.createElement("script");
    tag.id = "notes-stamp";
    tag.src = decodeURIComponent(location.pathname.split("/").pop()) + ".stamp.js?t=" + Date.now();
    tag.onload = () => {
      const stamp = window.notesStamp;
      // reload once per new stamp (never loop if the page and the stamp file disagree)
      if (stamp && stamp !== main.dataset.made && stamp !== sessionStorage.getItem(viewKey + ":tried") &&
          !busyEditing()) {
        sessionStorage.setItem(viewKey + ":tried", stamp);
        reloadNewest();
      }
    };
    document.head.appendChild(tag);
  }

  function setLive(on) {
    clearInterval(liveTimer);
    liveTimer = on ? setInterval(checkStamp, LIVE_MS) : null;
    const b = document.querySelector('button[data-action="live"]');
    if (b) { b.textContent = on ? "Live: on (4 s)" : "Live: off"; b.classList.toggle("live-on", on); }
  }

  function restoreView() {
    let view;
    try { view = JSON.parse(sessionStorage.getItem(viewKey) || "null"); } catch (err) { view = null; }
    sessionStorage.removeItem(viewKey);
    if (!view) return;
    const details = main.querySelectorAll("details");
    view.open.forEach((i) => { if (details[i]) details[i].open = true; });
    if (view.big) {
      document.body.classList.add("big-images");
      const b = document.querySelector('button[data-action="images"]');
      if (b) b.textContent = "Shrink images";
    }
    window.scrollTo(0, view.y);
    if (view.live) setLive(true);
  }

  function find(anchor) {
    if (!anchor) return null;
    return anchor.item ? main.querySelector(`[data-item="${anchor.item}"]`) : main.querySelector(`[data-cell="${anchor.cell}"]`);
  }

  function restoreLocal() {
    let state;
    try { state = JSON.parse(localStorage.getItem(storeKey) || "null"); } catch (err) { state = null; }
    if (!state) return;
    let restored = 0;
    for (const entry of state.added || []) {
      if (main.querySelector(`[data-cell="${entry.id}"]`)) continue; // already in this file
      const holder = document.createElement(entry.html.startsWith("<li") ? "ul" : "div");
      holder.innerHTML = entry.html;
      const block = holder.firstElementChild;
      const after = find(entry.after);
      if (after) after.after(block);
      else if (block.matches("section")) main.appendChild(block);
      else continue;
      restored += 1;
    }
    for (const [id, edit] of Object.entries(state.edits || {})) {
      const li = main.querySelector(`[data-item="${id}"]`);
      if (!li || li.classList.contains("edited")) continue;
      li.dataset.original = edit.original;
      editableBody(li).innerHTML = edit.html;
      li.classList.add("edited");
      const original = document.createElement("div");
      original.innerHTML = edit.original;
      li.title = "Original: " + original.textContent.trim();
      restored += 1;
    }
    for (const id of state.hidden || []) {
      const cell = main.querySelector(`[data-cell="${id}"]`);
      if (cell) cell.classList.add("hidden-cell");
    }
    if (state.title) title.textContent = state.title;
    if (restored) {
      showBanner(`${restored} of your earlier additions and edits were restored from this browser. ` +
        '<button data-action="forget">Discard them</button>');
    }
  }

  function showBanner(html) {
    banner.innerHTML = html;
    banner.hidden = false;
  }

  function saveFile() {
    const page = cleanCopy(document.documentElement);
    const b = page.querySelector("#banner");
    b.hidden = true;
    b.innerHTML = "";
    const live = page.querySelector('button[data-action="live"]');
    if (live) { live.textContent = "Live: off"; live.classList.remove("live-on"); }
    const blob = new Blob(["<!DOCTYPE html>\n" + page.outerHTML], { type: "text/html" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = (title.textContent.trim().replace(/[^\w\-]+/g, "_") || "beamline_notes") + ".html";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }

  // ---------- 6. buttons and start ----------
  document.addEventListener("click", (e) => {
    const t = e.target;
    if (t.dataset.add) insertCell(t.dataset.add, null);
    if (t.dataset.action === "save") saveFile();
    if (t.dataset.action === "reload") reloadNewest();  // always: shows the newest notes the GUI wrote
    if (t.dataset.action === "live") setLive(!liveTimer);
    if (t.dataset.action === "print") window.print();
    if (t.dataset.action === "expand") document.querySelectorAll("main details").forEach((d) => { d.open = true; });
    if (t.dataset.action === "collapse") document.querySelectorAll("main details").forEach((d) => { d.open = false; });
    if (t.dataset.action === "images") {
      const big = document.body.classList.toggle("big-images");
      t.textContent = big ? "Shrink images" : "Enlarge all images";
    }
    if (t.dataset.action === "forget" && confirm("Remove your restored additions and edits from this page and this browser?")) {
      localStorage.removeItem(storeKey);
      location.reload();
    }
    if (t.matches("figure.shot img, img.picture")) t.classList.toggle("zoomed");
  });
  main.addEventListener("dblclick", (e) => {
    const li = e.target.closest("li.item");
    if (li && !li.classList.contains("user") && isEditable(li) && !li.classList.contains("editing")) startEdit(li);
  });
  main.addEventListener("input", saveLocal);
  title.addEventListener("input", saveLocal);

  restoreLocal();
  main.querySelectorAll(":scope > .cell").forEach(decorateCell);
  restoreView();
})();
