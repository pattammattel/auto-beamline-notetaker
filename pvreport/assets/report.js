// PV report page: value read-out under the mouse, Print / PDF, and Save page (keeps the notes).
(function () {
  var hover = JSON.parse(document.getElementById("hover-data").textContent);
  var changed = false;

  function pad(n) { return (n < 10 ? "0" : "") + n; }

  function timeText(t0, seconds) {
    var t = new Date(new Date(t0).getTime() + seconds * 1000);
    return t.getFullYear() + "-" + pad(t.getMonth() + 1) + "-" + pad(t.getDate()) + " " +
      pad(t.getHours()) + ":" + pad(t.getMinutes());
  }

  function valueText(v) {
    if (v !== 0 && (Math.abs(v) >= 1e5 || Math.abs(v) < 1e-3)) { return v.toPrecision(3); }
    return String(Number(v.toPrecision(4)));
  }

  // value that held at time s: the last point at or before s
  function valueAt(strip, s) {
    var lo = 0, hi = strip.s.length - 1;
    if (s < strip.s[0]) { return null; }
    while (lo < hi) {
      var mid = (lo + hi + 1) >> 1;
      if (strip.s[mid] <= s) { lo = mid; } else { hi = mid - 1; }
    }
    return strip.log ? Math.pow(10, strip.v[lo]) : strip.v[lo];
  }

  // 1. read-out under the mouse
  document.querySelectorAll("svg.chart").forEach(function (svg) {
    var data = hover[svg.id], box = svg.parentNode, readout = box.querySelector(".readout");
    var cursor = svg.querySelector(".cursor"), width = svg.viewBox.baseVal.width;
    svg.addEventListener("mousemove", function (ev) {
      var rect = svg.getBoundingClientRect(), x = (ev.clientX - rect.left) / rect.width * width;
      if (x < data.x0 || x > data.x1) { readout.hidden = true; cursor.setAttribute("visibility", "hidden"); return; }
      var s = (x - data.x0) / (data.x1 - data.x0) * data.span;
      var lines = ["<b>" + timeText(data.t0, s) + "</b>"];
      data.strips.forEach(function (strip) {
        if (!strip) { return; }
        var v = valueAt(strip, s);
        lines.push('<span style="color:' + strip.color + '">\u25CF</span> ' + strip.label + ": " +
          (v === null ? "-" : valueText(v) + (strip.unit ? " " + strip.unit : "")));
      });
      readout.innerHTML = lines.join("<br>");
      readout.hidden = false;
      cursor.setAttribute("x1", x); cursor.setAttribute("x2", x); cursor.setAttribute("visibility", "visible");
      var px = ev.clientX - box.getBoundingClientRect().left, py = ev.clientY - box.getBoundingClientRect().top;
      readout.style.left = (px + 14 + readout.offsetWidth > box.clientWidth ? px - 14 - readout.offsetWidth : px + 14) + "px";
      readout.style.top = Math.max(0, py - readout.offsetHeight / 2) + "px";
    });
    svg.addEventListener("mouseleave", function () { readout.hidden = true; cursor.setAttribute("visibility", "hidden"); });
  });

  // 2. notes
  document.querySelectorAll(".notes").forEach(function (box) {
    box.addEventListener("input", function () {
      changed = true;
      document.querySelector(".toolbar .saved").hidden = false;
      if (!box.textContent.trim()) { box.innerHTML = ""; }  // shows the hint again
    });
  });
  window.addEventListener("beforeunload", function (ev) {
    if (changed) { ev.preventDefault(); ev.returnValue = ""; }
  });

  // 3. buttons
  function save() {
    var copy = document.documentElement.cloneNode(true);
    copy.querySelectorAll(".readout").forEach(function (r) { r.hidden = true; r.innerHTML = ""; });
    copy.querySelectorAll(".chart .cursor").forEach(function (c) { c.setAttribute("visibility", "hidden"); });
    copy.querySelector(".toolbar .saved").hidden = true;
    copy.querySelector("#settings-editor").innerHTML = "";  // the settings tab is built again when the copy opens
    var blob = new Blob(["<!DOCTYPE html>\n" + copy.outerHTML], {type: "text/html"});
    var name = (document.body.getAttribute("data-file") || decodeURIComponent(location.pathname.split("/").pop()) ||
      "pv_report.html").replace(/(_notes)?\.html?$/i, "");
    var link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = name + "_notes.html";
    document.body.appendChild(link);
    link.click();
    link.remove();
    changed = false;
    document.querySelector(".toolbar .saved").hidden = true;
  }
  function showTab(name) {
    document.getElementById("report").hidden = name !== "report";
    document.getElementById("settings").hidden = name !== "settings";
    document.querySelectorAll(".toolbar .tab").forEach(function (b) {
      b.classList.toggle("active", b.getAttribute("data-tab") === name);
    });
    window.scrollTo(0, 0);
  }
  document.querySelector(".toolbar").addEventListener("click", function (ev) {
    var action = ev.target.getAttribute("data-action"), tab = ev.target.getAttribute("data-tab");
    if (tab) { showTab(tab); }
    if (action === "print") { showTab("report"); window.print(); }
    if (action === "save") { save(); }
  });
  if (location.hash === "#settings") { showTab("settings"); }  // link straight to the PV settings tab
  if (window.self !== window.top) {  // shown inside the app page: the app has its own settings tab
    document.querySelectorAll(".toolbar .tab").forEach(function (b) { b.hidden = true; });
  }
})();
