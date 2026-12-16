/* Admin form builders (activity steps/outcomes & practice structure) */
(function () {
  "use strict";

  function esc(s) {
    return String(s || "").replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  var actForm = document.getElementById("activity-builder-form");
  if (actForm) {
    var defEl = document.getElementById("definition_json");
    var stepsList = document.getElementById("steps-builder-list");
    var outcomesList = document.getElementById("outcomes-builder-list");
    var rawToggle = document.getElementById("advanced-json-toggle");
    var rawWrap = document.getElementById("raw-json-wrap");
    var pubEl = document.getElementById("published_practices_data");
    var pubPractices = pubEl ? JSON.parse(pubEl.value || "[]") : [];
    var actDef = { version: 1, steps: [], outcomes: [] };
    try { actDef = JSON.parse(defEl.value || "{}"); } catch (e) {}
    if (!Array.isArray(actDef.steps)) actDef.steps = [];
    if (!Array.isArray(actDef.outcomes)) actDef.outcomes = [];

    var parseTags = function (str) {
      var out = {};
      String(str || "").split(",").forEach(function (p) {
        var b = p.split(":");
        if (b.length === 2 && b[0].trim()) {
          var v = parseInt(b[1].trim(), 10);
          if (!isNaN(v)) out[b[0].trim()] = v;
        }
      });
      return out;
    };
    var fmtTags = function (o) {
      return o ? Object.keys(o).map(function (k) { return k + ":" + o[k]; }).join(", ") : "";
    };
    var syncJson = function () {
      if (!rawToggle.checked) {
        actDef.version = 1;
        defEl.value = JSON.stringify(actDef, null, 2);
      }
    };

    var renderSteps = function () {
      stepsList.innerHTML = "";
      actDef.steps.forEach(function (st, i) {
        var card = document.createElement("div");
        card.className = "step-builder-card form-stack";
        var h = '<div class="inline-row jc-between"><strong>Step ' + (i + 1) + ' (' + esc(st.type) + ')</strong>' +
          '<div class="inline-row"><button type="button" class="btn btn-secondary btn-sm js-up">Up</button>' +
          '<button type="button" class="btn btn-secondary btn-sm js-dn">Down</button>' +
          '<button type="button" class="btn btn-danger btn-sm js-rm">Remove</button></div></div>' +
          '<div class="grid-2"><div class="field"><label class="field-label">Step ID</label><input class="input js-id" value="' + esc(st.id) + '" required></div>';
        if (st.type === "info") {
          h += '<div class="field"><label class="field-label">Title (optional)</label><input class="input js-ti" value="' + esc(st.title || "") + '"></div></div>' +
            '<div class="field"><label class="field-label">Body</label><textarea class="textarea js-bd">' + esc(st.body || "") + '</textarea></div>';
        } else if (st.type === "reflect") {
          h += '</div><div class="field"><label class="field-label">Prompt</label><input class="input js-pr" value="' + esc(st.prompt || "") + '" required></div>';
        } else if (st.type === "scale") {
          h += '<div class="field"><label class="field-label">Tag (optional)</label><input class="input js-tg" value="' + esc(st.tag || "") + '"></div></div>' +
            '<div class="field"><label class="field-label">Prompt</label><input class="input js-pr" value="' + esc(st.prompt || "") + '" required></div>' +
            '<div class="grid-2"><div class="field"><label class="field-label">Min label</label><input class="input js-mn" value="' + esc(st.min_label || "Low") + '"></div>' +
            '<div class="field"><label class="field-label">Max label</label><input class="input js-mx" value="' + esc(st.max_label || "High") + '"></div></div>';
        } else {
          h += '</div><div class="field"><label class="field-label">Prompt</label><input class="input js-pr" value="' + esc(st.prompt || "") + '" required></div>';
          if (st.type === "quiz") h += '<div class="field"><label class="field-label">Explanation</label><input class="input js-ex" value="' + esc(st.explanation || "") + '" required></div>';
          h += '<div class="stack js-opts"></div><button type="button" class="btn btn-secondary btn-sm js-add-opt">+ Option</button>';
          if (st.type === "choice") h += '<div class="stack js-refs"></div><button type="button" class="btn btn-secondary btn-sm js-add-ref">+ Reflect prompt</button>';
        }
        card.innerHTML = h;

        card.querySelector(".js-up").addEventListener("click", function () { if (i > 0) { actDef.steps[i] = actDef.steps[i - 1]; actDef.steps[i - 1] = st; renderSteps(); } });
        card.querySelector(".js-dn").addEventListener("click", function () { if (i < actDef.steps.length - 1) { actDef.steps[i] = actDef.steps[i + 1]; actDef.steps[i + 1] = st; renderSteps(); } });
        card.querySelector(".js-rm").addEventListener("click", function () { actDef.steps.splice(i, 1); renderSteps(); });
        card.querySelector(".js-id").addEventListener("input", function (e) { st.id = e.target.value; syncJson(); });

        var bind = function (sel, key, delEmpty) {
          var el = card.querySelector(sel);
          if (el) el.addEventListener("input", function (e) { if (delEmpty && !e.target.value.trim()) delete st[key]; else st[key] = e.target.value; syncJson(); });
        };
        bind(".js-ti", "title", true);
        bind(".js-bd", "body", false);
        bind(".js-pr", "prompt", false);
        bind(".js-tg", "tag", true);
        bind(".js-mn", "min_label", false);
        bind(".js-mx", "max_label", false);
        bind(".js-ex", "explanation", false);

        if (st.type === "choice" || st.type === "quiz") {
          var ow = card.querySelector(".js-opts");
          if (!Array.isArray(st.options)) st.options = [];
          var renderOpts = function () {
            ow.innerHTML = "";
            st.options.forEach(function (op, oi) {
              var r = document.createElement("div");
              r.className = "inline-row";
              r.innerHTML = '<input class="input w-sm" placeholder="id" value="' + esc(op.id) + '">' +
                '<input class="input flex-1" placeholder="Label" value="' + esc(op.label) + '">' +
                (st.type === "choice" ? '<input class="input w-md" placeholder="tag:pts" value="' + esc(fmtTags(op.tags)) + '">'
                  : '<label class="inline-row"><input type="checkbox" ' + (op.correct ? "checked" : "") + '><span>Correct</span></label>') +
                '<button type="button" class="btn btn-secondary btn-sm">x</button>';
              var ins = r.querySelectorAll("input");
              ins[0].addEventListener("input", function (e) { op.id = e.target.value; syncJson(); });
              ins[1].addEventListener("input", function (e) { op.label = e.target.value; syncJson(); });
              if (st.type === "choice") ins[2].addEventListener("input", function (e) { op.tags = parseTags(e.target.value); syncJson(); });
              else ins[2].addEventListener("change", function (e) { op.correct = e.target.checked; syncJson(); });
              r.querySelector("button").addEventListener("click", function () { st.options.splice(oi, 1); renderOpts(); });
              ow.appendChild(r);
            });
            syncJson();
          };
          renderOpts();
          card.querySelector(".js-add-opt").addEventListener("click", function () {
            st.options.push(st.type === "choice" ? { id: "opt_" + (st.options.length + 1), label: "", tags: {} } : { id: "opt_" + (st.options.length + 1), label: "", correct: false });
            renderOpts();
          });
          if (st.type === "choice") {
            var rw = card.querySelector(".js-refs");
            var renderRefs = function () {
              rw.innerHTML = "";
              (st.reflect || []).forEach(function (rf, ri) {
                var r = document.createElement("div");
                r.className = "inline-row";
                r.innerHTML = '<input class="input w-sm" placeholder="id" value="' + esc(rf.id) + '">' +
                  '<input class="input flex-1" placeholder="Reflection prompt" value="' + esc(rf.prompt) + '">' +
                  '<button type="button" class="btn btn-secondary btn-sm">x</button>';
                var ins = r.querySelectorAll("input");
                ins[0].addEventListener("input", function (e) { rf.id = e.target.value; syncJson(); });
                ins[1].addEventListener("input", function (e) { rf.prompt = e.target.value; syncJson(); });
                r.querySelector("button").addEventListener("click", function () { st.reflect.splice(ri, 1); if (!st.reflect.length) delete st.reflect; renderRefs(); });
                rw.appendChild(r);
              });
              syncJson();
            };
            renderRefs();
            card.querySelector(".js-add-ref").addEventListener("click", function () {
              if (!Array.isArray(st.reflect)) st.reflect = [];
              st.reflect.push({ id: "why_" + (st.reflect.length + 1), prompt: "" });
              renderRefs();
            });
          }
        }
        stepsList.appendChild(card);
      });
      syncJson();
    };

    var renderOutcomes = function () {
      outcomesList.innerHTML = "";
      actDef.outcomes.forEach(function (oc, i) {
        var card = document.createElement("div");
        card.className = "step-builder-card form-stack";
        var checks = pubPractices.map(function (p) {
          return '<label class="inline-row"><input type="checkbox" value="' + esc(p.slug) + '" ' + ((oc.practices || []).indexOf(p.slug) !== -1 ? "checked" : "") + '><span>' + esc(p.title) + '</span></label>';
        }).join("");
        card.innerHTML = '<div class="inline-row jc-between"><strong>Outcome ' + (i + 1) + '</strong><button type="button" class="btn btn-danger btn-sm js-rm-oc">Remove</button></div>' +
          '<div class="grid-3"><div class="field"><label class="field-label">ID</label><input class="input js-oid" value="' + esc(oc.id) + '" required></div>' +
          '<div class="field"><label class="field-label">When tag</label><input class="input js-otg" value="' + esc(oc.when ? oc.when.tag : "") + '"></div>' +
          '<div class="field"><label class="field-label">Min points</label><input class="input js-omn" type="number" min="1" value="' + esc(oc.when ? (oc.when.min || 1) : 1) + '"></div></div>' +
          '<label class="inline-row"><input type="checkbox" class="js-odef" ' + (oc.default ? "checked" : "") + '><span>Default outcome</span></label>' +
          '<div class="field"><label class="field-label">Title</label><input class="input js-oti" value="' + esc(oc.title || "") + '" required></div>' +
          '<div class="field"><label class="field-label">Summary</label><textarea class="textarea js-osum">' + esc(oc.summary || "") + '</textarea></div>' +
          '<div class="grid-2"><div class="field"><label class="field-label">Next step</label><input class="input js-onxt" value="' + esc(oc.next_step || "") + '" required></div>' +
          '<div class="field"><label class="field-label">Habit suggestion</label><input class="input js-ohab" value="' + esc(oc.habit_suggestion || "") + '"></div></div>' +
          '<div class="field"><span class="field-label">Recommended practices</span><div class="inline-row js-opracs">' + checks + '</div></div>';
        card.querySelector(".js-rm-oc").addEventListener("click", function () { actDef.outcomes.splice(i, 1); renderOutcomes(); });
        [["id", ".js-oid"], ["title", ".js-oti"], ["summary", ".js-osum"], ["next_step", ".js-onxt"], ["habit_suggestion", ".js-ohab"]].forEach(function (pair) {
          card.querySelector(pair[1]).addEventListener("input", function (e) { oc[pair[0]] = e.target.value; syncJson(); });
        });
        var syncWhen = function () {
          if (card.querySelector(".js-odef").checked) { oc.default = true; delete oc.when; }
          else { delete oc.default; oc.when = { tag: card.querySelector(".js-otg").value.trim(), min: parseInt(card.querySelector(".js-omn").value, 10) || 1 }; }
          syncJson();
        };
        card.querySelector(".js-odef").addEventListener("change", syncWhen);
        card.querySelector(".js-otg").addEventListener("input", syncWhen);
        card.querySelector(".js-omn").addEventListener("input", syncWhen);
        card.querySelectorAll(".js-opracs input").forEach(function (cb) {
          cb.addEventListener("change", function () {
            oc.practices = Array.from(card.querySelectorAll(".js-opracs input:checked")).map(function (c) { return c.value; });
            syncJson();
          });
        });
        outcomesList.appendChild(card);
      });
      syncJson();
    };

    document.querySelectorAll(".js-add-step").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var t = btn.getAttribute("data-step-type");
        var b = { id: "step_" + (actDef.steps.length + 1), type: t };
        if (t === "info") b.body = "";
        else if (t === "reflect") b.prompt = "";
        else if (t === "scale") { b.prompt = ""; b.min_label = "Low"; b.max_label = "High"; }
        else if (t === "choice") { b.prompt = ""; b.options = [{ id: "opt_1", label: "", tags: {} }]; }
        else if (t === "quiz") { b.prompt = ""; b.options = [{ id: "opt_1", label: "", correct: true }]; b.explanation = ""; }
        actDef.steps.push(b);
        renderSteps();
      });
    });
    document.getElementById("js-add-outcome").addEventListener("click", function () {
      actDef.outcomes.push({ id: "outcome_" + (actDef.outcomes.length + 1), default: actDef.outcomes.length === 0, title: "", summary: "", next_step: "", practices: [], habit_suggestion: "" });
      renderOutcomes();
    });
    rawToggle.addEventListener("change", function () {
      rawWrap.classList.toggle("is-hidden", !rawToggle.checked);
      if (!rawToggle.checked) { try { actDef = JSON.parse(defEl.value); renderSteps(); renderOutcomes(); } catch (e) {} }
    });
    actForm.addEventListener("submit", syncJson);
    renderSteps();
    renderOutcomes();
  }

  var pracForm = document.getElementById("practice-builder-form");
  if (pracForm) {
    var pJsonEl = document.getElementById("definition_json");
    var pTypeSel = document.getElementById("practice_type");
    var pIntro = document.getElementById("p_intro");
    var pClosing = document.getElementById("p_closing");
    var pFieldsWrap = document.getElementById("practice-type-fields");
    var pRawToggle = document.getElementById("practice-raw-toggle");
    var pRawWrap = document.getElementById("practice-raw-wrap");
    var pDef = { version: 1, intro: "", closing: "", steps: [] };
    try { pDef = JSON.parse(pJsonEl.value || "{}"); } catch (e) {}
    pIntro.value = pDef.intro || "";
    pClosing.value = pDef.closing || "";

    var syncPrac = function () {
      if (!pRawToggle.checked) {
        pDef.version = 1;
        pDef.intro = pIntro.value;
        pDef.closing = pClosing.value;
        pJsonEl.value = JSON.stringify(pDef, null, 2);
      }
    };
    var renderPrac = function () {
      var pt = pTypeSel.value;
      pFieldsWrap.innerHTML = "";
      if (pt === "breathing") {
        if (!pDef.pattern) pDef.pattern = { inhale: 4, hold_in: 0, exhale: 6, hold_out: 0, rounds: 6 };
        delete pDef.steps;
        pFieldsWrap.innerHTML = '<div class="grid-3">' +
          ["inhale", "hold_in", "exhale", "hold_out", "rounds"].map(function (k) {
            return '<div class="field"><label class="field-label">' + k + '</label><input class="input js-br" data-k="' + k + '" type="number" value="' + pDef.pattern[k] + '"></div>';
          }).join("") + '</div>';
        pFieldsWrap.querySelectorAll(".js-br").forEach(function (inp) {
          inp.addEventListener("input", function () { pDef.pattern[inp.getAttribute("data-k")] = parseInt(inp.value, 10) || 0; syncPrac(); });
        });
      } else {
        delete pDef.pattern;
        if (!Array.isArray(pDef.steps)) pDef.steps = [];
        var list = document.createElement("div");
        list.className = "stack";
        pDef.steps.forEach(function (st, i) {
          var r = document.createElement("div");
          r.className = "step-builder-card inline-row";
          if (pt === "mindfulness") {
            r.innerHTML = '<input class="input flex-1" placeholder="Step text" value="' + esc(st.text) + '">' +
              '<input class="input w-sm" type="number" min="5" value="' + (st.seconds || 20) + '">' +
              '<button type="button" class="btn btn-danger btn-sm">x</button>';
            var ins = r.querySelectorAll("input");
            ins[0].addEventListener("input", function (e) { st.text = e.target.value; syncPrac(); });
            ins[1].addEventListener("input", function (e) { st.seconds = parseInt(e.target.value, 10) || 20; syncPrac(); });
          } else {
            r.innerHTML = '<input class="input w-sm" placeholder="id" value="' + esc(st.id) + '">' +
              '<input class="input flex-1" placeholder="Prompt" value="' + esc(st.prompt) + '">' +
              '<select class="select w-sm"><option value="none">none</option><option value="text">text</option><option value="scale">scale</option></select>' +
              '<button type="button" class="btn btn-danger btn-sm">x</button>';
            var ins2 = r.querySelectorAll("input"), sel = r.querySelector("select");
            sel.value = st.input || "text";
            ins2[0].addEventListener("input", function (e) { st.id = e.target.value; syncPrac(); });
            ins2[1].addEventListener("input", function (e) { st.prompt = e.target.value; syncPrac(); });
            sel.addEventListener("change", function (e) { st.input = e.target.value; syncPrac(); });
          }
          r.querySelector("button").addEventListener("click", function () { pDef.steps.splice(i, 1); renderPrac(); });
          list.appendChild(r);
        });
        var addBtn = document.createElement("button");
        addBtn.type = "button";
        addBtn.className = "btn btn-secondary btn-sm";
        addBtn.textContent = "+ Add step";
        addBtn.addEventListener("click", function () {
          pDef.steps.push(pt === "mindfulness" ? { text: "", seconds: 20 } : { id: "step_" + (pDef.steps.length + 1), prompt: "", input: "text" });
          renderPrac();
        });
        pFieldsWrap.appendChild(list);
        pFieldsWrap.appendChild(addBtn);
      }
      syncPrac();
    };
    pIntro.addEventListener("input", syncPrac);
    pClosing.addEventListener("input", syncPrac);
    pTypeSel.addEventListener("change", renderPrac);
    pRawToggle.addEventListener("change", function () {
      pRawWrap.classList.toggle("is-hidden", !pRawToggle.checked);
      if (!pRawToggle.checked) { try { pDef = JSON.parse(pJsonEl.value); pIntro.value = pDef.intro || ""; pClosing.value = pDef.closing || ""; renderPrac(); } catch (e) {} }
    });
    pracForm.addEventListener("submit", syncPrac);
    renderPrac();
  }
})();
