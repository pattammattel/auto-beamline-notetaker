// PV settings tab: make and change the PV list of the report (the config JSON), keep several named settings
// (one per project) in this browser, and import / export them as .json files for `pixi run report --config`.
(function () {
  var KEY = "pvreport.settings", PLACEHOLDER = "ADD-PV-NAME-HERE";
  var pageConfig = clean(JSON.parse(document.getElementById("report-config").textContent));
  var box = document.getElementById("settings-editor");
  var store = readStore(), current = pageConfig.name, lastStatus = "";
  var APP = document.body.classList.contains("app");  // the app page (pixi run report-app), not a saved report
  var ORIGIN = APP ? "the standard settings" : "this report's settings";

  // 1. keeping settings in this browser
  function readStore() {
    try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; }
  }

  function keep(message) {
    try {
      localStorage.setItem(KEY, JSON.stringify(store));
      status(message || "Kept in this browser at " + new Date().toLocaleTimeString() + ". Use Export to make the .json file.");
    } catch (e) {
      status("This browser does not keep settings for local pages - use Export to save them.");
    }
  }

  function status(text) {
    lastStatus = text;
    var line = box.querySelector(".set-status");
    if (line) { line.textContent = text; }
  }

  function clean(cfg) {
    cfg = JSON.parse(JSON.stringify(cfg || {}));
    cfg.name = String(cfg.name || "My settings").trim();
    cfg.groups = Array.isArray(cfg.groups) ? cfg.groups : [];
    cfg.groups.forEach(function (g) {
      g.title = g.title || "";
      g.pvs = Array.isArray(g.pvs) ? g.pvs : [];
      g.pvs.forEach(function (p) {
        p.label = p.label || "";
        p.pv = (p.pv || "").trim();
        if (p.pv.toUpperCase() === PLACEHOLDER) { p.pv = ""; }
      });
    });
    return cfg;
  }

  function uniqueName(name) {
    var n = 2, out = name;
    while (store[out]) { out = name + " " + n; n += 1; }
    return out;
  }

  if (!store[current]) { store[current] = pageConfig; }

  // 2. the .json file: one PV per line, like pvreport/config.json; missing names written as the placeholder
  function line(obj) {
    return "{" + Object.keys(obj).map(function (k) { return JSON.stringify(k) + ": " + JSON.stringify(obj[k]); }).join(", ") + "}";
  }

  function toText(cfg) {
    var out = ["{"];
    Object.keys(cfg).forEach(function (k) {
      if (k !== "groups") { out.push("  " + JSON.stringify(k) + ": " + JSON.stringify(cfg[k]) + ","); }
    });
    out.push('  "groups": [');
    cfg.groups.forEach(function (g, gi) {
      out.push("    {");
      Object.keys(g).forEach(function (k) {
        if (k !== "pvs") { out.push("      " + JSON.stringify(k) + ": " + JSON.stringify(g[k]) + ","); }
      });
      out.push('      "pvs": [');
      g.pvs.forEach(function (p, pi) {
        var q = JSON.parse(JSON.stringify(p));
        if (!q.pv) { q.pv = PLACEHOLDER; }
        out.push("        " + line(q) + (pi < g.pvs.length - 1 ? "," : ""));
      });
      out.push("      ]", "    }" + (gi < cfg.groups.length - 1 ? "," : ""));
    });
    out.push("  ]", "}");
    return out.join("\n") + "\n";
  }

  function fileName(name) {
    return (name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "") || "pv_settings") + ".json";
  }

  function download(text, name) {
    var link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text], {type: "application/json"}));
    link.download = name;
    document.body.appendChild(link);
    link.click();
    link.remove();
  }

  // 3. small helpers to build the form
  function el(tag, attrs, kids) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "text") { node.textContent = attrs[k]; } else if (k === "on") {
        Object.keys(attrs.on).forEach(function (ev) { node.addEventListener(ev, attrs.on[ev]); });
      } else { node.setAttribute(k, attrs[k]); }
    });
    (kids || []).forEach(function (kid) { if (kid) { node.appendChild(kid); } });
    return node;
  }

  function button(text, title, action) {
    return el("button", {type: "button", text: text, title: title, on: {click: action}});
  }

  function textInput(value, placeholder, onInput, cls) {
    return el("input", {type: "text", value: value === undefined ? "" : value, placeholder: placeholder || "",
      "class": cls || "", on: {input: function (ev) { onInput(ev.target.value); keep(); }}});
  }

  function check(value, title, onChange) {
    var box2 = el("input", {type: "checkbox", title: title, on: {change: function (ev) { onChange(ev.target.checked); keep(); }}});
    box2.checked = !!value;
    return box2;
  }

  function move(list, i, step) {
    var j = i + step;
    if (j < 0 || j >= list.length) { return; }
    var item = list.splice(i, 1)[0];
    list.splice(j, 0, item);
    keep();
    render();
  }

  // 4. buttons at the top
  function newSettings() {
    var name = prompt("Name for the new settings (e.g. \"Cryocooler only\" or \"Proposal 312345\"):", "");
    if (!name || !name.trim()) { return; }
    var base = store[current];
    name = uniqueName(name.trim());
    store[name] = {name: name, title: base.title, archiver_url: base.archiver_url, timezone: base.timezone, report_folder: base.report_folder,
      default_days: base.default_days, plot_points: base.plot_points,
      groups: [{title: "New page", pvs: [{label: "", pv: "", unit: ""}]}]};
    current = name;
    keep("New settings \"" + name + "\" made.");
    render();
  }

  function duplicate() {
    var name = uniqueName(current + " copy"), copy = JSON.parse(JSON.stringify(store[current]));
    copy.name = name;
    store[name] = copy;
    current = name;
    keep("Copied to \"" + name + "\" - change the name below.");
    render();
  }

  function remove() {
    if (!confirm("Delete the settings \"" + current + "\" from this browser? (Exported .json files are not touched.)")) { return; }
    delete store[current];
    if (!Object.keys(store).length) { store[pageConfig.name] = clean(pageConfig); }
    current = store[pageConfig.name] ? pageConfig.name : Object.keys(store)[0];
    keep("Deleted.");
    render();
  }

  function reloadFromPage() {
    if (!confirm("Replace \"" + pageConfig.name + "\" in this browser with " + ORIGIN + "?")) { return; }
    store[pageConfig.name] = clean(pageConfig);
    current = pageConfig.name;
    keep("Took " + ORIGIN + " again.");
    render();
  }

  function importFile(ev) {
    var file = ev.target.files[0];
    if (!file) { return; }
    var reader = new FileReader();
    reader.onload = function () {
      var cfg;
      try { cfg = JSON.parse(reader.result); } catch (e) {
        alert("\"" + file.name + "\" is not a settings file (JSON error: " + e.message + ").");
        return;
      }
      if (!cfg || !Array.isArray(cfg.groups)) {
        alert("\"" + file.name + "\" has no \"groups\" list, so it is not a PV report settings file.");
        return;
      }
      cfg.name = cfg.name || file.name.replace(/\.json$/i, "");
      cfg = clean(cfg);
      if (store[cfg.name] && JSON.stringify(store[cfg.name]) !== JSON.stringify(cfg)) { cfg.name = uniqueName(cfg.name); }
      store[cfg.name] = cfg;
      current = cfg.name;
      keep("Imported \"" + file.name + "\" as \"" + cfg.name + "\".");
      render();
    };
    reader.readAsText(file);
  }

  function rename(ev) {
    var name = ev.target.value.trim();
    if (name === current) { return; }
    if (!name || store[name]) {
      ev.target.value = current;
      status(name ? "\"" + name + "\" is already used - choose another name." : "The name cannot be empty.");
      return;
    }
    store[name] = store[current];
    store[name].name = name;
    delete store[current];
    current = name;
    keep("Renamed to \"" + name + "\".");
    render();
  }

  // 5. the form
  function render() {
    var cfg = store[current], focusId = document.activeElement && document.activeElement.id;
    box.innerHTML = "";

    var picker = el("select", {id: "set-picker", on: {change: function (ev) { current = ev.target.value; status("Showing \"" + current + "\"."); render(); }}});
    Object.keys(store).sort().forEach(function (name) {
      var opt = el("option", {value: name, text: name + (name === pageConfig.name ? (APP ? "  (standard)" : "  (this report)") : "")});
      opt.selected = name === current;
      picker.appendChild(opt);
    });
    var fileIn = el("input", {type: "file", accept: ".json,application/json", hidden: "", on: {change: importFile}});
    box.appendChild(el("section", {"class": "page set-top"}, [
      el("header", {}, [el("h2", {text: "PV settings"}),
        el("span", {"class": "period", text: "which PVs are in the report"})]),
      el("div", {"class": "set-row"}, [el("label", {text: "Settings: ", "for": "set-picker"}), picker,
        button("New", "start new settings (e.g. for another project)", newSettings),
        button("Copy", "copy these settings under a new name", duplicate),
        button("Delete", "delete these settings from this browser", remove),
        button("Import…", "read a .json settings file", function () { fileIn.click(); }), fileIn,
        button("Export", "save these settings as a .json file", function () {
          download(toText(store[current]), fileName(current));
          status("Saved " + fileName(current) + " to your Downloads folder.");
        }),
        button(APP ? "Back to standard settings" : "Use this report's settings",
          "undo your changes to \"" + pageConfig.name + "\": take " + ORIGIN + " again", reloadFromPage)]),
      el("p", {"class": "set-status", text: lastStatus}),
      general(cfg), howTo(cfg)]));

    cfg.groups.forEach(function (g, gi) { box.appendChild(groupCard(cfg, g, gi)); });
    box.appendChild(el("p", {}, [button("+ Add page", "add a page (a group of PVs)", function () {
      cfg.groups.push({title: "New page", pvs: [{label: "", pv: "", unit: ""}]});
      keep();
      render();
    })]));
    if (focusId && document.getElementById(focusId)) { document.getElementById(focusId).focus(); }
  }

  function general(cfg) {
    var nameIn = el("input", {type: "text", id: "set-name", value: cfg.name, on: {change: rename}});
    function field(label, key, placeholder, number) {
      return el("label", {"class": "set-field"}, [el("span", {text: label}),
        textInput(cfg[key], placeholder, function (v) {
          if (number) { var n = parseFloat(v); if (isFinite(n)) { cfg[key] = n; } else { delete cfg[key]; } } else { cfg[key] = v; }
          var old = box.querySelector(".set-howto");
          if (old) { old.replaceWith(howTo(cfg)); }
        })]);
    }
    return el("div", {"class": "set-general"}, [
      el("label", {"class": "set-field"}, [el("span", {text: "Name"}), nameIn]),
      field("Report title", "title", "HXN beamline report"),
      field("Archiver address", "archiver_url", "pbraw://epics-services-hxn.nsls2.bnl.local:10368/retrieval"),
      field("Time zone", "timezone", "US/Eastern"),
      field("Days (when no dates given)", "default_days", "14", true),
      field(APP ? "Report save folder (empty = the folder where report-app was started)"
        : "Report save folder (empty = the folder you run the command in)", "report_folder",
        "e.g. /nsls2/data/hxn/shared/reports or ~/pv_reports")]);
  }

  function howTo(cfg) {
    var pvs = 0, missing = 0;
    cfg.groups.forEach(function (g) { g.pvs.forEach(function (p) { pvs += 1; if (!p.pv) { missing += 1; } }); });
    var counts = cfg.groups.length + " pages, " + pvs + " PVs" + (missing ? ", " + missing + " PV names still missing (left out)" : "") + ".";
    if (APP) {
      return el("div", {"class": "set-howto"}, [el("p", {text: counts}),
        el("p", {text: "When you are happy: choose the dates at the top and click Make report. The report is saved in " +
          (cfg.report_folder ? cfg.report_folder : "the folder where report-app was started") + "."}),
        el("p", {text: "For automatic runs (no browser): Export, then run"}),
        el("code", {text: "pixi run report --config " + fileName(cfg.name)})]);
    }
    return el("div", {"class": "set-howto"}, [
      el("p", {text: cfg.groups.length + " pages, " + pvs + " PVs" + (missing ? ", " + missing + " PV names still missing" : "") + "."}),
      el("p", {text: "To use these settings: Export, put " + fileName(cfg.name) +
        " in the auto-beamline-notetaker folder, then run" +
        (cfg.report_folder ? " (the report is saved in " + cfg.report_folder + "):" : ":")}),
      el("code", {text: "pixi run report --config " + fileName(cfg.name) + " --since 2026-12-01 --until 2026-12-15"})]);
  }

  function groupCard(cfg, g, gi) {
    var rows = el("tbody");
    g.pvs.forEach(function (p, pi) { rows.appendChild(pvRow(g, p, pi)); });
    return el("section", {"class": "page set-group"}, [
      el("div", {"class": "set-row"}, [el("b", {text: "Page " + (gi + 1) + ": "}),
        textInput(g.title, "page title, e.g. Cryocooler", function (v) { g.title = v; }, "set-title"),
        button("↑", "move page up", function () { move(cfg.groups, gi, -1); }),
        button("↓", "move page down", function () { move(cfg.groups, gi, 1); }),
        button("✕", "delete this page", function () {
          if (confirm("Delete the page \"" + g.title + "\" and its " + g.pvs.length + " PVs?")) { cfg.groups.splice(gi, 1); keep(); render(); }
        })]),
      el("table", {"class": "set-pvs"}, [el("thead", {}, [el("tr", {}, [
        "Label (on the chart)", "PV name (archiver)", "Unit", "Change per day", "Log scale",
        "Reference lines", "Name checked", ""].map(function (h) {
          return el("th", {text: h});
        }))]), rows]),
      el("p", {}, [button("+ Add PV", "add a PV to this page", function () {
        g.pvs.push({label: "", pv: "", unit: ""});
        keep();
        render();
      })])]);
  }

  function pvRow(g, p, pi) {
    var pvIn = textInput(p.pv, PLACEHOLDER, function (v) {
      p.pv = v.trim();
      pvIn.classList.toggle("warn", /\s/.test(v.trim()));
    }, "set-pv" + (/\s/.test(p.pv) ? " warn" : ""));
    pvIn.title = "PV names have no spaces, e.g. SR:C03-BI{DCCT:1}I:Real-I";
    return el("tr", {}, [
      el("td", {}, [textInput(p.label, "e.g. Beam current", function (v) { p.label = v; }, "set-label")]),
      el("td", {}, [pvIn]),
      el("td", {}, [textInput(p.unit, "unit", function (v) { p.unit = v; }, "set-unit")]),
      el("td", {"class": "c"}, [check(p.rate, "show the change per day (LN2 level, leak rate)", function (v) { if (v) { p.rate = true; } else { delete p.rate; } })]),
      el("td", {"class": "c"}, [check(p.log, "log scale (vacuum)", function (v) { if (v) { p.log = true; } else { delete p.log; } })]),
      el("td", {}, [textInput((p.lines || []).join(", "), "e.g. 0.3, 5", function (v) {
        var nums = v.split(/[,\s]+/).map(parseFloat).filter(isFinite);
        if (nums.length) { p.lines = nums; } else { delete p.lines; }
      }, "set-lines")]),
      el("td", {"class": "c"}, [check(p.confirmed, "the PV name is checked (removes the 'name not confirmed' note)", function (v) { p.confirmed = v; })]),
      el("td", {"class": "set-move"}, [
        button("↑", "move up", function () { move(g.pvs, pi, -1); }),
        button("↓", "move down", function () { move(g.pvs, pi, 1); }),
        button("✕", "delete this PV", function () { g.pvs.splice(pi, 1); keep(); render(); })])]);
  }

  window.pvSettings = {current: function () { return JSON.parse(JSON.stringify(store[current])); }};
  var changed = JSON.stringify(store[current]) !== JSON.stringify(pageConfig);
  keep();
  render();
  status(changed ? "Showing your changed \"" + current + "\" kept in this browser. \"Use this report's settings\" undoes the changes."
    : "Settings \"" + current + "\"" + (APP ? "" : " from this report") + ". Changes are kept in this browser; Export makes the .json file.");
})();
