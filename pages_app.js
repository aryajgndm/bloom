/* InspireMinds Bloom — Static GitHub Pages Client Runtime */
(function () {
  "use strict";

  var STORAGE_KEY = "inspireminds_bloom_state_v1";
  var DISCLAIMER = "This app is for self-discovery and practice. It is not therapy, diagnosis or medical advice.";
  var HELPLINE = "Tele-MANAS (free, 24 hours): 14416 or 1-800-891-4416. Emergency: 112.";
  var DISTRESS_PHRASES = [
    "kill myself", "suicide", "end my life", "want to die",
    "self harm", "self-harm", "hurt myself", "no reason to live", "better off dead"
  ];
  var MISS_REASONS = [
    ["forgot", "Forgot"],
    ["no_time", "Short on time"],
    ["exams", "Exam week / deadlines"],
    ["tired", "Low energy / tired"],
    ["other", "Something else"]
  ];
  var ACT_LABELS = { scenario: "Scenario", experiment: "Experiment", quiz: "Quiz", game: "Interactive challenge" };
  var PRAC_LABELS = { breathing: "Breathing", mindfulness: "Mindfulness", release: "Release exercise", journal: "Journalling", regulation: "Emotional regulation" };

  var CONTENT = { topics: [], activities: [], practices: [] };
  var activeTimer = null;

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function todayStr() {
    var d = new Date();
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  }

  function addDays(dateStr, days) {
    var parts = dateStr.split("-").map(Number);
    var d = new Date(parts[0], parts[1] - 1, parts[2] + days);
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  }

  function daysBetween(startStr, endStr) {
    var a = startStr.split("-").map(Number);
    var b = endStr.split("-").map(Number);
    var t1 = Date.UTC(a[0], a[1] - 1, a[2]);
    var t2 = Date.UTC(b[0], b[1] - 1, b[2]);
    return Math.floor((t2 - t1) / 86400000);
  }

  function weekStartFor(dateStr) {
    var p = dateStr.split("-").map(Number);
    var d = new Date(p[0], p[1] - 1, p[2]);
    var dow = (d.getDay() + 6) % 7; // Mon=0..Sun=6
    return addDays(dateStr, -dow);
  }

  function greeting() {
    var h = new Date().getHours();
    if (h < 12) return "Good morning";
    if (h < 17) return "Good afternoon";
    return "Good evening";
  }

  function containsDistress(texts) {
    for (var i = 0; i < texts.length; i++) {
      var t = (texts[i] || "").toLowerCase();
      if (!t) continue;
      for (var j = 0; j < DISTRESS_PHRASES.length; j++) {
        if (t.indexOf(DISTRESS_PHRASES[j]) !== -1) return true;
      }
    }
    return false;
  }

  function defaultState() {
    return { user: null, runs: [], practiceLogs: [], habits: [], checkins: [], weekly: [], nextId: 100 };
  }

  function loadState() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      return raw ? Object.assign(defaultState(), JSON.parse(raw)) : defaultState();
    } catch (e) {
      return defaultState();
    }
  }

  function saveState(st) {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(st)); } catch (e) {}
  }

  function seedDemoState() {
    var today = todayStr();
    var p = today.split("-").map(Number);
    var d = new Date(p[0], p[1] - 1, p[2]);
    var dow = (d.getDay() + 6) % 7;
    var startedOn = addDays(today, -(dow + 49));
    var st = {
      user: {
        id: 1,
        username: "demo_student",
        nickname: "Alex",
        year_of_study: 2,
        role: "participant",
        research_id: "DEMO8WKS",
        consent_use: true,
        consent_research: false,
        is_demo: true,
        created_at: startedOn
      },
      runs: [
        {
          id: 1,
          activity_slug: "night-before-exam",
          answers: [
            { step_id: "setup", value: "seen" },
            {
              step_id: "first_move",
              value: "scroll",
              reflections: {
                why_choice: "I felt overwhelmed by the syllabus and wanted quick relief.",
                unobserved: "Probably yes, it feels automatic late at night.",
                next_time: "Take two slow breaths before touching my phone."
              }
            },
            { step_id: "late_info", value: "seen" },
            {
              step_id: "reply",
              value: "be_honest",
              reflections: {
                feeling_before: "Anxious about falling behind my classmates.",
                tell_friend: "You know more than you think — focus on one topic at a time."
              }
            },
            { step_id: "fear_level", value: 4 },
            { step_id: "what_helps", value: "Two minutes of breathing helps; doom-scrolling makes it worse." }
          ],
          current_step: 5,
          outcome_id: "avoidance_pattern",
          completed_at: startedOn + "T10:08:00Z",
          local_date: startedOn
        }
      ],
      practiceLogs: [],
      habits: [
        {
          id: 1,
          description: "Two minutes of calming breath before each study block",
          target_per_week: 5,
          practice_slug: "calming-breath",
          started_on: startedOn,
          archived_at: null
        }
      ],
      checkins: [],
      weekly: [],
      nextId: 200
    };

    var weeklyDone = [4, 5, 4, 4, 2, 3, 4, 4];
    var examWeeks = { 5: true, 6: true };
    for (var w = 1; w <= 8; w++) {
      var wStart = addDays(startedOn, (w - 1) * 7);
      var targetDone = weeklyDone[w - 1];
      for (var dayOff = 0; dayOff < 7; dayOff++) {
        var cd = addDays(wStart, dayOff);
        if (cd > today) continue;
        var status = dayOff < targetDone ? "done" : "missed";
        st.checkins.push({
          habit_id: 1,
          local_date: cd,
          status: status,
          miss_reason: status === "done" ? "" : (examWeeks[w] ? "exams" : "no_time")
        });
      }
      st.weekly.push({
        week_start: weekStartFor(wStart),
        confidence: examWeeks[w] ? 2 : (w >= 7 ? 4 : 3),
        exam_week: !!examWeeks[w],
        screen_minutes: examWeeks[w] ? 195 : 160
      });
      [0, 2, 4].forEach(function (pdOff) {
        var pd = addDays(wStart, pdOff);
        if (pd <= today) {
          st.practiceLogs.push({
            id: st.nextId++,
            practice_slug: "calming-breath",
            local_date: pd,
            duration_sec: 150,
            helpfulness: w >= 7 ? 4 : 3,
            responses: null
          });
        }
      });
    }

    st.practiceLogs.push({
      id: st.nextId++,
      practice_slug: "evening-journal",
      local_date: addDays(today, -2),
      duration_sec: 300,
      helpfulness: 5,
      responses: {
        went_well: "Finished two study blocks without checking social feeds.",
        hard: "Starting the toughest chapter after dinner.",
        tomorrow: "Put my phone in my bag before opening my notes."
      }
    });

    saveState(st);
    return st;
  }

  function scoreActivity(defn, answers) {
    var byId = {};
    (defn.steps || []).forEach(function (s) { byId[s.id] = s; });
    var pts = {};
    (answers || []).forEach(function (ans) {
      var step = byId[ans.step_id];
      if (!step) return;
      if (step.type === "choice" && ans.value) {
        var opt = (step.options || []).find(function (o) { return o.id === ans.value; });
        if (opt && opt.tags) {
          Object.keys(opt.tags).forEach(function (k) {
            pts[k] = (pts[k] || 0) + Number(opt.tags[k]);
          });
        }
      } else if (step.type === "scale" && step.tag && ans.value) {
        pts[step.tag] = (pts[step.tag] || 0) + Number(ans.value);
      }
    });

    var outcomes = defn.outcomes || [];
    var defOutcome = outcomes.find(function (o) { return o.default === true; }) || outcomes[0];
    var keys = Object.keys(pts);
    if (!keys.length) return defOutcome;

    var order = {};
    outcomes.forEach(function (o, idx) {
      if (o.when && o.when.tag && !(o.when.tag in order)) order[o.when.tag] = { idx: idx, oc: o };
    });

    keys.sort(function (a, b) {
      if (pts[b] !== pts[a]) return pts[b] - pts[a];
      var ha = a in order ? 0 : 1;
      var hb = b in order ? 0 : 1;
      if (ha !== hb) return ha - hb;
      return (order[a] ? order[a].idx : 999) - (order[b] ? order[b].idx : 999);
    });

    var top = keys[0];
    if (top in order) {
      var minPts = (order[top].oc.when && order[top].oc.when.min) || 1;
      if (pts[top] >= minPts) return order[top].oc;
    }
    return defOutcome;
  }

  function navSvg(key) {
    var icons = {
      home: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V20h5v-6h4v6h5V9.5"/></svg>',
      discover: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><polygon points="15.5 8.5 13.5 13.5 8.5 15.5 10.5 10.5 15.5 8.5"/></svg>',
      practise: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20V10"/><path d="M12 12c0-4 3-7 7-7 0 4-3 7-7 7Z"/><path d="M12 14c0-3.5-2.5-6-6-6 0 3.5 2.5 6 6 6Z"/></svg>',
      habits: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="m9 12 2 2 4-4"/></svg>',
      progress: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><line x1="6" y1="19" x2="6" y2="12"/><line x1="12" y1="19" x2="12" y2="6"/><line x1="18" y1="19" x2="18" y2="9"/></svg>',
      weekly: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="16" rx="2"/><line x1="8" y1="3" x2="8" y2="7"/><line x1="16" y1="3" x2="16" y2="7"/><line x1="3" y1="10" x2="21" y2="10"/></svg>',
      profile: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="4"/><path d="M5 20c0-3.5 3.1-6 7-6s7 2.5 7 6"/></svg>',
      about: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg>',
      admin: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><line x1="6" y1="19" x2="6" y2="12"/><line x1="12" y1="19" x2="12" y2="6"/><line x1="18" y1="19" x2="18" y2="9"/></svg>'
    };
    return icons[key] || icons.about;
  }

  function renderNav(st, active) {
    var ul = document.getElementById("nav-list");
    var items = st.user && st.user.consent_use
      ? [
          { key: "home", label: "Home", href: "#/" },
          { key: "discover", label: "Discover", href: "#/discover" },
          { key: "practise", label: "Practise", href: "#/practise" },
          { key: "habits", label: "Habits", href: "#/habits" },
          { key: "progress", label: "Progress", href: "#/progress" },
          { key: "weekly", label: "Weekly", href: "#/weekly" },
          { key: "profile", label: "Profile", href: "#/profile" },
          { key: "admin", label: "Admin demo", href: "#/admin" }
        ]
      : [
          { key: "home", label: "Welcome", href: "#/" },
          { key: "about", label: "About", href: "#/about" },
          { key: "register", label: "Get started", href: "#/register" }
        ];

    ul.innerHTML = items.map(function (it) {
      return '<li><a href="' + it.href + '" class="nav-link' + (active === it.key ? " is-active" : "") + '">' +
        '<span class="nav-ico" aria-hidden="true">' + navSvg(it.key) + "</span>" +
        "<span>" + esc(it.label) + "</span></a></li>";
    }).join("") + (st.user
      ? '<li class="mt-1"><button type="button" id="js-signout" class="btn btn-secondary btn-sm btn-block">Sign out</button></li>'
      : "");

    var so = document.getElementById("js-signout");
    if (so) {
      so.addEventListener("click", function () {
        var cur = loadState();
        cur.user = null;
        saveState(cur);
        closeDrawer();
        location.hash = "#/";
      });
    }
  }

  function demoBanner(st) {
    if (!st.user || !st.user.is_demo) return "";
    return '<div class="alert alert-demo" role="status">' +
      "<div><strong>&#9888;&#65039; Simulated Demo Data</strong></div>" +
      '<div class="demo-sub">Example name (Alex), scenarios, and 8 weeks of sample entries are simulated for demonstration and are never exported.</div>' +
      "</div>";
  }

  function closeDrawer() {
    var mb = document.getElementById("menu-toggle");
    var dr = document.getElementById("mobile-nav");
    if (mb && dr) {
      mb.setAttribute("aria-expanded", "false");
      dr.classList.remove("is-open");
    }
  }

  function renderLanding(st) {
    renderNav(st, "home");
    return '<section class="landing-hero">' +
      '<div class="landing-hero-content">' +
      '<span class="pill pill-sage mb-2">For college students</span>' +
      '<h1 class="display-title">Understand.<br>Practise.<br>Grow.</h1>' +
      '<p class="page-sub landing-sub">A self-discovery space for college students &mdash; not therapy, diagnosis, or medical advice. Notice what drives your habits, try practical resets, and track small daily changes at your own pace.</p>' +
      '<div class="stack stack-sm">' +
      '<button type="button" id="js-try-demo" class="btn btn-primary btn-block">Try Simulated Demo (Alex) &rarr;</button>' +
      '<a href="#/register" class="btn btn-secondary btn-block">Create your own space</a>' +
      "</div></div>" +
      '<svg class="landing-waves" viewBox="0 0 600 140" preserveAspectRatio="none" aria-hidden="true">' +
      '<path d="M0,70 C140,10 240,120 390,65 C490,32 540,45 600,30 L600,140 L0,140 Z" fill="#E5DFFA" opacity="0.75"/>' +
      '<path d="M0,95 C170,60 280,125 440,85 C515,68 560,72 600,60 L600,140 L0,140 Z" fill="#D8EFE2" opacity="0.8"/>' +
      "</svg></section>" +
      '<section class="section grid-3">' +
      '<div class="card card-lavender"><h2 class="card-title">1. Discover</h2><p class="card-text">Short scenarios and everyday experiments with private in-the-moment reflection.</p></div>' +
      '<div class="card card-sage"><h2 class="card-title">2. Practise</h2><p class="card-text">Guided breathing, mindfulness pauses, journalling, and calm release exercises.</p></div>' +
      '<div class="card card-peach"><h2 class="card-title">3. Follow through</h2><p class="card-text">Track one small habit over 8 weeks with honest check-ins and zero pressure.</p></div>' +
      "</section>";
  }

  function renderRegister(st) {
    renderNav(st, "register");
    return demoBanner(st) +
      '<div class="page-head"><h1 class="page-title">Create your space</h1>' +
      '<p class="page-sub">Choose a username and nickname. Stored locally in your browser for this preview.</p></div>' +
      '<div class="card"><form id="js-reg-form" class="form-stack">' +
      '<div class="field"><label class="field-label" for="r_user">Username</label><input class="input" id="r_user" required minlength="3" maxlength="30" placeholder="e.g. alex_19"></div>' +
      '<div class="field"><label class="field-label" for="r_nick">Nickname</label><input class="input" id="r_nick" required maxlength="40" placeholder="What should we call you?"></div>' +
      '<div class="field"><label class="field-label" for="r_yr">Year of study (optional)</label><select class="select" id="r_yr"><option value="">Prefer not to say</option><option value="1">Year 1</option><option value="2">Year 2</option><option value="3">Year 3</option><option value="4">Year 4</option></select></div>' +
      '<button type="submit" class="btn btn-primary btn-block">Continue &rarr;</button>' +
      "</form></div>";
  }

  function renderConsent(st) {
    renderNav(st, "");
    return '<div class="page-head"><span class="pill pill-lavender mb-2">Privacy &amp; consent</span><h1 class="page-title">How your space works</h1><p class="page-sub">Please read this carefully before continuing.</p></div>' +
      '<div class="stack">' +
      '<div class="card card-peach"><p class="m-0"><strong>' + esc(DISCLAIMER) + "</strong></p></div>" +
      '<div class="card"><h2 class="section-title mb-2">What is stored</h2><ul class="list-clean">' +
      "<li>Your choices inside activities, practice completion logs, habit check-ins, and weekly check-ins.</li>" +
      "<li>Your reflection and journal text is stored <strong>privately for you</strong>. Administrators cannot read it.</li>" +
      "<li>Participation is voluntary and you can delete your data any time from Profile.</li></ul></div>" +
      '<form id="js-consent-form" class="form-stack">' +
      '<label class="check-row"><input type="checkbox" id="c_use" required><span><strong>I understand and agree to use InspireMinds Bloom</strong><br><span class="field-hint">Required to save your activities, practices, and habit check-ins.</span></span></label>' +
      '<label class="check-row"><input type="checkbox" id="c_res"><span><strong>Optional: include my de-identified counts in InspireMinds pilot research</strong><br><span class="field-hint">Off by default.</span></span></label>' +
      '<button type="submit" class="btn btn-primary btn-block">Save &amp; continue &rarr;</button>' +
      "</form></div>";
  }

  function renderHome(st) {
    renderNav(st, "home");
    var today = todayStr();
    var wkStart = weekStartFor(today);
    var activeHabits = st.habits.filter(function (h) { return !h.archived_at; });
    var checkedToday = {};
    st.checkins.forEach(function (c) { if (c.local_date === today) checkedToday[c.habit_id] = true; });
    var pending = activeHabits.filter(function (h) { return !checkedToday[h.id]; });

    var openRun = st.runs.slice().reverse().find(function (r) { return !r.completed_at; });
    var sugAct = openRun
      ? CONTENT.activities.find(function (a) { return a.slug === openRun.activity_slug; })
      : (CONTENT.activities.find(function (a) {
          return !st.runs.some(function (r) { return r.activity_slug === a.slug && r.completed_at; });
        }) || CONTENT.activities[0]);
    var sugPrac = CONTENT.practices[0];
    var weeklyDone = st.weekly.some(function (w) { return w.week_start === wkStart; });

    var html = demoBanner(st) +
      '<div class="page-head"><h1 class="page-title">' + greeting() + ", " + esc(st.user.nickname) + "</h1>" +
      '<p class="page-sub">' + (sugPrac ? "A good next step today: try <strong>" + esc(sugPrac.title) + "</strong> (" + sugPrac.est_minutes + " min)." : "Take two calm minutes to check in today.") + "</p></div>";

    if (sugAct) {
      html += '<section class="hero-card card-lavender" aria-label="Today\'s focus">' +
        '<div class="hero-top"><div class="flex-1">' +
        '<span class="pill pill-sm mb-2">Today\'s focus</span>' +
        '<h2 class="card-title">' + esc(sugAct.title) + "</h2>" +
        '<p class="card-text">' + esc(sugAct.summary) + "</p></div>" +
        '<div class="hero-art" aria-hidden="true">' +
        '<svg width="44" height="44" viewBox="0 0 64 64" fill="none">' +
        '<circle cx="32" cy="32" r="24" fill="#EFEBFD"/>' +
        '<path d="M32 48V28" stroke="#1F1B2E" stroke-width="2.4" stroke-linecap="round"/>' +
        '<path d="M32 30c-7 0-12-5-12-12 7 0 12 5 12 12Z" fill="#BCE3CD" stroke="#1F1B2E" stroke-width="2" stroke-linejoin="round"/>' +
        '<path d="M32 30c7 0 12-5 12-12-7 0-12 5-12 12Z" fill="#C9BDF4" stroke="#1F1B2E" stroke-width="2" stroke-linejoin="round"/>' +
        '<path d="M32 27c-3.5-4.5-3.5-10 0-14 3.5 4 3.5 9.5 0 14Z" fill="#FDEBD8" stroke="#1F1B2E" stroke-width="2" stroke-linejoin="round"/>' +
        "</svg></div></div>" +
        '<a href="#/discover/' + esc(sugAct.slug) + '" class="btn btn-primary btn-sm btn-block mt-2">' +
        (openRun ? "Resume activity &rarr;" : "Explore activity &rarr;") + "</a></section>";
    }

    html += '<section class="section"><div class="section-head"><h2 class="section-title">Your habits today</h2>' +
      '<a href="#/habits" class="text-link">See all &rarr;</a></div>';
    if (pending.length) {
      html += '<div class="stack">' + pending.map(function (h) {
        return '<div class="card habit-row"><div class="habit-meta"><div><strong>' + esc(h.description) + "</strong></div>" +
          '<div class="inline-row"><span class="pill pill-sm pill-sage">Due today</span><span class="field-hint">' + h.target_per_week + "x / week</span></div></div>" +
          '<div class="habit-actions">' +
          '<button type="button" class="btn btn-primary btn-sm js-home-done" data-hid="' + h.id + '">Done</button>' +
          '<a href="#/habits" class="btn btn-secondary btn-sm">Missed</a></div></div>';
      }).join("") + "</div>";
    } else if (activeHabits.length > 0) {
      html += '<div class="card card-sky text-center"><p class="m-0"><strong>All ' + activeHabits.length + " active habit" + (activeHabits.length === 1 ? "" : "s") + " checked in for today.</strong></p>" +
        '<p class="card-text mt-1">Steady, honest check-ins matter more than perfection.</p></div>';
    } else {
      html += '<div class="card card-sky text-center"><p class="card-title m-0">No habits yet. Start with one small step.</p>' +
        '<div class="habit-empty-art" aria-hidden="true"><svg width="46" height="46" viewBox="0 0 64 64" fill="none">' +
        '<circle cx="32" cy="32" r="28" fill="#FFFFFF" opacity="0.8"/>' +
        '<path d="M32 46V26" stroke="#1F1B2E" stroke-width="2.5" stroke-linecap="round"/>' +
        '<path d="M32 30c0-7 6-12 13-12 0 7-6 12-13 12Z" fill="#BCE3CD" stroke="#1F1B2E" stroke-width="2"/>' +
        '<path d="M32 35c0-6-5-10-11-10 0 6 5 10 11 10Z" fill="#D9D2F6" stroke="#1F1B2E" stroke-width="2"/>' +
        "</svg></div><a href=\"#/habits\" class=\"btn btn-primary btn-sm btn-block\">Add a habit &rarr;</a></div>";
    }
    html += "</section>";

    html += '<section class="section grid-2">';
    if (sugPrac) {
      html += '<a href="#/practise/' + esc(sugPrac.slug) + '" class="card card-compact card-sage card-link"><div>' +
        '<span class="pill pill-sm mb-1">Recommended practice</span><div class="card-title">' + esc(sugPrac.title) + "</div>" +
        '<div class="card-text">' + sugPrac.est_minutes + " min &middot; " + esc(PRAC_LABELS[sugPrac.practice_type] || sugPrac.practice_type) + "</div></div>" +
        '<span class="icon-circle" aria-hidden="true">&rarr;</span></a>';
    }
    html += '<a href="#/progress" class="card card-compact card-peach card-link"><div>' +
      '<span class="pill pill-sm mb-1">8-week view</span><div class="card-title">Track your progress</div>' +
      '<div class="card-text">See consistency, minutes &amp; reflections</div></div>' +
      '<span class="icon-circle" aria-hidden="true">&rarr;</span></a></section>';

    html += '<section class="section grid-2">' +
      '<a href="#/weekly" class="card card-compact card-link"><div><div class="card-title">Weekly check-in</div>' +
      '<div class="field-hint">' + (weeklyDone ? "Updated for this week" : "Confidence &amp; exam-week context (1 min)") + "</div></div>" +
      '<span class="pill pill-sm ' + (weeklyDone ? "pill-sage" : "pill-lavender") + '">' + (weeklyDone ? "Done" : "Log") + "</span></a>" +
      '<div class="card card-compact card-muted" aria-disabled="true">' +
      '<div class="inline-row jc-between mb-1"><strong>Peer insight circle</strong><span class="pill pill-sm">Coming soon</span></div>' +
      '<p class="card-text">An optional, anonymous space to share one takeaway with other students. Off by default and not active yet.</p></div></section>';

    return html;
  }

  function renderDiscover(st) {
    renderNav(st, "discover");
    var html = demoBanner(st) +
      '<div class="page-head"><h1 class="page-title">Discover</h1><p class="page-sub">Simulated everyday scenarios, experiments, and quizzes to notice how you respond under college pressure.</p></div>' +
      '<div class="stack stack-lg">';

    CONTENT.topics.forEach(function (t) {
      var acts = CONTENT.activities.filter(function (a) { return a.topic === t.slug; });
      if (!acts.length) return;
      html += '<section><div class="section-head"><h2 class="section-title">' + esc(t.name) + '</h2></div><div class="grid-2">';
      acts.forEach(function (act) {
        var open = st.runs.find(function (r) { return r.activity_slug === act.slug && !r.completed_at; });
        html += '<article class="card card-pink card-flex"><div>' +
          '<div class="inline-row jc-between mb-2"><span class="pill">' + esc(ACT_LABELS[act.activity_type] || act.activity_type) + '</span>' +
          '<span class="field-label">' + act.est_minutes + " min</span></div>" +
          '<h3 class="card-title">' + esc(act.title) + '</h3><p class="card-text">' + esc(act.summary) + "</p></div>" +
          '<div><a href="#/discover/' + esc(act.slug) + '" class="btn btn-primary btn-sm">' + (open ? "Resume &rarr;" : "Start &rarr;") + "</a></div></article>";
      });
      html += "</div></section>";
    });
    return html + "</div>";
  }

  function renderIntro(st, slug) {
    renderNav(st, "discover");
    var act = CONTENT.activities.find(function (a) { return a.slug === slug; });
    if (!act) return '<div class="card"><p class="m-0">Activity not found.</p></div>';
    var topic = CONTENT.topics.find(function (t) { return t.slug === act.topic; });
    var open = st.runs.slice().reverse().find(function (r) { return r.activity_slug === slug && !r.completed_at; });

    return demoBanner(st) +
      '<div class="mb-2"><a href="#/discover" class="text-link">&larr; Back to Discover</a></div>' +
      '<div class="card card-pink card-lg step-card">' +
      '<div class="inline-row jc-between"><div class="inline-row">' +
      '<span class="pill">' + esc(ACT_LABELS[act.activity_type] || act.activity_type) + "</span>" +
      (topic ? '<span class="pill">' + esc(topic.name) + "</span>" : "") +
      '</div><span class="field-label">~' + act.est_minutes + " min</span></div>" +
      '<h1 class="page-title">' + esc(act.title) + "</h1>" +
      '<p class="m-0">' + esc(act.summary) + "</p>" +
      '<div class="stack stack-sm">' +
      (open
        ? '<a href="#/run/' + open.id + "/step/" + open.current_step + '" class="btn btn-primary btn-block">Resume where you left off &rarr;</a>' +
          '<button type="button" id="js-start-fresh" class="btn btn-secondary btn-block">Start fresh</button>'
        : '<button type="button" id="js-start-act" class="btn btn-primary btn-block">Start activity &rarr;</button>') +
      "</div></div>" +
      '<p class="privacy-note mt-2 m-0">Simulated scenario for self-discovery — any reflection you write during this activity stays private to you.</p>';
  }

  function renderStep(st, runId, stepNum) {
    renderNav(st, "discover");
    var run = st.runs.find(function (r) { return r.id === runId; });
    if (!run) return '<div class="card"><p class="m-0">Run not found.</p></div>';
    var act = CONTENT.activities.find(function (a) { return a.slug === run.activity_slug; });
    var steps = act.definition.steps;
    if (stepNum < 0 || stepNum >= steps.length) {
      location.hash = "#/run/" + runId + "/result";
      return "";
    }
    var step = steps[stepNum];
    var saved = (run.answers || []).find(function (a) { return a.step_id === step.id; }) || {};
    var backHref = stepNum > 0 ? "#/run/" + runId + "/step/" + (stepNum - 1) : "#/discover";

    var inner = "";
    if (step.type === "info") {
      inner = '<div class="step-art" aria-hidden="true"><svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg></div>' +
        (step.title ? '<h1 class="page-title text-center">' + esc(step.title) + "</h1>" : "") +
        '<p class="text-center m-0">' + esc(step.body) + "</p>" +
        '<form id="js-step-form"><button type="submit" class="btn btn-primary btn-block">Next &rarr;</button></form>';
    } else if (step.type === "choice") {
      var optsHtml = step.options.map(function (o) {
        return '<label class="option-card"><input type="radio" name="value" value="' + esc(o.id) + '" required' + (saved.value === o.id ? " checked" : "") + "><span>" + esc(o.label) + "</span></label>";
      }).join("");
      var refHtml = "";
      if (step.reflect && step.reflect.length) {
        refHtml = '<div id="inline-reflect-box" class="form-stack inline-reflect' + (saved.value ? "" : " is-hidden") + '">' +
          '<div class="inline-row"><span class="pill pill-lavender">Pause and reflect</span><span class="privacy-note">Optional &amp; private</span></div>' +
          step.reflect.map(function (r) {
            var rv = (saved.reflections && saved.reflections[r.id]) || "";
            return '<div class="field"><label class="field-label" for="rf_' + esc(r.id) + '">' + esc(r.prompt) + '</label><textarea class="textarea" id="rf_' + esc(r.id) + '" name="rf_' + esc(r.id) + '" maxlength="500" placeholder="Type here...">' + esc(rv) + "</textarea></div>";
          }).join("") + "</div>";
      }
      inner = '<h1 class="page-title page-title-sm">' + esc(step.prompt) + "</h1>" +
        '<form id="js-step-form" class="form-stack"><div class="option-list">' + optsHtml + "</div>" + refHtml +
        '<button type="submit" class="btn btn-primary btn-block">Continue &rarr;</button></form>';
    } else if (step.type === "reflect") {
      inner = '<div class="step-art" aria-hidden="true"><svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg></div>' +
        '<h1 class="page-title page-title-sm text-center">' + esc(step.prompt) + "</h1>" +
        '<form id="js-step-form" class="form-stack"><div class="field"><textarea class="textarea" id="reflect_val" maxlength="500" placeholder="Type here...">' + esc(saved.value || "") + "</textarea></div>" +
        '<p class="privacy-note m-0">Your reflections are private</p>' +
        '<button type="submit" class="btn btn-primary btn-block">Save reflection &rarr;</button></form>';
    } else if (step.type === "scale") {
      var btns = [1, 2, 3, 4, 5].map(function (v) {
        return '<label class="scale-btn"><input type="radio" name="value" value="' + v + '" required' + (String(saved.value) === String(v) ? " checked" : "") + "><span>" + v + "</span></label>";
      }).join("");
      inner = '<h1 class="page-title page-title-sm">' + esc(step.prompt) + "</h1>" +
        '<form id="js-step-form" class="form-stack"><div><div class="scale-group">' + btns + "</div>" +
        '<div class="scale-labels"><span>1 &middot; ' + esc(step.min_label) + "</span><span>5 &middot; " + esc(step.max_label) + "</span></div></div>" +
        '<button type="submit" class="btn btn-primary btn-block">Continue &rarr;</button></form>';
    } else if (step.type === "quiz") {
      var quizOpts = step._shuffled || step.options.slice().sort(function () { return Math.random() - 0.5; });
      step._shuffled = quizOpts;
      inner = '<span class="pill pill-lavender">Quick check</span>' +
        '<h1 class="page-title page-title-sm">' + esc(step.prompt) + "</h1>" +
        '<div id="js-quiz-area"><form id="js-step-form" class="form-stack"><div class="option-list">' +
        quizOpts.map(function (o) {
          return '<label class="option-card"><input type="radio" name="value" value="' + esc(o.id) + '" required><span>' + esc(o.label) + "</span></label>";
        }).join("") +
        '</div><button type="submit" class="btn btn-primary btn-block">Check answer</button></form></div>';
    }

    return demoBanner(st) +
      '<div class="step-bar"><a href="' + backHref + '" class="icon-circle" aria-label="Previous step">&larr;</a>' +
      '<progress class="step-progress" value="' + (stepNum + 1) + '" max="' + steps.length + '"></progress>' +
      '<span class="field-hint">' + (stepNum + 1) + " / " + steps.length + "</span></div>" +
      '<div class="card card-lg step-card">' + inner + "</div>";
  }

  function renderResult(st, runId) {
    renderNav(st, "discover");
    var run = st.runs.find(function (r) { return r.id === runId; });
    if (!run) return '<div class="card"><p class="m-0">Result not found.</p></div>';
    var act = CONTENT.activities.find(function (a) { return a.slug === run.activity_slug; });
    var outcome = scoreActivity(act.definition, run.answers);
    var recPracs = (outcome.practices || []).map(function (ps) {
      return CONTENT.practices.find(function (p) { return p.slug === ps; });
    }).filter(Boolean);

    var html = demoBanner(st) +
      '<div class="card card-lg step-card text-center">' +
      '<div class="step-art step-art-sage" aria-hidden="true"><svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 20V10"/><path d="M12 12c0-4 3-7 7-7 0 4-3 7-7 7Z"/><path d="M12 14c0-3.5-2.5-6-6-6 0 3.5 2.5 6 6 6Z"/></svg></div>' +
      '<span class="pill pill-sage">A pattern we noticed</span><h1 class="page-title">' + esc(outcome.title) + "</h1>" +
      '<p class="m-0">' + esc(outcome.summary) + "</p>" +
      '<div class="card card-lavender text-left"><div class="eyebrow">Next step</div><p class="m-0">' + esc(outcome.next_step) + "</p></div></div>";

    if (recPracs.length) {
      html += '<section class="section"><h2 class="section-title mb-2">Recommended practices</h2><div class="stack">' +
        recPracs.map(function (p) {
          return '<div class="card card-compact card-sage habit-row"><div><span class="pill pill-sm mb-1">Try this practice</span>' +
            '<div class="card-title">' + esc(p.title) + '</div><div class="card-text">' + p.est_minutes + " min &middot; " + esc(PRAC_LABELS[p.practice_type] || p.practice_type) + "</div></div>" +
            '<a href="#/practise/' + esc(p.slug) + '" class="btn btn-primary btn-sm">Start &rarr;</a></div>';
        }).join("") + "</div></section>";
    }

    if (outcome.habit_suggestion) {
      var activeHabitCount = st.habits.filter(function (h) { return !h.archived_at; }).length;
      html += '<section class="section"><div class="card card-sky"><h2 class="section-title mb-1">Turn this into a small habit</h2>' +
        '<p class="card-text mb-3">Edit the wording or frequency below if you want to track it daily.</p>' +
        (activeHabitCount >= 5
          ? '<div class="alert alert-error" role="status">You already have 5 active habits (maximum). Archive one in Habits before adding another.</div><a href="#/habits" class="btn btn-secondary btn-sm">Review habits &rarr;</a>'
          : '<form id="js-result-habit" class="form-stack">' +
            '<div class="field"><label class="field-label" for="rh_desc">Habit description</label><input class="input" id="rh_desc" maxlength="120" required value="' + esc(outcome.habit_suggestion) + '"></div>' +
            '<div class="field"><label class="field-label" for="rh_tgt">Target days per week</label><select class="select" id="rh_tgt">' +
            [1, 2, 3, 4, 5, 6, 7].map(function (d) { return '<option value="' + d + '"' + (d === 5 ? " selected" : "") + ">" + d + " day" + (d === 1 ? "" : "s") + " a week</option>"; }).join("") +
            '</select></div><button type="submit" class="btn btn-primary">Save habit &rarr;</button></form>') +
        "</div></section>";
    }

    return html + '<div class="mt-2"><a href="#/discover" class="btn btn-secondary btn-block">Continue exploring</a></div>';
  }

  function renderPractiseList(st) {
    renderNav(st, "practise");
    return demoBanner(st) +
      '<div class="page-head"><h1 class="page-title">Practise</h1><p class="page-sub">Short, practical exercises you can complete in 2 to 5 minutes.</p></div>' +
      '<div class="grid-2">' + CONTENT.practices.map(function (p) {
        return '<article class="card card-lavender card-flex"><div>' +
          '<div class="inline-row jc-between mb-2"><span class="pill">' + esc(PRAC_LABELS[p.practice_type] || p.practice_type) + '</span>' +
          '<span class="field-label">' + p.est_minutes + " min</span></div>" +
          '<h2 class="card-title">' + esc(p.title) + '</h2><p class="card-text">' + esc(p.summary) + "</p></div>" +
          '<div><a href="#/practise/' + esc(p.slug) + '" class="btn btn-primary btn-sm">Start &rarr;</a></div></article>';
      }).join("") + "</div>";
  }

  function renderPracticePlayer(st, slug) {
    renderNav(st, "practise");
    var p = CONTENT.practices.find(function (x) { return x.slug === slug; });
    if (!p) return '<div class="card"><p class="m-0">Practice not found.</p></div>';
    var def = p.definition;
    var body = "";

    if (p.practice_type === "breathing") {
      body = '<div id="breath-stage"><div class="breath-ring" id="breath-ring"><div class="breath-phase" id="breath-phase">Ready</div><div class="breath-timer" id="breath-timer">00:00</div></div>' +
        '<p id="breath-round" class="field-hint mb-2">Round 1 of ' + def.pattern.rounds + "</p>" +
        '<div class="inline-row jc-center"><button type="button" class="btn btn-primary" id="breath-toggle">Start breathing</button>' +
        '<button type="button" class="btn btn-secondary" id="breath-finish">Finish &amp; log</button></div></div>';
    } else if (p.practice_type === "mindfulness") {
      body = '<div id="mind-stage" class="card player-inner"><div class="inline-row jc-between mb-2">' +
        '<span class="pill pill-lavender" id="mind-label">Step 1 of ' + def.steps.length + "</span>" +
        '<span class="breath-timer mind-timer" id="mind-timer">00:' + String(def.steps[0].seconds).padStart(2, "0") + "</span></div>" +
        '<p id="mind-text" class="card-title mb-3">' + esc(def.steps[0].text) + "</p>" +
        '<div class="inline-row"><button type="button" class="btn btn-primary btn-sm" id="mind-toggle">Start timer</button>' +
        '<button type="button" class="btn btn-secondary btn-sm" id="mind-skip">Skip step &rarr;</button></div></div>';
    } else {
      body = '<div id="guided-steps" class="stack player-inner">' +
        def.steps.map(function (s, idx) {
          var inp = s.input === "text"
            ? '<div class="field"><textarea class="textarea js-g-txt" data-sid="' + esc(s.id) + '" maxlength="500" placeholder="Write privately here..."></textarea></div><p class="privacy-note mt-1 m-0">Your response stays private.</p>'
            : (s.input === "scale"
                ? '<div class="scale-group">' + [1, 2, 3, 4, 5].map(function (v) { return '<label class="scale-btn"><input type="radio" name="gs_' + esc(s.id) + '" value="' + v + '"><span>' + v + "</span></label>"; }).join("") + '</div><div class="scale-labels"><span>1 &middot; Not at all</span><span>5 &middot; Very strong</span></div>'
                : '<p class="field-hint m-0">Take a quiet moment with this question before moving on.</p>');
          return '<div class="card js-g-step' + (idx === 0 ? "" : " is-hidden") + '">' +
            '<span class="pill pill-lavender mb-2">Prompt ' + (idx + 1) + " of " + def.steps.length + "</span>" +
            '<h2 class="card-title mb-2">' + esc(s.prompt) + "</h2>" + inp +
            '<div class="inline-row jc-between mt-2">' +
            (idx > 0 ? '<button type="button" class="btn btn-secondary btn-sm js-g-prev">&larr; Back</button>' : "<span></span>") +
            (idx < def.steps.length - 1 ? '<button type="button" class="btn btn-primary btn-sm js-g-next">Next &rarr;</button>' : '<button type="button" class="btn btn-primary btn-sm js-g-done">Complete &rarr;</button>') +
            "</div></div>";
        }).join("") + "</div>";
    }

    var completeForm = '<form id="js-prac-complete" class="card form-stack player-complete is-hidden">' +
      '<div class="step-art step-art-sage" aria-hidden="true"><svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><polyline points="20 6 9 17 4 12"/></svg></div>' +
      '<h2 class="page-title page-title-sm">Well done!</h2><p class="m-0">' + esc(def.closing) + "</p>" +
      '<div class="card card-lavender text-left"><strong>Keep going</strong><p class="card-text mt-1">Small steps create big change.</p></div>' +
      '<div class="field text-left"><span class="field-label">How helpful was this? (optional)</span><div class="scale-group">' +
      [1, 2, 3, 4, 5].map(function (v) { return '<label class="scale-btn"><input type="radio" name="helpfulness" value="' + v + '"><span>' + v + "</span></label>"; }).join("") +
      '</div><div class="scale-labels"><span>1 &middot; Not helpful</span><span>5 &middot; Very helpful</span></div></div>' +
      '<div class="field text-left"><label class="field-label" for="p_note">Optional note</label><textarea class="textarea" id="p_note" maxlength="500" placeholder="Optional private note..."></textarea></div>' +
      '<button type="submit" class="btn btn-primary btn-block">Save &amp; back to Home &rarr;</button></form>';

    return demoBanner(st) +
      '<div class="mb-2"><a href="#/practise" class="text-link">&larr; Back to Practise</a></div>' +
      '<div class="player-canvas"><span class="pill mb-2">' + esc(PRAC_LABELS[p.practice_type] || p.practice_type) + " &middot; " + p.est_minutes + " min</span>" +
      '<h1 class="page-title">' + esc(p.title) + '</h1><p class="page-sub mb-3">' + esc(def.intro) + "</p>" +
      body + completeForm + "</div>";
  }

  function renderHabits(st) {
    renderNav(st, "habits");
    var today = todayStr();
    var wkStart = weekStartFor(today);
    var active = st.habits.filter(function (h) { return !h.archived_at; });
    var recent = [0, 1, 2, 3].map(function (off) {
      var ds = addDays(today, -off);
      return { date: ds, label: off === 0 ? "Today" : (off === 1 ? "Yesterday" : ds) };
    });

    var listHtml = active.length
      ? '<div class="stack">' + active.map(function (h) {
          var thisWk = st.checkins.filter(function (c) { return c.habit_id === h.id && c.local_date >= wkStart && c.status === "done"; }).length;
          return '<article class="card"><div class="habit-row habit-row-top"><div class="habit-meta">' +
            '<h2 class="card-title mb-1">' + esc(h.description) + "</h2>" +
            '<div class="inline-row"><span class="pill pill-sky">Target: ' + h.target_per_week + 'x / week</span><span class="pill pill-sage">This week: ' + thisWk + " / " + h.target_per_week + "</span></div></div>" +
            '<button type="button" class="btn btn-secondary btn-sm js-h-arch" data-hid="' + h.id + '">Archive</button></div>' +
            '<div class="habit-days-box"><div class="field-label mb-2">Check-ins (today &amp; last 3 days)</div><div class="stack stack-sm">' +
            recent.map(function (d) {
              var c = st.checkins.find(function (x) { return x.habit_id === h.id && x.local_date === d.date; });
              var badge = c
                ? (c.status === "done" ? '<span class="pill pill-sage">Done</span>' : '<span class="pill pill-peach">Missed' + (c.miss_reason ? " (" + esc(c.miss_reason) + ")" : "") + "</span>")
                : '<span class="pill">Not logged</span>';
              return '<div class="habit-row habit-day-row"><div class="inline-row"><strong>' + esc(d.label) + '</strong><span class="field-hint">' + esc(d.date) + "</span>" + badge + "</div>" +
                '<div class="habit-actions">' +
                '<button type="button" class="btn ' + (c && c.status === "done" ? "btn-primary" : "btn-secondary") + ' btn-sm js-h-chk" data-hid="' + h.id + '" data-date="' + d.date + '" data-st="done">Done</button>' +
                '<select class="select select-compact js-h-reason" data-hid="' + h.id + '" data-date="' + d.date + '"><option value="">Reason (optional)</option>' +
                MISS_REASONS.map(function (mr) { return '<option value="' + mr[0] + '"' + (c && c.miss_reason === mr[0] ? " selected" : "") + ">" + mr[1] + "</option>"; }).join("") +
                "</select>" +
                '<button type="button" class="btn ' + (c && c.status === "missed" ? "btn-soft" : "btn-secondary") + ' btn-sm js-h-chk" data-hid="' + h.id + '" data-date="' + d.date + '" data-st="missed">Missed</button>' +
                "</div></div>";
            }).join("") + "</div></div></article>";
        }).join("") + "</div>"
      : '<div class="card card-sky"><p class="m-0"><strong>You haven\'t added a habit yet.</strong></p><p class="card-text mt-1">Pick one tiny, realistic step below.</p></div>';

    var addHtml = active.length >= 5
      ? '<p class="field-hint m-0">You already have 5 active habits (maximum). Archive one above before adding another.</p>'
      : '<form id="js-habit-add" class="form-stack"><div class="field"><label class="field-label" for="h_desc">What is the habit?</label>' +
        '<input class="input" id="h_desc" maxlength="120" required placeholder="e.g. Two minutes of breathing before studying"></div>' +
        '<div class="field"><label class="field-label" for="h_tgt">Target days per week</label><select class="select" id="h_tgt">' +
        [1, 2, 3, 4, 5, 6, 7].map(function (d) { return '<option value="' + d + '"' + (d === 5 ? " selected" : "") + ">" + d + " day" + (d === 1 ? "" : "s") + " / week</option>"; }).join("") +
        '</select></div><button type="submit" class="btn btn-primary">Create habit &rarr;</button></form>';

    return demoBanner(st) +
      '<div class="page-head"><h1 class="page-title">Your habits</h1><p class="page-sub">Track up to 5 small daily habits. Honest check-ins — including misses — show what really works.</p></div>' +
      listHtml +
      '<section class="section"><div class="card"><h2 class="section-title mb-2">Add a new habit</h2>' + addHtml + "</div></section>";
  }

  function renderWeekly(st) {
    renderNav(st, "weekly");
    var wkStart = weekStartFor(todayStr());
    var ex = st.weekly.find(function (w) { return w.week_start === wkStart; });
    return demoBanner(st) +
      '<div class="page-head"><span class="pill pill-lavender mb-2">Week of ' + wkStart + '</span><h1 class="page-title">Weekly check-in</h1>' +
      '<p class="page-sub">A 30-second note on your week. You can update this any time until Sunday.</p></div>' +
      '<div class="card"><form id="js-weekly-form" class="form-stack">' +
      '<div class="field"><span class="field-label">Confidence managing your focus &amp; habits this week?</span><div class="scale-group">' +
      [1, 2, 3, 4, 5].map(function (v) { return '<label class="scale-btn"><input type="radio" name="conf" value="' + v + '" required' + (ex && ex.confidence === v ? " checked" : "") + "><span>" + v + "</span></label>"; }).join("") +
      '</div><div class="scale-labels"><span>1 &middot; Low</span><span>5 &middot; Very confident</span></div></div>' +
      '<label class="check-row"><input type="checkbox" id="w_exam"' + (ex && ex.exam_week ? " checked" : "") + '><span><strong>This is an exam or major deadline week</strong><br><span class="field-hint">Helps explain dips on your 8-week chart.</span></span></label>' +
      '<div class="field"><label class="field-label" for="w_screen">Optional: average daily phone screen time (minutes)</label><input class="input" id="w_screen" type="number" min="0" max="1440" value="' + (ex && ex.screen_minutes != null ? ex.screen_minutes : "") + '" placeholder="e.g. 210"></div>' +
      '<button type="submit" class="btn btn-primary btn-block">Save weekly check-in &rarr;</button></form></div>';
  }

  function renderProgress(st, queryParams) {
    renderNav(st, "progress");
    var today = todayStr();
    var wkStart = weekStartFor(today);
    var wkEnd = addDays(wkStart, 6);

    var pDates = {};
    st.practiceLogs.forEach(function (l) { if (l.local_date >= wkStart && l.local_date <= wkEnd) pDates[l.local_date] = true; });
    st.checkins.forEach(function (c) { if (c.status === "done" && c.local_date >= wkStart && c.local_date <= wkEnd) pDates[c.local_date] = true; });
    var practiceDaysWeek = Object.keys(pDates).length;

    var secWeek = st.practiceLogs.reduce(function (acc, l) {
      return acc + (l.local_date >= wkStart && l.local_date <= wkEnd ? l.duration_sec : 0);
    }, 0);
    var minWeek = Math.round(secWeek / 60);

    var habits = st.habits.filter(function (h) { return !h.archived_at; });
    if (!habits.length) habits = st.habits.slice();
    var selId = queryParams.habit_id ? Number(queryParams.habit_id) : (habits[0] ? habits[0].id : null);
    var selHabit = habits.find(function (h) { return h.id === selId; }) || habits[0] || null;
    var q = (queryParams.q || "").trim();

    var consistencyPct = null;
    var curWeekPct = null;
    var weeksOnTarget = 0;
    var chartWeeks = [];

    if (selHabit) {
      var curWkIdx = Math.max(1, Math.floor(daysBetween(selHabit.started_on, today) / 7) + 1);
      var doneByWk = {};
      st.checkins.forEach(function (c) {
        if (c.habit_id === selHabit.id && c.status === "done") {
          var wi = Math.floor(daysBetween(selHabit.started_on, c.local_date) / 7) + 1;
          if (wi >= 1) doneByWk[wi] = (doneByWk[wi] || 0) + 1;
        }
      });
      var examStarts = {};
      st.weekly.forEach(function (w) { if (w.exam_week) examStarts[w.week_start] = true; });

      var rates = [];
      for (var w = 1; w < curWkIdx; w++) {
        rates.push(Math.min(doneByWk[w] || 0, selHabit.target_per_week) / selHabit.target_per_week);
      }
      if (rates.length) consistencyPct = Math.round((rates.reduce(function (a, b) { return a + b; }, 0) / rates.length) * 100);
      curWeekPct = Math.round((Math.min(doneByWk[curWkIdx] || 0, selHabit.target_per_week) / selHabit.target_per_week) * 100);
      for (var rIdx = rates.length - 1; rIdx >= 0; rIdx--) {
        if (rates[rIdx] >= 1) weeksOnTarget++; else break;
      }

      var startIdx = curWkIdx <= 8 ? 1 : curWkIdx - 7;
      for (var cw = startIdx; cw < startIdx + 8; cw++) {
        var dn = doneByWk[cw] || 0;
        var rt = cw <= curWkIdx ? Math.min(dn, selHabit.target_per_week) / selHabit.target_per_week : 0;
        var isEx = false;
        if (cw <= curWkIdx) {
          var ws = addDays(selHabit.started_on, (cw - 1) * 7);
          for (var off = 0; off < 7; off++) {
            if (examStarts[weekStartFor(addDays(ws, off))]) isEx = true;
          }
        }
        chartWeeks.push({ week_index: cw, done_count: dn, target: selHabit.target_per_week, rate: rt, is_exam_week: isEx });
      }
    }

    var chartHtml = "";
    if (selHabit && chartWeeks.length) {
      var bars = chartWeeks.map(function (wk, idx) {
        var x = 48 + idx * 52;
        var bh = Math.round(wk.rate * 120);
        var y = 150 - bh;
        return "<g>" +
          (wk.week_index === 7 ? '<rect x="' + (x - 4) + '" y="22" width="40" height="134" rx="8" fill="none" stroke="var(--ink)" stroke-width="1.8" stroke-dasharray="4 2"/><text x="' + (x + 16) + '" y="16" font-size="10" font-weight="700" text-anchor="middle" fill="var(--ink)">Wk 7</text>' : "") +
          '<rect x="' + x + '" y="' + y + '" width="32" height="' + (bh > 2 ? bh : 2) + '" rx="8" fill="' + (wk.rate >= 1 ? "var(--bar-target)" : "var(--bar-partial)") + '"' + (wk.is_exam_week ? ' stroke="var(--ink)" stroke-width="1.5"' : "") + "/>" +
          '<text x="' + (x + 16) + '" y="170" font-size="11" font-weight="600" text-anchor="middle" fill="var(--ink)">W' + wk.week_index + "</text>" +
          (wk.is_exam_week ? '<text x="' + (x + 16) + '" y="186" font-size="10" font-weight="600" text-anchor="middle" fill="var(--muted)">Exam</text>' : "") +
          "</g>";
      }).join("");

      chartHtml = '<svg class="chart-svg" viewBox="0 0 480 210" role="img" aria-label="8-week consistency chart">' +
        '<line x1="36" y1="30" x2="464" y2="30" stroke="var(--border)" stroke-dasharray="3 3"/>' +
        '<line x1="36" y1="90" x2="464" y2="90" stroke="var(--border)" stroke-dasharray="3 3"/>' +
        '<line x1="36" y1="150" x2="464" y2="150" stroke="var(--border)"/>' +
        '<text x="6" y="34" font-size="11" fill="var(--muted)">100%</text><text x="12" y="94" font-size="11" fill="var(--muted)">50%</text><text x="18" y="154" font-size="11" fill="var(--muted)">0%</text>' +
        bars + "</svg>" +
        '<details class="mt-2"><summary class="chart-summary">View weekly values table</summary><div class="table-wrap mt-1"><table class="table"><thead><tr><th>Week</th><th>Done / Target</th><th>Rate</th><th>Context</th></tr></thead><tbody>' +
        chartWeeks.map(function (wk) {
          return "<tr><td>Week " + wk.week_index + (wk.week_index === 7 ? " (Checkpoint)" : "") + "</td><td>" + wk.done_count + " / " + wk.target + "</td><td>" + Math.round(wk.rate * 100) + "%</td><td>" + (wk.is_exam_week ? "Exam week" : "Regular") + "</td></tr>";
        }).join("") + "</tbody></table></div></details>";
    } else {
      chartHtml = '<div class="mt-1"><p class="mb-2 m-0">No habit check-ins to chart yet.</p><a href="#/habits" class="btn btn-primary btn-sm">Add a habit &rarr;</a></div>';
    }

    var fourWeeksAgo = addDays(today, -27);
    var byType = {};
    st.practiceLogs.forEach(function (l) {
      if (l.local_date >= fourWeeksAgo) {
        var p = CONTENT.practices.find(function (x) { return x.slug === l.practice_slug; });
        var pt = p ? p.practice_type : "breathing";
        if (!byType[pt]) byType[pt] = { sessions: 0, sec: 0 };
        byType[pt].sessions += 1;
        byType[pt].sec += l.duration_sec;
      }
    });
    var typeRows = Object.keys(byType);

    var rated = st.practiceLogs.filter(function (l) { return l.helpfulness != null; }).slice().reverse().slice(0, 6);

    var reflections = [];
    st.runs.forEach(function (r) {
      var act = CONTENT.activities.find(function (a) { return a.slug === r.activity_slug; });
      if (!act) return;
      var byId = {};
      act.definition.steps.forEach(function (s) { byId[s.id] = s; });
      (r.answers || []).forEach(function (ans) {
        var s = byId[ans.step_id];
        if (!s) return;
        if (s.type === "reflect" && ans.value) reflections.push({ date: r.local_date, title: act.title, prompt: s.prompt, answer: ans.value });
        if (s.type === "choice" && ans.reflections) {
          (s.reflect || []).forEach(function (rp) {
            if (ans.reflections[rp.id]) reflections.push({ date: r.local_date, title: act.title, prompt: rp.prompt, answer: ans.reflections[rp.id] });
          });
        }
      });
    });
    st.practiceLogs.forEach(function (l) {
      if (!l.responses) return;
      var p = CONTENT.practices.find(function (x) { return x.slug === l.practice_slug; });
      if (!p) return;
      var pMap = {};
      (p.definition.steps || []).forEach(function (s) { if (s.id) pMap[s.id] = s.prompt; });
      Object.keys(l.responses).forEach(function (k) {
        if (typeof l.responses[k] === "string" && l.responses[k].trim()) {
          reflections.push({ date: l.local_date, title: p.title, prompt: k === "note" ? "Personal note" : (pMap[k] || k), answer: l.responses[k] });
        }
      });
    });
    reflections.sort(function (a, b) { return b.date.localeCompare(a.date); });
    if (q) {
      var ql = q.toLowerCase();
      reflections = reflections.filter(function (r) {
        return r.title.toLowerCase().indexOf(ql) !== -1 || r.prompt.toLowerCase().indexOf(ql) !== -1 || r.answer.toLowerCase().indexOf(ql) !== -1;
      });
    }

    return demoBanner(st) +
      '<div class="page-head"><h1 class="page-title">Your progress</h1><p class="page-sub">Your personal 8-week view — consistency matters more than unbroken streaks.</p></div>' +
      '<section class="grid-3">' +
      '<div class="card card-lime"><div class="stat-value">' + practiceDaysWeek + ' / 7</div><div class="stat-label">Practice days this week</div></div>' +
      '<div class="card card-sage"><div class="stat-value">' + (consistencyPct != null ? consistencyPct + "%" : "&mdash;") + '</div><div class="stat-label">Habit consistency' + (selHabit && curWeekPct != null ? '<span class="stat-sub">This week: ' + curWeekPct + "% &middot; " + weeksOnTarget + " wk" + (weeksOnTarget === 1 ? "" : "s") + " on target</span>" : "") + "</div></div>" +
      '<div class="card card-peach"><div class="stat-value">' + minWeek + ' min</div><div class="stat-label">Practised this week</div></div>' +
      "</section>" +
      '<section class="section"><div class="card"><div class="section-head section-head-stack"><div><h2 class="section-title">8-week habit consistency</h2><p class="field-hint mt-1 m-0">Week 7 is outlined as a long-term checkpoint. Exam weeks carry an Exam label and accent border.</p></div>' +
      (habits.length ? '<select class="select select-compact" id="js-habit-sel">' + habits.map(function (h) { return '<option value="' + h.id + '"' + (selHabit && selHabit.id === h.id ? " selected" : "") + ">" + esc(h.description) + "</option>"; }).join("") + "</select>" : "") +
      "</div>" + chartHtml + "</div></section>" +
      '<section class="section grid-2"><div class="card"><h2 class="section-title mb-2">Practice minutes (last 4 weeks)</h2>' +
      (typeRows.length ? '<div class="table-wrap"><table class="table"><thead><tr><th>Type</th><th>Sessions</th><th>Minutes</th></tr></thead><tbody>' + typeRows.map(function (pt) { return "<tr><td>" + esc(PRAC_LABELS[pt] || pt) + "</td><td>" + byType[pt].sessions + "</td><td>" + Math.round(byType[pt].sec / 60) + " min</td></tr>"; }).join("") + "</tbody></table></div>" : '<p class="mb-2 m-0">No practice sessions logged in the last 4 weeks.</p><a href="#/practise" class="btn btn-primary btn-sm">Try a practice &rarr;</a>') +
      '</div><div class="card card-lavender"><h2 class="section-title mb-2">Helpfulness trend</h2>' +
      (rated.length ? '<ul class="list-clean">' + rated.map(function (it) { var p = CONTENT.practices.find(function (x) { return x.slug === it.practice_slug; }); return "<li><strong>" + esc(it.local_date) + "</strong> &middot; " + esc(p ? p.title : it.practice_slug) + ": " + it.helpfulness + " / 5</li>"; }).join("") + "</ul>" : '<p class="mb-2 m-0">Rate how helpful a practice feels after completing it.</p><a href="#/practise" class="btn btn-secondary btn-sm">Open Practise &rarr;</a>') +
      "</div></section>" +
      '<section class="section"><div class="card"><div class="section-head section-head-stack"><div><h2 class="section-title">Private reflection history</h2><p class="field-hint mt-1 m-0">' + (st.user && st.user.is_demo ? "Simulated demo entries and personal reflections — private to this browser." : "Only visible to you. Searchable by keyword.") + "</p></div>" +
      '<form id="js-ref-search" class="search-row"><input class="input search-input" id="js-ref-q" type="search" value="' + esc(q) + '" placeholder="Search reflections..."><button type="submit" class="btn btn-secondary btn-sm">Filter</button></form></div>' +
      (reflections.length ? '<div class="stack mt-2">' + reflections.map(function (r) { return '<div class="card-soft-box"><div class="inline-row jc-between mb-1"><strong>' + esc(r.title) + '</strong><span class="field-hint">' + esc(r.date) + '</span></div><div class="field-hint mb-1">' + esc(r.prompt) + '</div><p class="m-0">' + esc(r.answer) + "</p></div>"; }).join("") + "</div>" : '<div class="mt-1"><p class="mb-2 m-0">No matching reflections yet.</p><a href="#/discover" class="btn btn-primary btn-sm">Explore an activity &rarr;</a></div>') +
      "</div></section>";
  }

  function renderProfile(st) {
    renderNav(st, "profile");
    return demoBanner(st) +
      '<div class="page-head"><h1 class="page-title">Profile &amp; privacy</h1><p class="page-sub">Manage your nickname, study year, research opt-in, or reset local data.</p></div>' +
      '<div class="stack"><div class="card"><form id="js-prof-form" class="form-stack">' +
      '<div class="field"><span class="field-label">Username</span><input class="input" value="' + esc(st.user.username) + '" disabled></div>' +
      '<div class="field"><label class="field-label" for="p_nick">Nickname</label><input class="input" id="p_nick" required maxlength="40" value="' + esc(st.user.nickname) + '"></div>' +
      '<label class="check-row"><input type="checkbox" id="p_res"' + (st.user.consent_research ? " checked" : "") + '><span><strong>Include my de-identified counts in InspireMinds pilot research</strong></span></label>' +
      '<button type="submit" class="btn btn-primary">Save changes</button></form></div>' +
      '<div class="card card-danger"><h2 class="section-title mb-1">Reset / delete my local data</h2><p class="field-hint mb-2 m-0">Clears all runs, reflections, practice logs, and habits stored in this browser.</p>' +
      '<button type="button" id="js-del-data" class="btn btn-danger">Permanently delete my data</button></div></div>';
  }

  function renderAbout(st) {
    renderNav(st, "about");
    return '<div class="page-head"><h1 class="page-title">About InspireMinds Bloom</h1><p class="page-sub">Self-discovery and daily habit support for college students.</p></div>' +
      '<div class="stack"><div class="card card-peach"><h2 class="section-title mb-1">What this site is (and is not)</h2><p class="m-0"><strong>' + esc(DISCLAIMER) + "</strong></p></div>" +
      '<div class="card" id="helpline"><h2 class="section-title mb-1">Support &amp; helplines</h2><p class="mb-2 m-0">If you are feeling overwhelmed or in distress, please reach out:</p><p class="m-0"><strong>' + esc(HELPLINE) + "</strong></p></div>" +
      '<div class="card"><h2 class="section-title mb-1">Privacy by design</h2><ul class="list-clean">' +
      "<li>No email, phone number, location, or clinical history is collected.</li>" +
      "<li>Your reflection and journal text stays private to you and is excluded from admin views and CSV exports.</li></ul></div></div>";
  }

  function renderSafety(st, nextHash) {
    renderNav(st, "");
    return '<div class="card card-peach card-lg"><span class="pill mb-2">You are not alone</span>' +
      '<h1 class="page-title">Take a moment — support is here</h1>' +
      '<p class="mb-3 m-0">Thank you for sharing honestly. Your entry has been saved privately, and if things feel overwhelming right now, please consider reaching out to someone you trust or talking with a trained counsellor.</p>' +
      '<div class="card mb-3"><h2 class="section-title mb-1">Free, confidential support</h2><p class="m-0"><strong>' + esc(HELPLINE) + "</strong></p></div>" +
      '<a href="' + esc(nextHash || "#/") + '" class="btn btn-primary">I\'m okay to continue later &rarr;</a></div>';
  }

  function renderAdmin(st) {
    renderNav(st, "admin");
    var completedRuns = st.runs.filter(function (r) { return r.completed_at; }).length;
    return '<div class="page-head"><span class="pill pill-lavender mb-2">Administrator console (preview)</span><h1 class="page-title">Aggregate overview</h1>' +
      '<p class="page-sub">Counts only — participant reflection and journal text is private and never shown here.</p></div>' +
      '<section class="grid-3">' +
      '<div class="card card-sage"><div class="stat-value">' + (st.user ? 1 : 0) + '</div><div class="stat-label">Active browser participant</div></div>' +
      '<div class="card card-pink"><div class="stat-value">' + completedRuns + '</div><div class="stat-label">Completed activity runs</div></div>' +
      '<div class="card card-lavender"><div class="stat-value">' + st.practiceLogs.length + '</div><div class="stat-label">Total practice logs</div></div></section>' +
      '<section class="section"><div class="card"><h2 class="section-title mb-2">De-identified CSV export</h2>' +
      '<p class="field-hint mb-2 m-0">Exports only consented non-demo counts with random research_id (no usernames, nicknames, or reflection text).</p>' +
      '<button type="button" id="js-csv-dl" class="btn btn-primary btn-sm">Download sample activity_runs.csv &darr;</button></div></section>';
  }

  function bindRouteEvents(route, st) {
    var tryDemo = document.getElementById("js-try-demo");
    if (tryDemo) {
      tryDemo.addEventListener("click", function () {
        seedDemoState();
        location.hash = "#/";
        render();
      });
    }

    var regForm = document.getElementById("js-reg-form");
    if (regForm) {
      regForm.addEventListener("submit", function (e) {
        e.preventDefault();
        var u = document.getElementById("r_user").value.trim();
        var n = document.getElementById("r_nick").value.trim();
        var y = document.getElementById("r_yr").value;
        var nextSt = defaultState();
        nextSt.user = { id: 1, username: u, nickname: n, year_of_study: y ? Number(y) : null, role: "participant", research_id: "STU" + Math.floor(10000 + Math.random() * 90000), consent_use: false, consent_research: false, is_demo: false, created_at: todayStr() };
        saveState(nextSt);
        location.hash = "#/consent";
      });
    }

    var conForm = document.getElementById("js-consent-form");
    if (conForm) {
      conForm.addEventListener("submit", function (e) {
        e.preventDefault();
        if (!document.getElementById("c_use").checked) return;
        st.user.consent_use = true;
        st.user.consent_research = document.getElementById("c_res").checked;
        saveState(st);
        location.hash = "#/";
      });
    }

    document.querySelectorAll(".js-home-done").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var hid = Number(btn.getAttribute("data-hid"));
        var today = todayStr();
        st.checkins = st.checkins.filter(function (c) { return !(c.habit_id === hid && c.local_date === today); });
        st.checkins.push({ habit_id: hid, local_date: today, status: "done", miss_reason: "" });
        saveState(st);
        render();
      });
    });

    var startBtn = document.getElementById("js-start-act") || document.getElementById("js-start-fresh");
    if (startBtn && route.parts[0] === "discover" && route.parts[1]) {
      startBtn.addEventListener("click", function () {
        var slug = route.parts[1];
        var run = { id: st.nextId++, activity_slug: slug, answers: [], current_step: 0, outcome_id: null, completed_at: null, local_date: todayStr() };
        st.runs.push(run);
        saveState(st);
        location.hash = "#/run/" + run.id + "/step/0";
      });
    }

    if (route.parts[0] === "run" && route.parts[2] === "step") {
      var runId = Number(route.parts[1]);
      var stepNum = Number(route.parts[3]);
      var run = st.runs.find(function (r) { return r.id === runId; });
      var act = run && CONTENT.activities.find(function (a) { return a.slug === run.activity_slug; });
      var step = act && act.definition.steps[stepNum];
      var sf = document.getElementById("js-step-form");
      var rfBox = document.getElementById("inline-reflect-box");

      if (sf && step) {
        if (step.type === "choice" && rfBox) {
          sf.querySelectorAll('input[name="value"]').forEach(function (r) {
            r.addEventListener("change", function () { rfBox.classList.remove("is-hidden"); });
          });
        }
        sf.addEventListener("submit", function (e) {
          e.preventDefault();
          var freeTexts = [];
          if (step.type === "quiz") {
            var chosen = sf.querySelector('input[name="value"]:checked');
            if (!chosen) return;
            var opt = step.options.find(function (o) { return o.id === chosen.value; });
            var ok = !!(opt && opt.correct);
            run.answers = run.answers.filter(function (a) { return a.step_id !== step.id; });
            run.answers.push({ step_id: step.id, value: chosen.value });
            saveState(st);
            var qa = document.getElementById("js-quiz-area");
            qa.innerHTML = '<div class="alert ' + (ok ? "alert-success" : "alert-info") + '" role="status">' +
              "<strong>" + (ok ? "Correct!" : "Not quite — here is the key idea:") + "</strong>" +
              '<p class="m-0">' + esc(step.explanation) + "</p></div>" +
              '<button type="button" id="js-quiz-next" class="btn btn-primary btn-block mt-2">Next &rarr;</button>';
            document.getElementById("js-quiz-next").addEventListener("click", function () {
              if (stepNum + 1 >= act.definition.steps.length) {
                run.completed_at = new Date().toISOString();
                run.outcome_id = scoreActivity(act.definition, run.answers).id;
                saveState(st);
                location.hash = "#/run/" + run.id + "/result";
              } else {
                run.current_step = stepNum + 1;
                saveState(st);
                location.hash = "#/run/" + run.id + "/step/" + (stepNum + 1);
              }
            });
            return;
          }

          var entry = { step_id: step.id, value: "seen" };
          if (step.type === "choice") {
            var ch = sf.querySelector('input[name="value"]:checked');
            if (!ch) return;
            entry.value = ch.value;
            entry.reflections = {};
            (step.reflect || []).forEach(function (rp) {
              var el = document.getElementById("rf_" + rp.id);
              var txt = el ? el.value.trim().slice(0, 500) : "";
              if (txt) { entry.reflections[rp.id] = txt; freeTexts.push(txt); }
            });
          } else if (step.type === "reflect") {
            var rv = document.getElementById("reflect_val").value.trim().slice(0, 500);
            entry.value = rv;
            if (rv) freeTexts.push(rv);
          } else if (step.type === "scale") {
            var sc = sf.querySelector('input[name="value"]:checked');
            if (!sc) return;
            entry.value = Number(sc.value);
          }

          run.answers = run.answers.filter(function (a) { return a.step_id !== step.id; });
          run.answers.push(entry);
          var nextHash;
          if (stepNum + 1 >= act.definition.steps.length) {
            run.completed_at = new Date().toISOString();
            run.outcome_id = scoreActivity(act.definition, run.answers).id;
            nextHash = "#/run/" + run.id + "/result";
          } else {
            run.current_step = stepNum + 1;
            nextHash = "#/run/" + run.id + "/step/" + (stepNum + 1);
          }
          saveState(st);
          if (containsDistress(freeTexts)) {
            st._safetyNext = nextHash;
            saveState(st);
            location.hash = "#/safety";
          } else {
            location.hash = nextHash;
          }
        });
      }
    }

    var rhForm = document.getElementById("js-result-habit");
    if (rhForm) {
      rhForm.addEventListener("submit", function (e) {
        e.preventDefault();
        var activeCount = st.habits.filter(function (h) { return !h.archived_at; }).length;
        if (activeCount >= 5) {
          render();
          return;
        }
        st.habits.unshift({
          id: st.nextId++,
          description: document.getElementById("rh_desc").value.trim().slice(0, 120),
          target_per_week: Number(document.getElementById("rh_tgt").value),
          started_on: todayStr(),
          archived_at: null
        });
        saveState(st);
        location.hash = "#/habits";
      });
    }

    if (route.parts[0] === "practise" && route.parts[1]) {
      var p = CONTENT.practices.find(function (x) { return x.slug === route.parts[1]; });
      var compForm = document.getElementById("js-prac-complete");
      var startedAt = Date.now();
      var reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      var durSec = function () { return Math.max(1, Math.round((Date.now() - startedAt) / 1000)); };

      if (p && p.practice_type === "breathing") {
        var pat = p.definition.pattern;
        var phases = [];
        if (pat.inhale > 0) phases.push({ name: "Breathe in", secs: pat.inhale, cls: "is-inhale" });
        if (pat.hold_in > 0) phases.push({ name: "Hold", secs: pat.hold_in, cls: "" });
        if (pat.exhale > 0) phases.push({ name: "Breathe out", secs: pat.exhale, cls: "is-exhale" });
        if (pat.hold_out > 0) phases.push({ name: "Rest", secs: pat.hold_out, cls: "" });
        var curR = 1, curP = 0, rem = phases[0].secs, runB = false;
        var ring = document.getElementById("breath-ring");
        var phEl = document.getElementById("breath-phase");
        var tmEl = document.getElementById("breath-timer");
        var rdEl = document.getElementById("breath-round");
        var tog = document.getElementById("breath-toggle");
        var fin = document.getElementById("breath-finish");
        var stg = document.getElementById("breath-stage");

        var drawB = function () {
          phEl.textContent = phases[curP].name;
          tmEl.textContent = "00:" + String(Math.max(0, rem)).padStart(2, "0");
          rdEl.textContent = "Round " + curR + " of " + pat.rounds;
          ring.classList.remove("is-inhale", "is-exhale");
          if (!reducedMotion && runB && phases[curP].cls) ring.classList.add(phases[curP].cls);
        };
        var endB = function () {
          clearInterval(activeTimer);
          runB = false;
          stg.classList.add("is-hidden");
          compForm.classList.remove("is-hidden");
        };
        drawB();
        tog.addEventListener("click", function () {
          if (runB) { clearInterval(activeTimer); runB = false; tog.textContent = "Resume"; drawB(); }
          else {
            runB = true; tog.textContent = "Pause"; drawB();
            activeTimer = setInterval(function () {
              rem -= 1;
              if (rem <= 0) {
                curP++;
                if (curP >= phases.length) { curP = 0; curR++; if (curR > pat.rounds) { endB(); return; } }
                rem = phases[curP].secs;
              }
              drawB();
            }, 1000);
          }
        });
        fin.addEventListener("click", endB);
      } else if (p && p.practice_type === "mindfulness") {
        var idx = 0, mRem = p.definition.steps[0].seconds, mRun = false;
        var mStg = document.getElementById("mind-stage");
        var mLbl = document.getElementById("mind-label");
        var mTm = document.getElementById("mind-timer");
        var mTx = document.getElementById("mind-text");
        var mTog = document.getElementById("mind-toggle");
        var mSkp = document.getElementById("mind-skip");
        var nextM = function () {
          idx++;
          if (idx >= p.definition.steps.length) {
            clearInterval(activeTimer);
            mStg.classList.add("is-hidden");
            compForm.classList.remove("is-hidden");
            return;
          }
          mRem = p.definition.steps[idx].seconds;
          mLbl.textContent = "Step " + (idx + 1) + " of " + p.definition.steps.length;
          mTx.textContent = p.definition.steps[idx].text;
          mTm.textContent = "00:" + String(mRem).padStart(2, "0");
        };
        mTog.addEventListener("click", function () {
          if (mRun) { clearInterval(activeTimer); mRun = false; mTog.textContent = "Resume timer"; }
          else {
            mRun = true; mTog.textContent = "Pause timer";
            activeTimer = setInterval(function () {
              mRem--;
              if (mRem <= 0) nextM();
              else mTm.textContent = "00:" + String(mRem).padStart(2, "0");
            }, 1000);
          }
        });
        mSkp.addEventListener("click", nextM);
      } else if (p) {
        var gSteps = document.querySelectorAll(".js-g-step");
        var showG = function (n) { gSteps.forEach(function (el, i) { el.classList.toggle("is-hidden", i !== n); }); };
        gSteps.forEach(function (el, i) {
          var nx = el.querySelector(".js-g-next"), pv = el.querySelector(".js-g-prev"), dn = el.querySelector(".js-g-done");
          if (nx) nx.addEventListener("click", function () { showG(i + 1); });
          if (pv) pv.addEventListener("click", function () { showG(i - 1); });
          if (dn) dn.addEventListener("click", function () { el.classList.add("is-hidden"); compForm.classList.remove("is-hidden"); });
        });
      }

      if (compForm && p) {
        compForm.addEventListener("submit", function (e) {
          e.preventDefault();
          var hRad = compForm.querySelector('input[name="helpfulness"]:checked');
          var note = (document.getElementById("p_note").value || "").trim().slice(0, 500);
          var resps = {};
          var freeTexts = [];
          document.querySelectorAll(".js-g-txt").forEach(function (ta) {
            var v = ta.value.trim().slice(0, 500);
            if (v) { resps[ta.getAttribute("data-sid")] = v; freeTexts.push(v); }
          });
          (p.definition.steps || []).forEach(function (s) {
            if (s.input === "scale") {
              var sc = document.querySelector('input[name="gs_' + s.id + '"]:checked');
              if (sc) resps[s.id] = Number(sc.value);
            }
          });
          if (note) { resps.note = note; freeTexts.push(note); }

          st.practiceLogs.push({
            id: st.nextId++,
            practice_slug: p.slug,
            local_date: todayStr(),
            duration_sec: durSec(),
            helpfulness: hRad ? Number(hRad.value) : null,
            responses: Object.keys(resps).length ? resps : null
          });
          saveState(st);
          if (containsDistress(freeTexts)) {
            st._safetyNext = "#/";
            saveState(st);
            location.hash = "#/safety";
          } else {
            location.hash = "#/";
          }
        });
      }
    }

    if (route.parts[0] === "habits") {
      document.querySelectorAll(".js-h-chk").forEach(function (btn) {
        btn.addEventListener("click", function () {
          var hid = Number(btn.getAttribute("data-hid"));
          var ds = btn.getAttribute("data-date");
          var status = btn.getAttribute("data-st");
          var sel = document.querySelector('.js-h-reason[data-hid="' + hid + '"][data-date="' + ds + '"]');
          var reason = status === "missed" && sel ? sel.value : "";
          st.checkins = st.checkins.filter(function (c) { return !(c.habit_id === hid && c.local_date === ds); });
          st.checkins.push({ habit_id: hid, local_date: ds, status: status, miss_reason: reason });
          saveState(st);
          render();
        });
      });
      document.querySelectorAll(".js-h-arch").forEach(function (btn) {
        btn.addEventListener("click", function () {
          var hid = Number(btn.getAttribute("data-hid"));
          var h = st.habits.find(function (x) { return x.id === hid; });
          if (h) h.archived_at = new Date().toISOString();
          saveState(st);
          render();
        });
      });
      var hAdd = document.getElementById("js-habit-add");
      if (hAdd) {
        hAdd.addEventListener("submit", function (e) {
          e.preventDefault();
          st.habits.unshift({
            id: st.nextId++,
            description: document.getElementById("h_desc").value.trim().slice(0, 120),
            target_per_week: Number(document.getElementById("h_tgt").value),
            started_on: todayStr(),
            archived_at: null
          });
          saveState(st);
          render();
        });
      }
    }

    var wf = document.getElementById("js-weekly-form");
    if (wf) {
      wf.addEventListener("submit", function (e) {
        e.preventDefault();
        var c = wf.querySelector('input[name="conf"]:checked');
        if (!c) return;
        var wkStart = weekStartFor(todayStr());
        var smRaw = document.getElementById("w_screen").value.trim();
        st.weekly = st.weekly.filter(function (w) { return w.week_start !== wkStart; });
        st.weekly.push({
          week_start: wkStart,
          confidence: Number(c.value),
          exam_week: document.getElementById("w_exam").checked,
          screen_minutes: smRaw ? Number(smRaw) : null
        });
        saveState(st);
        location.hash = "#/progress";
      });
    }

    var hSel = document.getElementById("js-habit-sel");
    if (hSel) {
      hSel.addEventListener("change", function () {
        location.hash = "#/progress?habit_id=" + encodeURIComponent(hSel.value);
      });
    }
    var rSearch = document.getElementById("js-ref-search");
    if (rSearch) {
      rSearch.addEventListener("submit", function (e) {
        e.preventDefault();
        var q = document.getElementById("js-ref-q").value.trim();
        location.hash = "#/progress" + (q ? "?q=" + encodeURIComponent(q) : "");
      });
    }

    var pf = document.getElementById("js-prof-form");
    if (pf) {
      pf.addEventListener("submit", function (e) {
        e.preventDefault();
        st.user.nickname = document.getElementById("p_nick").value.trim().slice(0, 40);
        st.user.consent_research = document.getElementById("p_res").checked;
        saveState(st);
        render();
      });
    }
    var dd = document.getElementById("js-del-data");
    if (dd) {
      dd.addEventListener("click", function () {
        saveState(defaultState());
        location.hash = "#/";
        render();
      });
    }

    var csvBtn = document.getElementById("js-csv-dl");
    if (csvBtn) {
      csvBtn.addEventListener("click", function () {
        var rows = ["research_id,activity_slug,local_date,completed,outcome_id"];
        if (st.user && st.user.consent_research && !st.user.is_demo) {
          st.runs.forEach(function (r) {
            rows.push([st.user.research_id, r.activity_slug, r.local_date, r.completed_at ? 1 : 0, r.outcome_id || ""].join(","));
          });
        }
        var blob = new Blob([rows.join("\n") + "\n"], { type: "text/csv;charset=utf-8" });
        var a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "activity_runs.csv";
        a.click();
      });
    }
  }

  function parseRoute() {
    var raw = (location.hash || "#/").replace(/^#\/?/, "");
    var split = raw.split("?");
    var parts = split[0] ? split[0].split("/").filter(Boolean) : [];
    var query = {};
    if (split[1]) {
      split[1].split("&").forEach(function (kv) {
        var p = kv.split("=");
        if (p[0]) query[decodeURIComponent(p[0])] = decodeURIComponent(p[1] || "");
      });
    }
    return { parts: parts, query: query };
  }

  function render() {
    clearInterval(activeTimer);
    activeTimer = null;
    closeDrawer();

    var st = loadState();
    var route = parseRoute();
    var p0 = route.parts[0] || "";
    var root = document.getElementById("app-root");

    if (!st.user && p0 !== "" && p0 !== "register" && p0 !== "about" && p0 !== "admin") {
      location.hash = "#/";
      return;
    }
    if (st.user && !st.user.consent_use && p0 !== "consent" && p0 !== "about" && p0 !== "admin") {
      location.hash = "#/consent";
      return;
    }

    var html = "";
    if (p0 === "") html = st.user ? renderHome(st) : renderLanding(st);
    else if (p0 === "register") html = renderRegister(st);
    else if (p0 === "consent") html = renderConsent(st);
    else if (p0 === "discover" && route.parts[1]) html = renderIntro(st, route.parts[1]);
    else if (p0 === "discover") html = renderDiscover(st);
    else if (p0 === "run" && route.parts[2] === "step") html = renderStep(st, Number(route.parts[1]), Number(route.parts[3]));
    else if (p0 === "run" && route.parts[2] === "result") html = renderResult(st, Number(route.parts[1]));
    else if (p0 === "practise" && route.parts[1]) html = renderPracticePlayer(st, route.parts[1]);
    else if (p0 === "practise") html = renderPractiseList(st);
    else if (p0 === "habits") html = renderHabits(st);
    else if (p0 === "weekly") html = renderWeekly(st);
    else if (p0 === "progress") html = renderProgress(st, route.query);
    else if (p0 === "profile") html = renderProfile(st);
    else if (p0 === "about") html = renderAbout(st);
    else if (p0 === "safety") html = renderSafety(st, st._safetyNext || "#/");
    else if (p0 === "admin") html = renderAdmin(st);
    else html = renderHome(st);

    root.innerHTML = html;
    bindRouteEvents(route, st);
    window.scrollTo(0, 0);
  }

  function initHeader() {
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
    var saved = "light";
    try { saved = localStorage.getItem("im-theme") || "light"; } catch (e) {}
    applyTheme(saved);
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
        var exp = menuBtn.getAttribute("aria-expanded") === "true";
        menuBtn.setAttribute("aria-expanded", String(!exp));
        mobileNav.classList.toggle("is-open", !exp);
      });
    }
  }

  function loadSeedAndBoot() {
    var actFiles = [
      "./seed/activities/night_before_exam.json",
      "./seed/activities/phone_pickup_moments.json",
      "./seed/activities/habit_loops_quiz.json"
    ];
    var pracFiles = [
      "./seed/practices/calming_breath.json",
      "./seed/practices/five_senses_pause.json",
      "./seed/practices/notice_pause.json",
      "./seed/practices/release_pressure.json",
      "./seed/practices/name_it_reframe.json",
      "./seed/practices/evening_journal.json",
      "./seed/practices/phone_trigger_journal.json"
    ];
    var j = function (u) { return fetch(u).then(function (r) { return r.json(); }); };

    Promise.all([
      j("./seed/topics.json"),
      Promise.all(actFiles.map(j)),
      Promise.all(pracFiles.map(j))
    ]).then(function (res) {
      CONTENT.topics = res[0];
      CONTENT.activities = res[1];
      CONTENT.practices = res[2];
      window.addEventListener("hashchange", render);
      render();
    });
  }

  initHeader();
  loadSeedAndBoot();
})();
