// PV report app page: tabs, "Make report" (sends the settings to report-app on this computer), progress, report tab.
(function () {
  var make = document.getElementById("make"), source = document.getElementById("source");
  var csv = document.getElementById("csv"), bar = document.getElementById("progress");
  var reportTab = document.querySelector('.toolbar .tab[data-tab="report"]');
  var lastCount = -1;

  function showTab(name) {
    document.getElementById("settings").hidden = name !== "settings";
    document.getElementById("report").hidden = name !== "report";
    document.querySelectorAll(".toolbar .tab").forEach(function (b) {
      b.classList.toggle("active", b.getAttribute("data-tab") === name);
    });
    window.scrollTo(0, 0);
  }

  document.querySelectorAll(".toolbar .tab").forEach(function (b) {
    b.addEventListener("click", function () { if (!b.disabled) { showTab(b.getAttribute("data-tab")); } });
  });

  source.addEventListener("change", function () {
    csv.hidden = source.value !== "csv";
    document.getElementById("savecsv").parentNode.hidden = source.value !== "archiver";
    if (!csv.hidden) { csv.focus(); }
  });

  function progress(text, done, total) {
    bar.hidden = false;
    bar.querySelector("span").textContent = text;
    bar.querySelector(".bar-in").style.width = (total ? Math.round(100 * done / total) : 5) + "%";
  }

  function finished(state) {
    make.disabled = false;
    if (state.error) {
      progress("Problem: " + state.error, 0, 0);
      bar.classList.add("error");
      return;
    }
    bar.hidden = true;
    reportTab.disabled = false;
    reportTab.title = "";
    var info = document.getElementById("report-info");
    info.textContent = (state.note ? state.note + " " : "") + "Saved as " + state.path +
      " - Print / PDF and Save page are at the top of the report. Click 1. PV settings to change the PVs and make it again.";
    info.classList.toggle("error", !!state.note);
    document.getElementById("report-frame").src = "/report?n=" + state.count;
    lastCount = state.count;
    showTab("report");
  }

  function poll() {
    fetch("/status").then(function (r) { return r.json(); }).then(function (state) {
      if (state.running) {
        progress(state.total ? "Reading the archiver: " + state.done + " of " + state.total + " PVs - " + state.text
          : "Making the report ...", state.done, state.total);
        setTimeout(poll, 700);
      } else if (state.error || state.count !== lastCount) {
        finished(state);
      } else {
        setTimeout(poll, 700);
      }
    }).catch(function () {
      make.disabled = false;
      progress("report-app is not running any more - start it again in the Terminal: pixi run report-app", 0, 0);
      bar.classList.add("error");
    });
  }

  make.addEventListener("click", function () {
    var settings = window.pvSettings.current();
    var request = {settings: settings, from: document.getElementById("from").value, to: document.getElementById("to").value,
      source: source.value, csv: csv.value, savecsv: document.getElementById("savecsv").checked};
    if (!request.from || !request.to) { alert("Choose the From and To dates first."); return; }
    make.disabled = true;
    bar.classList.remove("error");
    progress("Starting ...", 0, 0);
    fetch("/make", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(request)})
      .then(function (r) { return r.json(); })
      .then(function (answer) {
        if (!answer.ok) { finished({error: answer.error}); return; }
        poll();
      })
      .catch(function () {
        finished({error: "report-app is not running - start it in the Terminal: pixi run report-app"});
      });
  });

  // a report made earlier in this run of report-app (e.g. after reloading the page)
  fetch("/status").then(function (r) { return r.json(); }).then(function (state) {
    lastCount = state.count;
    if (state.count > 0 && state.path) {
      reportTab.disabled = false;
      document.getElementById("report-info").textContent = "Saved as " + state.path;
      document.getElementById("report-frame").src = "/report?n=" + state.count;
    }
    if (state.running) { make.disabled = true; poll(); }
  }).catch(function () {});
})();
