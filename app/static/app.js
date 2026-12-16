/* InspireMinds lightweight participant JS */
(function () {
  "use strict";

  // 0. Theme initialization & toggle (light / dark)
  var themeBtn = document.getElementById("theme-toggle");
  var applyTheme = function (theme) {
    var isDark = theme === "dark";
    if (isDark) document.documentElement.setAttribute("data-theme", "dark");
    else document.documentElement.removeAttribute("data-theme");
    if (themeBtn) {
      themeBtn.setAttribute("aria-checked", String(isDark));
      themeBtn.setAttribute("aria-label", isDark ? "Switch to light mode" : "Switch to dark mode");
    }
  };
  var savedTheme = "light";
  try { savedTheme = localStorage.getItem("im-theme") || "light"; } catch (e) {}
  applyTheme(savedTheme);
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      try { localStorage.setItem("im-theme", next); } catch (e) {}
      applyTheme(next);
    });
  }

  var menuBtn = document.getElementById("menu-toggle");
  var mobileNav = document.getElementById("mobile-nav");
  if (menuBtn && mobileNav) {
    menuBtn.addEventListener("click", function () {
      var expanded = menuBtn.getAttribute("aria-expanded") === "true";
      menuBtn.setAttribute("aria-expanded", String(!expanded));
      mobileNav.classList.toggle("is-open", !expanded);
    });
  }

  var now = new Date();
  var localDate = now.getFullYear() + "-" +
    String(now.getMonth() + 1).padStart(2, "0") + "-" +
    String(now.getDate()).padStart(2, "0");
  document.querySelectorAll(".js-local-date").forEach(function (el) {
    el.value = localDate;
  });

  document.querySelectorAll(".js-auto-submit").forEach(function (el) {
    el.addEventListener("change", function () {
      if (el.form) el.form.submit();
    });
  });

  var choiceForm = document.getElementById("choice-step-form");
  var reflectBox = document.getElementById("inline-reflect-box");
  if (choiceForm && reflectBox) {
    choiceForm.querySelectorAll('input[type="radio"][name="value"]').forEach(function (radio) {
      radio.addEventListener("change", function () {
        reflectBox.classList.remove("is-hidden");
      });
    });
  }

  var player = document.getElementById("practice-player");
  if (player) {
    var pType = player.getAttribute("data-type");
    var def = JSON.parse(player.getAttribute("data-definition") || "{}");
    var reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var startedAt = Date.now();
    var elapsedSeconds = function () {
      return Math.max(1, Math.round((Date.now() - startedAt) / 1000));
    };

    if (pType === "breathing" && def.pattern) {
      var ring = document.getElementById("breath-ring");
      var phaseEl = document.getElementById("breath-phase");
      var timerEl = document.getElementById("breath-timer");
      var roundEl = document.getElementById("breath-round");
      var toggleBtn = document.getElementById("breath-toggle");
      var finishBtn = document.getElementById("breath-finish");
      var stageEl = document.getElementById("breath-stage");
      var completeCard = document.getElementById("timed-complete-card");
      var durInput = document.getElementById("js-timed-duration-sec");

      var pat = def.pattern;
      var phases = [];
      if (pat.inhale > 0) phases.push({ name: "Breathe in", secs: pat.inhale, cls: "is-inhale" });
      if (pat.hold_in > 0) phases.push({ name: "Hold", secs: pat.hold_in, cls: "" });
      if (pat.exhale > 0) phases.push({ name: "Breathe out", secs: pat.exhale, cls: "is-exhale" });
      if (pat.hold_out > 0) phases.push({ name: "Rest", secs: pat.hold_out, cls: "" });

      var totalRounds = pat.rounds || 4;
      var curRound = 1, curPhase = 0;
      var remaining = phases[0] ? phases[0].secs : 4;
      var running = false, intervalId = null;

      var fmtSec = function (s) { return "00:" + String(Math.max(0, s)).padStart(2, "0"); };
      var renderBreath = function () {
        var ph = phases[curPhase] || { name: "Breathe", secs: 4, cls: "" };
        phaseEl.textContent = ph.name;
        timerEl.textContent = fmtSec(remaining);
        roundEl.textContent = "Round " + curRound + " of " + totalRounds;
        ring.classList.remove("is-inhale", "is-exhale");
        if (!reducedMotion && running && ph.cls) ring.classList.add(ph.cls);
      };
      var showComplete = function () {
        clearInterval(intervalId);
        running = false;
        durInput.value = String(elapsedSeconds());
        stageEl.classList.add("is-hidden");
        completeCard.classList.remove("is-hidden");
      };
      var tick = function () {
        remaining -= 1;
        if (remaining <= 0) {
          curPhase += 1;
          if (curPhase >= phases.length) {
            curPhase = 0;
            curRound += 1;
            if (curRound > totalRounds) { showComplete(); return; }
          }
          remaining = phases[curPhase].secs;
        }
        renderBreath();
      };

      renderBreath();
      toggleBtn.addEventListener("click", function () {
        if (running) {
          clearInterval(intervalId);
          running = false;
          toggleBtn.textContent = "Resume";
          renderBreath();
        } else {
          running = true;
          toggleBtn.textContent = "Pause";
          renderBreath();
          intervalId = setInterval(tick, 1000);
        }
      });
      finishBtn.addEventListener("click", showComplete);
    }

    if (pType === "mindfulness" && def.steps && def.steps.length) {
      var mStage = document.getElementById("mindfulness-stage");
      var mLabel = document.getElementById("mind-step-label");
      var mTimer = document.getElementById("mind-timer");
      var mText = document.getElementById("mind-text");
      var mToggle = document.getElementById("mind-toggle");
      var mSkip = document.getElementById("mind-skip");
      var mComplete = document.getElementById("timed-complete-card");
      var mDur = document.getElementById("js-timed-duration-sec");
      var idx = 0, rem = def.steps[0].seconds || 20, mRunning = false, mInt = null;

      var renderMind = function () {
        var step = def.steps[idx];
        mLabel.textContent = "Step " + (idx + 1) + " of " + def.steps.length;
        mText.textContent = step.text;
        mTimer.textContent = "00:" + String(Math.max(0, rem)).padStart(2, "0");
      };
      var nextMindStep = function () {
        idx += 1;
        if (idx >= def.steps.length) {
          clearInterval(mInt);
          mDur.value = String(elapsedSeconds());
          mStage.classList.add("is-hidden");
          mComplete.classList.remove("is-hidden");
          return;
        }
        rem = def.steps[idx].seconds || 20;
        renderMind();
      };

      renderMind();
      mToggle.addEventListener("click", function () {
        if (mRunning) {
          clearInterval(mInt);
          mRunning = false;
          mToggle.textContent = "Resume timer";
        } else {
          mRunning = true;
          mToggle.textContent = "Pause timer";
          mInt = setInterval(function () {
            rem -= 1;
            if (rem <= 0) nextMindStep(); else renderMind();
          }, 1000);
        }
      });
      mSkip.addEventListener("click", nextMindStep);
    }

    var guidedSteps = document.querySelectorAll(".js-guided-step");
    var guidedComplete = document.getElementById("guided-complete-card");
    var guidedDur = document.getElementById("js-duration-sec");
    if (guidedSteps.length) {
      var showStep = function (n) {
        guidedSteps.forEach(function (el, i) {
          el.classList.toggle("is-hidden", i !== n);
        });
      };
      guidedSteps.forEach(function (el, i) {
        var nxt = el.querySelector(".js-step-next");
        var prv = el.querySelector(".js-step-prev");
        var cmp = el.querySelector(".js-step-complete");
        if (nxt) nxt.addEventListener("click", function () { showStep(i + 1); });
        if (prv) prv.addEventListener("click", function () { showStep(i - 1); });
        if (cmp) cmp.addEventListener("click", function () {
          el.classList.add("is-hidden");
          if (guidedDur) guidedDur.value = String(elapsedSeconds());
          if (guidedComplete) guidedComplete.classList.remove("is-hidden");
        });
      });
    }
  }

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(function () {});
  }
})();
