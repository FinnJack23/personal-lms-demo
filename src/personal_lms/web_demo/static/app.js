(() => {
  "use strict";

  const state = {
    data: null,
    surface: "learner", // "learner" | "admin"
    learnerTab: "study",
    adminTab: "profile",
    activeTopic: "ccna-2.2",
    activePhase: "baseline",
    questionIndex: 0,
    activeTemplate: null,
    paceDismissed: false,
  };

  const QUICK_LAB_STEPS = [
    { label: "1. enable", cmd: "enable" },
    { label: "2. show int trunk (SW2)", cmd: "show interfaces trunk" },
    { label: "3. show switchport (SW2)", cmd: "show interface gi0/1 switchport" },
    { label: "4. connect lab-sw1", cmd: "connect lab-sw1" },
    { label: "5. show int trunk (SW1)", cmd: "show interfaces trunk" },
    { label: "6. show switchport (SW1)", cmd: "show interface gi0/1 switchport" },
    { label: "7. connect lab-sw2", cmd: "connect lab-sw2" },
    { label: "8. conf t", cmd: "configure terminal" },
    { label: "9. interface gi0/1", cmd: "interface gi0/1" },
    { label: "10. add vlan 20", cmd: "switchport trunk allowed vlan add 20" },
    { label: "11. native vlan 99", cmd: "switchport trunk native vlan 99" },
    { label: "12. end", cmd: "end" },
    { label: "13. post-check trunk", cmd: "show interfaces trunk" },
    { label: "14. post-check switchport", cmd: "show interface gi0/1 switchport" },
    { label: "15. diagnose native", cmd: "diagnose native-vlan-mismatch device=lab-sw2 interface=gi0/1 expected=99" },
    { label: "16. diagnose vlan 20", cmd: "diagnose allowed-vlan-omission device=lab-sw2 interface=gi0/1 vlan=20" },
    { label: "17. submit rationale", cmd: "submit rationale endpoint-agreement,allowed-set-end-to-end" },
    { label: "18. submit solution", cmd: "submit solution" },
  ];

  function $(id) {
    return document.getElementById(id);
  }

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showStatus(msg, kind = "ok") {
    const el = $("status-banner");
    el.textContent = msg;
    el.className = `status-banner ${kind}`;
    el.hidden = false;
  }

  function clearStatus() {
    const el = $("status-banner");
    el.hidden = true;
  }

  async function api(url, opts = {}) {
    const res = await fetch(url, {
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const err = await res.json();
        if (err && err.detail) detail = err.detail;
      } catch (_) {
        // ignore JSON parse error
      }
      throw new Error(detail);
    }
    return res.json();
  }

  function switchSurface(surface) {
    state.surface = surface;
    const isAdmin = surface === "admin";
    $("learner-header").hidden = isAdmin;
    $("learner-surface").hidden = isAdmin;
    $("admin-header").hidden = !isAdmin;
    $("admin-surface").hidden = !isAdmin;
    clearStatus();
    if (isAdmin) {
      renderAdminAll();
      switchAdminTab(state.adminTab);
    } else {
      renderLearnerAll();
      switchLearnerTab(state.learnerTab);
    }
  }

  function switchLearnerTab(tabId) {
    state.learnerTab = tabId;
    document.querySelectorAll("[data-ltab]").forEach((btn) => {
      const selected = btn.dataset.ltab === tabId;
      btn.classList.toggle("active", selected);
      btn.setAttribute("aria-selected", selected ? "true" : "false");
    });
    ["study", "practice", "lab", "notes"].forEach((id) => {
      $(`lpanel-${id}`).hidden = id !== tabId;
    });
  }

  function switchAdminTab(tabId) {
    state.adminTab = tabId;
    document.querySelectorAll("[data-atab]").forEach((btn) => {
      const selected = btn.dataset.atab === tabId;
      btn.classList.toggle("active", selected);
      btn.setAttribute("aria-selected", selected ? "true" : "false");
    });
    ["profile", "grounding", "router", "arch"].forEach((id) => {
      $(`apanel-${id}`).hidden = id !== tabId;
    });
  }

  // =========================================================================
  // SURFACE 1: LEARNER-FIRST HCI RENDERING (ZERO FRAMEWORK JARGON)
  // =========================================================================
  function renderLearnerProgressStrip() {
    const prog = state.data.session.progress;
    const labPassed = prog.lab_passed;
    $("learner-progress-strip").innerHTML = `
      <div class="stat-card">
        <div class="stat-label">Practice Progress</div>
        <div class="stat-value">${prog.baseline_correct} / ${prog.baseline_total} correct</div>
        <div class="stat-sub">${prog.baseline_answered} of ${prog.baseline_total} questions answered</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Switch Lab</div>
        <div class="stat-value">${labPassed ? "Completed" : "Ready to Troubleshoot"}</div>
        <div class="stat-sub">LAB-SW1 &harr; LAB-SW2 802.1Q trunk repair</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Study Pace</div>
        <div class="stat-value">Self-Paced</div>
        <div class="stat-sub">Switch between reading, practice, and CLI anytime</div>
      </div>
    `;
  }

  function renderLearnerTopics() {
    const topics = [
      { id: "ccna-2.2", title: "CCNA 2.2 · 802.1Q Trunking & Native VLAN", meta: "Lesson + 12 practice questions + hands-on switch lab" },
      { id: "build-week-routes", title: "Connected & Local Cisco Routes", meta: "Short lesson + 3 quick concept checks" },
      { id: "github-deep-skills", title: "GitHub Workflow Skills", meta: "Branching, commits, and clean lab documentation" },
    ];
    $("learner-topic-list").innerHTML = topics
      .map(
        (t) => `
      <button type="button" class="track-btn ${state.activeTopic === t.id ? "active" : ""}" data-topic="${t.id}">
        <span class="track-title">${esc(t.title)}</span>
        <span class="track-meta">${esc(t.meta)}</span>
      </button>`
      )
      .join("");

    document.querySelectorAll("[data-topic]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeTopic = btn.dataset.topic;
        renderLearnerTopics();
        renderLearnerLesson();
      });
    });
  }

  function renderLearnerLesson() {
    $("lesson-ccna").hidden = state.activeTopic !== "ccna-2.2";
    $("lesson-routes").hidden = state.activeTopic !== "build-week-routes";
    $("lesson-github").hidden = state.activeTopic !== "github-deep-skills";

    if (state.activeTopic === "build-week-routes") {
      renderBuildWeek();
    } else if (state.activeTopic === "github-deep-skills") {
      $("github-track-content").textContent =
        state.data.study_workflows["github-deep-skills-track.md"] || "Guide unavailable.";
    }
  }

  function renderBuildWeek() {
    const bw = state.data.build_week;
    const results = state.data.session.build_week_results || {};
    $("bw-lesson-box").innerHTML = `
      <div><strong>Goal:</strong> ${esc(bw.learning_objective)}</div>
      <p class="body-text">${esc(bw.lesson)}</p>
      <div class="small muted">Reference: ${bw.citations.map((c) => `${esc(c.title)} (${esc(c.location)})`).join(", ")}</div>
      <div class="gap-alert"><strong>Note:</strong> ${esc((bw.retrieval_gaps || [])[0] || "")}</div>
    `;

    $("bw-questions-container").innerHTML = bw.drill_questions
      .map((q, idx) => {
        const res = results[q.question_id];
        const inputHtml =
          q.answer_choices && q.answer_choices.length
            ? `<div class="option-list">${q.answer_choices
                .map(
                  (c) => `
              <label class="option-label">
                <input type="radio" name="bw-${esc(q.question_id)}" value="${esc(c)}">
                <span>${esc(c)}</span>
              </label>`
                )
                .join("")}</div>`
            : `<textarea id="bw-inp-${esc(q.question_id)}" rows="2" class="item-textarea" placeholder="Summarize connected vs. local Cisco routes..."></textarea>`;

        const fb = res
          ? `<div class="item-feedback ${res.correct ? "ok" : "warn"}"><strong>${res.correct ? "Correct:" : "Take another look:"}</strong> ${esc(res.feedback)}</div>`
          : "";

        return `
          <form class="item-card ${res ? (res.correct ? "correct" : "incorrect") : ""}" data-bw-id="${esc(q.question_id)}" data-has-choices="${q.answer_choices && q.answer_choices.length ? "1" : "0"}">
            <div class="item-meta">
              <span class="tag tag-mono">Check ${idx + 1}</span>
            </div>
            <p class="item-prompt">${esc(q.question_text)}</p>
            ${inputHtml}
            <button type="submit" class="btn btn-primary btn-sm">Check Answer</button>
            ${fb}
          </form>
        `;
      })
      .join("");

    document.querySelectorAll("#bw-questions-container form").forEach((form) => {
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const qid = form.dataset.bwId;
        const hasChoices = form.dataset.hasChoices === "1";
        let answer = "";
        if (hasChoices) {
          const checked = form.querySelector(`input[name="bw-${CSS.escape(qid)}"]:checked`);
          answer = checked ? checked.value : "";
        } else {
          const inp = form.querySelector(`#bw-inp-${CSS.escape(qid)}`);
          answer = inp ? inp.value : "";
        }
        try {
          const out = await api("/api/drill/answer", {
            method: "POST",
            body: JSON.stringify({ track: "build-week-routes", item_id: qid, answer }),
          });
          state.data.session = out.session;
          renderLearnerAll();
        } catch (err) {
          showStatus(`Could not check answer: ${err.message}`, "error");
        }
      });
    });
  }

  function friendlyFeedback(res) {
    if (res.injection_flagged) {
      return "Please enter your networking answer directly — instructions to change scoring cannot be graded.";
    }
    return res.feedback;
  }

  function renderFocusedPractice() {
    const items = state.data.items[state.activePhase] || [];
    if (!items.length) return;
    if (state.questionIndex >= items.length) state.questionIndex = 0;
    if (state.questionIndex < 0) state.questionIndex = items.length - 1;

    const it = items[state.questionIndex];
    const results = state.data.session.item_results || {};
    const res = results[it.item_id];
    const answeredInPhase = items.filter((x) => Boolean(results[x.item_id])).length;
    const pct = Math.round((answeredInPhase / items.length) * 100);

    $("practice-counter").textContent =
      `Question ${state.questionIndex + 1} of ${items.length} · ${answeredInPhase} answered`;
    $("practice-progress-fill").style.width = `${pct}%`;
    $("q-prev-btn").disabled = state.questionIndex === 0;
    $("q-next-btn").disabled = state.questionIndex === items.length - 1;

    // Gentle non-judgmental breather card — never mentions profiling or cognitive tracking
    const cog = state.data.session.orchestrator.cognitive_function;
    const showGentleCard =
      cog.pace_state === "paused_no_judgment" ||
      (!state.paceDismissed && cog.consecutive_misses >= 2);
    $("gentle-pace-card").hidden = !showGentleCard;
    if (cog.pace_state === "paused_no_judgment") {
      $("gentle-pace-text").textContent =
        "Your session is paused right where you left off. Take all the time you need — resume whenever you feel ready, or jump over to the switch console instead.";
    } else {
      $("gentle-pace-text").textContent =
        "No rush and no pressure. Sometimes trying the commands on a switch makes trunking click faster than reading another question — or you can keep going right here.";
    }

    let inputHtml = "";
    if (it.item_type === "single_select") {
      inputHtml = `<div class="option-list">${(it.options || [])
        .map(
          (o) => `
        <label class="option-label">
          <input type="radio" name="ans-${esc(it.item_id)}" value="${esc(o.option_id)}">
          <span><strong>${esc(o.option_id.toUpperCase())}.</strong> ${esc(o.text)}</span>
        </label>`
        )
        .join("")}</div>`;
    } else if (it.item_type === "multi_select") {
      inputHtml = `<div class="option-list">${(it.options || [])
        .map(
          (o) => `
        <label class="option-label">
          <input type="checkbox" name="ans-${esc(it.item_id)}" value="${esc(o.option_id)}">
          <span><strong>${esc(o.option_id.toUpperCase())}.</strong> ${esc(o.text)}</span>
        </label>`
        )
        .join("")}</div>`;
    } else if (it.item_type === "ordering") {
      const stepsHelp = (it.steps || []).map((s) => `${s.step_id}: ${s.text}`).join("\n");
      inputHtml = `
        <pre class="mono-pre">${esc(stepsHelp)}</pre>
        <label class="control-label" for="inp-${esc(it.item_id)}">Order the step IDs (comma-separated, e.g. s1,s2,s3)</label>
        <input id="inp-${esc(it.item_id)}" type="text" class="text-input item-text" placeholder="s1,s2,s3,s4">
      `;
    } else if (it.item_type === "cli_interpretation" || (it.item_type === "topology_trace" && !it.rubric.length)) {
      inputHtml = `
        <label class="control-label" for="inp-${esc(it.item_id)}">Your answer</label>
        <input id="inp-${esc(it.item_id)}" type="text" class="text-input item-text" placeholder="Type the Cisco command or short technical answer...">
      `;
    } else {
      inputHtml = `
        <label class="control-label" for="inp-${esc(it.item_id)}">Your explanation</label>
        <textarea id="inp-${esc(it.item_id)}" rows="3" class="item-textarea" placeholder="Explain what command you would run and what you are checking for..."></textarea>
      `;
    }

    const cardCls = res ? (res.correct ? "correct" : "incorrect") : "";
    const feedbackHtml = res
      ? `<div class="item-feedback ${res.correct ? "ok" : "warn"}">
          <strong>${res.correct ? "Correct:" : "Not quite yet:"}</strong>
          ${esc(friendlyFeedback(res))}
        </div>`
      : "";

    $("focused-question-container").innerHTML = `
      <form id="focused-question-form" class="card item-card ${cardCls}" data-item-id="${esc(it.item_id)}" data-item-type="${esc(it.item_type)}">
        <div class="item-meta">
          <span class="tag tag-mono">Question ${state.questionIndex + 1}</span>
          ${res ? `<span class="tag ${res.correct ? "tag-ok" : "tag-warn"}">${res.correct ? "Answered Correctly" : "Needs Review"}</span>` : ""}
        </div>
        <p class="item-prompt">${esc(it.prompt)}</p>
        ${inputHtml}
        <div class="action-row">
          <button type="submit" class="btn btn-primary">Check Answer</button>
          ${res && state.questionIndex < items.length - 1 ? '<button type="button" id="inline-next-btn" class="btn btn-secondary">Next Question &rarr;</button>' : ""}
        </div>
        ${feedbackHtml}
      </form>
    `;

    const inlineNext = $("inline-next-btn");
    if (inlineNext) {
      inlineNext.addEventListener("click", () => {
        state.questionIndex = Math.min(items.length - 1, state.questionIndex + 1);
        renderFocusedPractice();
      });
    }

    $("focused-question-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const form = e.currentTarget;
      const itemId = form.dataset.itemId;
      const itemType = form.dataset.itemType;
      let answer = "";
      if (itemType === "single_select") {
        const checked = form.querySelector(`input[name="ans-${CSS.escape(itemId)}"]:checked`);
        answer = checked ? checked.value : "";
      } else if (itemType === "multi_select") {
        answer = Array.from(form.querySelectorAll(`input[name="ans-${CSS.escape(itemId)}"]:checked`)).map(
          (el) => el.value
        );
      } else {
        const inp = form.querySelector(`#inp-${CSS.escape(itemId)}`);
        answer = inp ? inp.value : "";
      }
      try {
        const out = await api("/api/drill/answer", {
          method: "POST",
          body: JSON.stringify({ track: "ccna-2.2", item_id: itemId, answer }),
        });
        state.data.session = out.session;
        state.paceDismissed = false;
        renderLearnerProgressStrip();
        renderFocusedPractice();
      } catch (err) {
        showStatus(`Could not check answer: ${err.message}`, "error");
      }
    });
  }

  function renderLearnerLab() {
    const lab = state.data.session.lab;
    $("lab-brief-text").textContent = state.data.lab_brief.learner_text || "";
    $("lab-topology-text").textContent = state.data.lab_brief.topology_text || "";

    const badge = $("learner-lab-badge");
    if (lab.submitted_grade && lab.submitted_grade.passed) {
      badge.textContent = "Verified · Passed (100/100)";
      badge.className = "tag tag-ok";
    } else if (lab.matches_target_hash) {
      badge.textContent = "Trunk Fixed · Ready to Submit";
      badge.className = "tag tag-ok";
    } else {
      badge.textContent = "Trunk Mismatch Active";
      badge.className = "tag tag-warn";
    }

    $("lab-devices-grid").innerHTML = Object.entries(lab.devices)
      .map(([devId, dev]) => {
        const gi = dev.interfaces["gi0/1"];
        const isCurrent = devId === lab.current_device;
        const nativeOk = gi.native_vlan === 99;
        const allowedOk = gi.allowed_vlans.includes(20);
        return `
          <div class="device-card ${isCurrent ? "active-dev" : ""}">
            <div><strong>${esc(devId.toUpperCase())}</strong> ${isCurrent ? '<span class="tag tag-info">CONNECTED</span>' : ""}</div>
            <div>Interface: Gi0/1 (${esc(gi.switchport_mode)} / ${esc(gi.tagging)})</div>
            <div>Native VLAN: <span class="${nativeOk ? "tag tag-ok" : "tag tag-danger"}">${gi.native_vlan}</span></div>
            <div>Allowed VLANs: <span class="${allowedOk ? "tag tag-ok" : "tag tag-warn"}">${esc(gi.allowed_vlans.join(","))}</span></div>
          </div>
        `;
      })
      .join("");

    const preOk =
      (lab.pre_observations["lab-sw1"] || []).length >= 2 &&
      (lab.pre_observations["lab-sw2"] || []).length >= 2;
    const postOk = (lab.post_observations["lab-sw2"] || []).length >= 2;
    const grade = lab.submitted_grade;

    $("lab-policy-checks").innerHTML = `
      <span class="tag ${preOk ? "tag-ok" : "tag-mono"}">Check Both Switches First: ${preOk ? "Done" : "Pending"}</span>
      <span class="tag ${postOk ? "tag-ok" : "tag-mono"}">Verify After Fix: ${postOk ? "Done" : "Pending"}</span>
      <span class="tag ${lab.diagnoses.length >= 2 ? "tag-ok" : "tag-mono"}">Findings Logged: ${lab.diagnoses.length}/2</span>
      <span class="tag ${grade && grade.passed ? "tag-ok" : "tag-mono"}">Lab Score: ${grade ? `${grade.total}/100` : "Not submitted"}</span>
    `;

    $("terminal-prompt").textContent = lab.prompt;
    const outEl = $("terminal-output");
    if (!lab.history.length) {
      outEl.innerHTML = `<div class="muted">Connected to LAB-SW2. Type <code>enable</code> then <code>show interfaces trunk</code> to inspect the link, or open Guided Command Steps on the left.</div>`;
    } else {
      outEl.innerHTML = lab.history
        .map(
          (h) => `
        <div class="term-entry">
          <div class="term-cmd">${esc(h.prompt)} ${esc(h.command)}</div>
          <div class="term-out ${esc(h.status)}">${esc(h.output)}</div>
        </div>`
        )
        .join("");
      outEl.scrollTop = outEl.scrollHeight;
    }

    const chips = $("lab-quick-cmds");
    if (!chips.children.length) {
      QUICK_LAB_STEPS.forEach((step) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "btn btn-sm btn-secondary";
        b.textContent = step.label;
        b.addEventListener("click", () => executeLabCommand(step.cmd));
        chips.appendChild(b);
      });
    }
  }

  function renderLearnerTemplates() {
    const names = Object.keys(state.data.study_workflows).sort();
    if (!state.activeTemplate && names.length) {
      state.activeTemplate = names[0];
    }
    $("template-list").innerHTML = names
      .map(
        (n) => `
      <button type="button" role="option" aria-selected="${n === state.activeTemplate ? "true" : "false"}"
        class="template-btn ${n === state.activeTemplate ? "active" : ""}" data-tpl="${esc(n)}">
        <code>${esc(n)}</code>
      </button>`
      )
      .join("");

    document.querySelectorAll(".template-btn").forEach((b) => {
      b.addEventListener("click", () => {
        state.activeTemplate = b.dataset.tpl;
        renderLearnerTemplates();
      });
    });

    $("template-active-name").textContent = state.activeTemplate || "None";
    $("template-viewer").textContent = state.data.study_workflows[state.activeTemplate] || "";
  }

  function renderLearnerAll() {
    renderLearnerProgressStrip();
    renderLearnerTopics();
    renderLearnerLesson();
    renderFocusedPractice();
    renderLearnerLab();
    renderLearnerTemplates();
  }

  // =========================================================================
  // SURFACE 2: AI ORCHESTRATOR / ADMIN CONSOLE RENDERING
  // =========================================================================
  function renderAdminHeader() {
    const d = state.data;
    $("version-badge").textContent = `v${d.version}`;
    $("session-pill").textContent = `SID: ${d.session.session_tag}`;
    const sel = $("profile-select");
    if (!sel.options.length) {
      d.profiles.forEach((p) => {
        const opt = document.createElement("option");
        opt.value = p.profile_id;
        opt.textContent = p.label;
        sel.appendChild(opt);
      });
    }
    sel.value = d.session.active_profile;
    $("adr-boundary-text").textContent = d.adr_0008_boundary;
  }

  function renderAdminProfileAndDecisions() {
    const prog = state.data.session.progress;
    const orch = state.data.session.orchestrator;
    const lp = orch.learner_profile;
    const cog = orch.cognitive_function;
    const dec = orch.tutor_decision;

    const statusClass =
      prog.adr_0008_status === "OBJECTIVE_EVIDENCE_COMPLETE"
        ? "tag-ok"
        : prog.adr_0008_status === "SECURITY_REVIEW_FLAGGED"
          ? "tag-danger"
          : prog.adr_0008_status === "REMEDIATION_RECOMMENDED"
            ? "tag-warn"
            : "tag-info";

    $("admin-progress-strip").innerHTML = `
      <div class="stat-card">
        <div class="stat-label">ADR-0008 Evidence Status</div>
        <div class="stat-value"><span class="tag ${statusClass}">${esc(prog.adr_0008_status)}</span></div>
        <div class="stat-sub">${esc(state.data.session.profile_description)}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Prior Knowledge &amp; Accuracy</div>
        <div class="stat-value">${lp.baseline_accuracy_pct}% (${prog.baseline_correct}/${prog.baseline_answered})</div>
        <div class="stat-sub">${esc(lp.prior_knowledge)}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Cognitive Function Signal</div>
        <div class="stat-value">${esc(cog.state)}</div>
        <div class="stat-sub">Consecutive misses: ${cog.consecutive_misses} · Pace: ${esc(cog.pace_state)}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Active Modality Route</div>
        <div class="stat-value">${esc(dec.selected_modality_id)}</div>
        <div class="stat-sub">Intervention owner: ${esc(dec.intervention_owner)}</div>
      </div>
    `;

    $("orch-affinity-badge").textContent = `affinity: ${lp.modality_affinity}`;
    $("orch-profile-summary").textContent =
      `Prior Knowledge: ${lp.prior_knowledge} | Lab Cmds: ${lp.lab_commands_run} | Security Flags: ${lp.security_flags} | Misconceptions: ${lp.active_misconceptions.join(", ") || "none"}`;

    $("orch-facet-grid").innerHTML = Object.entries(lp.facet_aptitude)
      .map(([fname, f]) => {
        const cls =
          f.level === "proficient"
            ? "tag-ok"
            : f.level === "needs_support"
              ? "tag-danger"
              : f.level === "building"
                ? "tag-warn"
                : "tag-mono";
        return `
          <div class="facet-chip">
            <span class="facet-chip-title">${esc(fname.replace(/_/g, " "))}</span>
            <strong>${f.correct}/${f.answered}</strong>
            <span class="tag ${cls}">${esc(f.level)}</span>
          </div>`;
      })
      .join("");

    const cogCls =
      cog.state === "steady"
        ? "tag-ok"
        : cog.state === "warming_up"
          ? "tag-info"
          : "tag-warn";
    $("orch-cog-badge").className = `tag ${cogCls}`;
    $("orch-cog-badge").textContent = cog.state;
    $("orch-cog-label").textContent = cog.label;
    $("orch-neuro-policy").textContent = cog.neurodiversity_policy;
    $("orch-rag-access").textContent = dec.rag_access;
    $("orch-cog-signals").innerHTML = `
      <span class="tag tag-mono">consecutive_misses=${cog.consecutive_misses}</span>
      <span class="tag tag-mono">pace_state=${esc(cog.pace_state)}</span>
      <span class="tag tag-mono">security_flags=${lp.security_flags}</span>
    `;

    $("orch-owner-badge").textContent = `Owner: ${dec.intervention_owner}`;
    $("orch-decision-rationale").textContent = dec.rationale;
    $("orch-modality-grid").innerHTML = dec.candidates
      .map((c) => {
        const execCls =
          c.execution === "ACTIVE IN DEMO"
            ? "tag-ok"
            : c.execution === "SIMULATED OFFER"
              ? "tag-info"
              : "tag-warn";
        return `
          <div class="modality-card ${c.selected ? "selected" : ""}">
            <div class="claim-top">
              <strong>${esc(c.title)}</strong>
              ${c.selected ? '<span class="tag tag-ok">SELECTED NOW</span>' : ""}
            </div>
            <div class="action-row">
              <span class="tag ${execCls}">${esc(c.execution)}</span>
              <span class="tag tag-mono">${esc(c.owner)}</span>
            </div>
            <p class="muted small">${esc(c.when_chosen)}</p>
          </div>`;
      })
      .join("");

    const timeline = orch.profile_timeline || [];
    $("orch-timeline-body").innerHTML = timeline.length
      ? timeline
          .slice()
          .reverse()
          .map(
            (row) => `
          <tr>
            <td>${row.step}</td>
            <td><code>${esc(row.ts_utc)}</code></td>
            <td><code>${esc(row.trigger)}</code></td>
            <td>${row.baseline_correct}/${row.baseline_answered}</td>
            <td>${row.lab_passed ? "PASSED" : "open"}</td>
            <td><span class="tag tag-mono">${esc(row.cognitive_state)}</span></td>
            <td><span class="tag tag-info">${esc(row.selected_modality)}</span></td>
            <td><code>${esc(row.intervention_owner)}</code></td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="8" class="muted">Interact in the Learner View or load a simulated learner state above to watch the profile grow.</td></tr>`;
  }

  function renderAdminGroundingAndHash() {
    const d = state.data;
    const entries = d.source_readiness.entries || [];
    const approved = entries.filter((e) => e.approval_status === "approved").length;
    const dupes = entries.filter((e) => (e.safety_flags || []).includes("EXACT_DUPLICATE")).length;
    const excluded = entries.filter((e) => e.availability_status === "excluded").length;
    $("readiness-summary").textContent =
      `Imported: ${entries.length} | Approved: ${approved} | Duplicates flagged: ${dupes} | Excluded: ${excluded}`;

    $("readiness-list").innerHTML = entries
      .map((e) => {
        const cls =
          e.approval_status === "approved"
            ? "tag-ok"
            : e.availability_status === "excluded"
              ? "tag-danger"
              : "tag-warn";
        return `<li><span>${esc(e.display_name)}</span><span class="tag ${cls}">${esc(e.approval_status)}</span></li>`;
      })
      .join("");

    const lab = d.session.lab;
    $("lab-current-hash").textContent = lab.state_sha256;
    $("lab-target-hash").textContent = lab.target_sha256;
    $("lab-hash-status").innerHTML = lab.matches_target_hash
      ? `<span class="tag tag-ok">STATE HASH MATCHES TARGET REPAIRED INVARIANTS</span>`
      : `<span class="tag tag-warn">FAULT ACTIVE — LAB-SW2 GI0/1 DIFFERS FROM TARGET HASH</span>`;

    $("claims-list").innerHTML = d.claims
      .map(
        (c) => `
      <div class="claim-item">
        <div class="claim-top">
          <code>${esc(c.claim_id)}</code>
          <span class="tag ${c.blocked ? "tag-danger" : "tag-ok"}">G(c)=${c.recomputed_basis_points} bp (${c.recomputed_percent}%)</span>
        </div>
        <p class="claim-text">${esc(c.canonical_text)}</p>
      </div>`
      )
      .join("");
  }

  function renderAdminRolesAndRouter() {
    $("roles-grid").innerHTML = state.data.roles
      .map(
        (r) => `
      <div class="role-card">
        <div class="claim-top">
          <strong>${esc(r.name)}</strong>
          <span class="tag tag-info">${esc(r.tier)}</span>
        </div>
        <div class="small muted">${esc(r.authority)}</div>
        <p class="small">${esc(r.boundary)}</p>
        <div class="small"><code>${esc(r.example_check)}</code></div>
      </div>`
      )
      .join("");

    if (state.data.session.last_router_decision) {
      renderRouterResult(state.data.session.last_router_decision);
    }
  }

  function renderRouterResult(dec) {
    const cls =
      dec.status === "denied"
        ? "tag-danger"
        : dec.outcome === "approval_required"
          ? "tag-warn"
          : "tag-ok";
    $("router-result").innerHTML = `
      <div class="action-row">
        <span class="tag ${cls}">${esc(dec.outcome.toUpperCase())}</span>
        ${dec.error_type ? `<span class="tag tag-danger">${esc(dec.error_type)}</span>` : ""}
        <span class="tag tag-mono">Live External Call: FALSE</span>
      </div>
      <pre>${esc(JSON.stringify(dec, null, 2))}</pre>
    `;
  }

  function renderAdminArchAndLogs() {
    $("harvest-manifest-view").textContent = JSON.stringify(
      {
        source_repository: state.data.harvest_manifest.source_repository,
        source_commit_sha: state.data.harvest_manifest.source_commit_sha,
        harvested_files: (state.data.harvest_manifest.entries || []).length,
        excluded_files: state.data.harvest_manifest.excluded_files,
      },
      null,
      2
    );

    const logs = state.data.session.event_log || [];
    $("event-log-list").innerHTML = logs
      .slice()
      .reverse()
      .map(
        (ev) => `
      <div class="event-row">
        <span class="muted">${esc(ev.ts_utc)}</span>
        <span class="tag ${ev.level === "denied" ? "tag-danger" : ev.level === "warn" ? "tag-warn" : ev.level === "ok" ? "tag-ok" : "tag-mono"}">${esc(ev.role)}</span>
        <span>${esc(ev.message)}</span>
      </div>`
      )
      .join("");
  }

  function renderAdminAll() {
    renderAdminHeader();
    renderAdminProfileAndDecisions();
    renderAdminGroundingAndHash();
    renderAdminRolesAndRouter();
    renderAdminArchAndLogs();
  }

  // =========================================================================
  // ACTIONS & EVENT WIRING
  // =========================================================================
  async function executeLabCommand(cmd, reset = false) {
    try {
      const out = await api("/api/lab/command", {
        method: "POST",
        body: JSON.stringify({ command: cmd, reset }),
      });
      state.data.session = out.session;
      if (state.surface === "admin") {
        renderAdminAll();
      } else {
        renderLearnerProgressStrip();
        renderLearnerLab();
      }
      if (reset) showStatus("Switches reset to the starting troubleshooting state.", "ok");
      else if (out.entry && out.entry.status === "denied") {
        showStatus("Security boundary verified: forbidden shell token blocked.", "warn");
      }
    } catch (err) {
      showStatus(`Console error: ${err.message}`, "error");
    }
  }

  async function sendPaceAction(action) {
    try {
      const out = await api("/api/session/pace", {
        method: "POST",
        body: JSON.stringify({ action }),
      });
      state.data.session = out.session;
      state.paceDismissed = action !== "pause";
      renderLearnerAll();
    } catch (err) {
      showStatus(`Pace update error: ${err.message}`, "error");
    }
  }

  function applyRouterPreset(name) {
    $("rt-privacy").value = "internal";
    $("rt-daily").value = "0.00";
    $("rt-auto").value = "0.00";
    $("rt-det").checked = false;
    $("rt-reason").checked = false;
    $("rt-vision").checked = false;
    $("rt-local-avail").checked = true;
    $("rt-hosted-avail").checked = true;
    $("rt-local-only").checked = false;

    if (name === "tier0") {
      $("rt-det").checked = true;
    } else if (name === "tier1") {
      $("rt-reason").checked = true;
    } else if (name === "privacy-deny") {
      $("rt-privacy").value = "restricted_local_only";
      $("rt-local-avail").checked = false;
    } else if (name === "budget-deny") {
      $("rt-privacy").value = "public";
      $("rt-local-avail").checked = false;
      $("rt-daily").value = "0.00";
    } else if (name === "approval") {
      $("rt-privacy").value = "public";
      $("rt-local-avail").checked = false;
      $("rt-daily").value = "5.00";
    }
    submitRouterEval();
  }

  async function submitRouterEval() {
    try {
      const out = await api("/api/router/evaluate", {
        method: "POST",
        body: JSON.stringify({
          privacy_classification: $("rt-privacy").value,
          deterministic_capable: $("rt-det").checked,
          requires_reasoning: $("rt-reason").checked,
          requires_vision: $("rt-vision").checked,
          local_provider_available: $("rt-local-avail").checked,
          hosted_provider_available: $("rt-hosted-avail").checked,
          daily_limit_usd: $("rt-daily").value.trim() || "0.00",
          auto_call_limit_usd: $("rt-auto").value.trim() || "0.00",
          local_only: $("rt-local-only").checked,
        }),
      });
      state.data.session = out.session;
      renderRouterResult(out.decision);
      renderAdminArchAndLogs();
    } catch (err) {
      showStatus(`Router error: ${err.message}`, "error");
    }
  }

  async function resetSession() {
    try {
      const out = await api("/api/session/reset", { method: "POST" });
      state.data.session = out.session;
      state.questionIndex = 0;
      state.paceDismissed = false;
      if (state.surface === "admin") renderAdminAll();
      else renderLearnerAll();
      showStatus("Session reset cleanly to a fresh start.", "ok");
    } catch (err) {
      showStatus(`Reset error: ${err.message}`, "error");
    }
  }

  function wireEvents() {
    $("open-admin-btn").addEventListener("click", () => switchSurface("admin"));
    $("close-admin-btn").addEventListener("click", () => switchSurface("learner"));
    $("learner-reset-btn").addEventListener("click", resetSession);
    $("admin-reset-btn").addEventListener("click", resetSession);

    document.querySelectorAll("[data-ltab]").forEach((btn) => {
      btn.addEventListener("click", () => switchLearnerTab(btn.dataset.ltab));
    });
    document.querySelectorAll("[data-atab]").forEach((btn) => {
      btn.addEventListener("click", () => switchAdminTab(btn.dataset.atab));
    });

    $("cta-start-practice").addEventListener("click", () => switchLearnerTab("practice"));
    $("cta-open-lab").addEventListener("click", () => switchLearnerTab("lab"));

    document.querySelectorAll(".pill-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activePhase = btn.dataset.phase;
        state.questionIndex = 0;
        document.querySelectorAll(".pill-btn").forEach((b) => b.classList.toggle("active", b === btn));
        renderFocusedPractice();
      });
    });

    $("q-prev-btn").addEventListener("click", () => {
      state.questionIndex = Math.max(0, state.questionIndex - 1);
      renderFocusedPractice();
    });
    $("q-next-btn").addEventListener("click", () => {
      const items = state.data.items[state.activePhase] || [];
      state.questionIndex = Math.min(items.length - 1, state.questionIndex + 1);
      renderFocusedPractice();
    });

    $("take-breather-btn").addEventListener("click", () => sendPaceAction("pause"));
    $("pace-resume-btn").addEventListener("click", () => sendPaceAction("resume"));
    $("pace-to-lab-btn").addEventListener("click", async () => {
      await sendPaceAction("switch_modality");
      switchLearnerTab("lab");
    });
    $("pace-to-study-btn").addEventListener("click", async () => {
      await sendPaceAction("switch_modality");
      switchLearnerTab("study");
    });

    $("terminal-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const inp = $("terminal-input");
      const cmd = inp.value.trim();
      inp.value = "";
      if (cmd) await executeLabCommand(cmd, false);
    });
    $("lab-reset-btn").addEventListener("click", () => executeLabCommand("", true));
    $("admin-test-pipe-btn").addEventListener("click", () =>
      executeLabCommand("show interfaces trunk | cat /etc/passwd", false)
    );

    $("profile-select").addEventListener("change", async (e) => {
      try {
        const out = await api("/api/session/profile", {
          method: "POST",
          body: JSON.stringify({ profile_id: e.target.value }),
        });
        state.data.session = out.session;
        state.questionIndex = 0;
        state.paceDismissed = false;
        renderAdminAll();
        showStatus(`Loaded simulated learner state '${e.target.value}' into isolated session.`, "ok");
      } catch (err) {
        showStatus(`Profile error: ${err.message}`, "error");
      }
    });

    document.querySelectorAll("[data-preset]").forEach((btn) => {
      btn.addEventListener("click", () => applyRouterPreset(btn.dataset.preset));
    });
    $("router-form").addEventListener("submit", (e) => {
      e.preventDefault();
      submitRouterEval();
    });
  }

  async function init() {
    wireEvents();
    try {
      state.data = await api("/api/bootstrap");
      $("loading-state").hidden = true;
      renderLearnerAll();
      renderAdminAll();
      switchSurface("learner");
      applyRouterPreset("tier1");
    } catch (err) {
      $("loading-state").textContent = `Could not load study workspace: ${err.message}`;
      showStatus(`Initialization error: ${err.message}`, "error");
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
