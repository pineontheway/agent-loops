/* ==========================================================================
   agent-loops — Interactive Simulator, G0->G5 Router & DX Micro-Interactions
   Zero dependencies · Runs at 60fps across Desktop & Mobile
   ========================================================================== */

(function () {
  'use strict';

  /* ------------------------------------------------------------------------
     1. Theme Toggle (Dark Obsidian Default + Light Studio)
     ------------------------------------------------------------------------ */
  const htmlEl = document.documentElement;
  const themeBtn = document.getElementById('theme-toggle');
  const themeMeta = document.querySelector('meta[name="theme-color"]');

  function applyTheme(theme) {
    htmlEl.setAttribute('data-theme', theme);
    if (themeMeta) {
      themeMeta.setAttribute('content', theme === 'light' ? '#f8fafc' : '#060913');
    }
    if (themeBtn) {
      themeBtn.setAttribute(
        'aria-label',
        theme === 'light' ? 'Switch to dark mode' : 'Switch to light mode'
      );
    }
    try {
      localStorage.setItem('agent-loops-theme', theme);
    } catch (_) {}
  }

  applyTheme(htmlEl.getAttribute('data-theme') || 'dark');

  if (themeBtn) {
    themeBtn.addEventListener('click', function () {
      const next = htmlEl.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
      applyTheme(next);
    });
  }

  /* ------------------------------------------------------------------------
     2. Clipboard Helper with Smooth Micro-Feedback
     ------------------------------------------------------------------------ */
  function copyText(text, btn, labelEl) {
    const finish = function () {
      btn.classList.add('copied');
      if (labelEl) {
        const prev = labelEl.dataset.orig || labelEl.textContent;
        labelEl.dataset.orig = prev;
        labelEl.textContent = 'Copied ✓';
        setTimeout(function () {
          btn.classList.remove('copied');
          labelEl.textContent = prev;
        }, 1800);
      } else {
        const prev = btn.dataset.orig || btn.textContent;
        btn.dataset.orig = prev;
        btn.textContent = 'Copied ✓';
        setTimeout(function () {
          btn.classList.remove('copied');
          btn.textContent = prev;
        }, 1800);
      }
    };

    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(finish).catch(fallbackCopy);
    } else {
      fallbackCopy();
    }

    function fallbackCopy() {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try {
        document.execCommand('copy');
      } catch (_) {}
      document.body.removeChild(ta);
      finish();
    }
  }

  /* ------------------------------------------------------------------------
     2b. Auto-detect GitHub Owner/Repo when hosted on *.github.io
     ------------------------------------------------------------------------ */
  const REPO_INFO = (function () {
    const host = (window.location.hostname || '').toLowerCase();
    const parts = (window.location.pathname || '').split('/').filter(Boolean);
    if (host.endsWith('.github.io')) {
      const owner = host.slice(0, -'.github.io'.length);
      const repo = parts[0] || 'agent-loops';
      if (owner) {
        return { owner: owner, repo: repo, slug: owner + '/' + repo };
      }
    }
    return {
      owner: 'pineontheway',
      repo: 'agent-loops',
      slug: 'pineontheway/agent-loops'
    };
  })();

  document.querySelectorAll('a[data-repo-path]').forEach(function (link) {
    const suffix = link.getAttribute('data-repo-path') || '';
    link.setAttribute('href', 'https://github.com/' + REPO_INFO.owner + '/' + REPO_INFO.repo + suffix);
  });

  // Live GitHub star count badge (silent graceful fallback if offline/rate-limited)
  if (window.fetch) {
    fetch('https://api.github.com/repos/' + REPO_INFO.owner + '/' + REPO_INFO.repo, {
      headers: { Accept: 'application/vnd.github+json' }
    })
      .then(function (r) {
        return r.ok ? r.json() : null;
      })
      .then(function (data) {
        if (!data || typeof data.stargazers_count !== 'number' || data.stargazers_count < 1) return;
        const n = data.stargazers_count;
        const formatted = n >= 1000 ? (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k' : String(n);
        document.querySelectorAll('[data-star-count]').forEach(function (el) {
          el.textContent = formatted;
          el.hidden = false;
        });
      })
      .catch(function () {});
  }

  const ctaCopyBtn = document.getElementById('cta-install-copy');
  const ctaInstallPre = document.getElementById('cta-install-pre');
  if (ctaCopyBtn) {
    ctaCopyBtn.setAttribute('data-copy', 'npx skills add ' + REPO_INFO.slug);
  }
  if (ctaInstallPre) {
    ctaInstallPre.innerHTML =
      '<span class="c-muted"># Recommended (all harnesses)</span>\n' +
      'npx skills add ' + escapeHtml(REPO_INFO.slug) + '\n\n' +
      '<span class="c-muted"># Or clone &amp; auto-symlink locally / globally</span>\n' +
      './install.sh --global --auto\n' +
      './install.sh --global --doctor';
  }

  /* ------------------------------------------------------------------------
     3. Hero "Copy-Paste-Work" Harness Switcher
     ------------------------------------------------------------------------ */
  const INSTALL_MAP = {
    npx: {
      cmd: 'npx skills add ' + REPO_INFO.slug,
      note: 'Installs canonical store to <code>.agents/skills/agent-loops</code> and symlinks detected harnesses automatically.'
    },
    posix: {
      cmd: 'git clone https://github.com/' + REPO_INFO.owner + '/' + REPO_INFO.repo + ' && ./' + REPO_INFO.repo + '/install.sh --project --auto',
      note: 'Zero-dependency POSIX installer for macOS, Linux & WSL. Project-scoped with automatic symlink fan-out.'
    },
    global: {
      cmd: './install.sh --global --auto && ./install.sh --global --doctor',
      note: 'Installs globally for Claude Code, Codex, Antigravity, Grok, Cursor, Windsurf & Copilot — then verifies health.'
    },
    windows: {
      cmd: '.\\install.ps1 -Auto',
      note: 'Native PowerShell installer with Junction / Copy fallback when Windows Developer Mode symlinks are disabled.'
    },
    sdk: {
      cmd: 'from adapters.sdk.python.agent_loops_loader import load_router, load_family',
      note: 'Zero-dependency Python & TypeScript loaders for LangGraph, AutoGen, CrewAI, or custom agent harnesses.'
    }
  };

  const heroCmdEl = document.getElementById('hero-install-cmd');
  const heroNoteEl = document.getElementById('hero-install-note');
  const heroCopyBtn = document.getElementById('hero-copy-btn');
  const switchTabs = document.querySelectorAll('.switch-tab');

  if (heroCmdEl) {
    heroCmdEl.textContent = INSTALL_MAP.npx.cmd;
  }

  switchTabs.forEach(function (tab) {
    tab.addEventListener('click', function () {
      const key = tab.getAttribute('data-harness');
      const data = INSTALL_MAP[key];
      if (!data) return;
      switchTabs.forEach(function (t) {
        const active = t === tab;
        t.classList.toggle('active', active);
        t.setAttribute('aria-selected', active ? 'true' : 'false');
      });
      if (heroCmdEl) heroCmdEl.textContent = data.cmd;
      if (heroNoteEl) heroNoteEl.innerHTML = data.note;
    });
  });

  if (heroCopyBtn && heroCmdEl) {
    heroCopyBtn.addEventListener('click', function () {
      copyText(heroCmdEl.textContent || '', heroCopyBtn, heroCopyBtn.querySelector('.copy-label'));
    });
  }

  document.querySelectorAll('.mini-copy').forEach(function (btn) {
    btn.addEventListener('click', function () {
      copyText(btn.getAttribute('data-copy') || '', btn, null);
    });
  });

  /* ------------------------------------------------------------------------
     4. Subtle Hero Mouse Parallax (Desktop Non-Reduced-Motion)
     ------------------------------------------------------------------------ */
  const heroStage = document.getElementById('hero-stage');
  const heroImg = heroStage ? heroStage.querySelector('.hero-art-img') : null;
  const reducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  if (reducedMotion) {
    const heroSvg = document.querySelector('.hero-svg-overlay');
    if (heroSvg && typeof heroSvg.pauseAnimations === 'function') {
      heroSvg.pauseAnimations();
    }
  }

  if (heroStage && heroImg && !reducedMotion) {
    heroStage.addEventListener('pointermove', function (e) {
      if (e.pointerType !== 'mouse') return;
      const rect = heroStage.getBoundingClientRect();
      const x = ((e.clientX - rect.left) / rect.width - 0.5) * 14;
      const y = ((e.clientY - rect.top) / rect.height - 0.5) * 10;
      heroImg.style.setProperty('--px', (-x).toFixed(1) + 'px');
      heroImg.style.setProperty('--py', (-y).toFixed(1) + 'px');
    });
    heroStage.addEventListener('pointerleave', function () {
      heroImg.style.setProperty('--px', '0px');
      heroImg.style.setProperty('--py', '0px');
    });
  }

  /* ------------------------------------------------------------------------
     5. Interactive 3-Phase Simulator Scenarios + Synchronized SVG Engines
     ------------------------------------------------------------------------ */
  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  const SCENARIOS = {
    f2: {
      family: 'F2',
      familyName: 'HILL-CLIMB',
      badgeClass: 'badge-f2',
      kpiClass: 'kpi-f2',
      runId: 'opt-orders-01',
      branch: 'loop/opt-orders-01',
      prompt: 'Cut /api/orders p95 latency from 420ms to under 100ms without breaking API contracts.',
      vizTitle: 'Hill-Climbing · Monotonic Keep / Scoped Revert',
      kpi: '420ms → 54ms (-87%)',
      legend: [
        { color: '#10b981', label: 'KEEP (strictly faster)' },
        { color: '#f43f5e', label: 'REVERT (scoped only)' },
        { color: '#38bdf8', label: 'Target < 100ms' }
      ],
      steps: [
        { phase: 1, delay: 400, status: 'Phase 1 · Detecting capabilities & benchmark oracle...', vizStep: 0, html: '<span class="t-prompt"><span class="t-caret">$</span>claude "Cut /api/orders p95 latency from 420ms to &lt;100ms"</span>' },
        { phase: 1, delay: 750, status: 'Phase 1 · Probing environment (read-only)...', vizStep: 1, html: '<span class="t-dim">▸ detect-capabilities.py → tier=T3 · critic=C1 · git=clean · py=3.12</span>' },
        { phase: 1, delay: 700, status: 'Phase 1 · Matched Signal G2 (continuous scalar metric: ms)', vizStep: 1, html: '<span class="t-cyan">▸ router: scalar latency metric + repeatable bench_orders.py → F2 (Optimization)</span>' },
        {
          phase: 2,
          delay: 900,
          waitForApproval: true,
          status: 'Phase 2 · Waiting for your 5-second approval ("go")...',
          vizStep: 2,
          html:
            '<div class="t-card">' +
              '<div class="t-card-head"><span>APPROVAL CARD · F2 HILL-CLIMBING</span><span>≤ 12 lines</span></div>' +
              '<div class="t-card-row"><span>Mutable Scope</span><span>src/api/orders.sql, src/api/orders.ts</span></div>' +
              '<div class="t-card-row"><span>Immutable Oracle</span><span>tests/orders.test.ts, bench/bench_orders.py</span></div>' +
              '<div class="t-card-row"><span>Metric &amp; Goal</span><span>p95 latency (lower is better) · target &lt; 100ms</span></div>' +
              '<div class="t-card-row"><span>Circuit Breaker</span><span>max_iter=6 · no_progress_limit=2 · scoped revert</span></div>' +
              '<div class="t-card-row"><span>Prompt</span><span class="t-green">Reply "go" to lazy-load 02-optimization-discovery.md</span></div>' +
            '</div>'
        },
        { phase: 3, delay: 450, status: 'Phase 3 · Approved! Lazy-loading F2 playbook & starting branch...', vizStep: 2, html: '<span class="t-green">&gt; go</span>  <span class="t-dim"># branch loop/opt-orders-01 created · loaded 1,040 tok playbook</span>' },
        { phase: 3, delay: 800, status: 'Phase 3 · Iter 1/6: Adding composite index (tenant_id, created_at)...', vizStep: 3, html: '<span class="t-green">✓ iter 1 · 420ms → 295ms (-29.8%) · KEEP</span> <span class="t-dim">[composite index]</span>' },
        { phase: 3, delay: 850, status: 'Phase 3 · Iter 2/6: Testing JSONB pre-aggregation (regressed)...', vizStep: 4, html: '<span class="t-red">✗ iter 2 · 295ms → 318ms (+7.8%)  · REVERT (scoped to MUTABLE_SCOPE)</span>' },
        { phase: 3, delay: 850, status: 'Phase 3 · Iter 3/6: Eliminating N+1 line-item query via LATERAL join...', vizStep: 5, html: '<span class="t-green">✓ iter 3 · 295ms → 134ms (-54.6%) · KEEP</span> <span class="t-dim">[LATERAL batch join]</span>' },
        { phase: 3, delay: 850, status: 'Phase 3 · Iter 4/6: Keyset pagination + prepared plan cache...', vizStep: 6, html: '<span class="t-green">✓ iter 4 · 134ms → 54ms  (-59.7%) · KEEP</span> <span class="t-dim">[target &lt;100ms hit!]</span>' },
        { phase: 3, delay: 750, status: 'Phase 3 · Held-out eval + backpressure + cryptographic receipt...', vizStep: 7, html: '<span class="t-cyan">▸ held-out eval (50k cold rows): 61ms PASS · backpressure: 42/42 tests PASS</span>' },
        {
          phase: 3,
          delay: 600,
          status: 'Done · Verified receipt emitted on branch loop/opt-orders-01',
          vizStep: 8,
          html:
            '<div class="t-receipt">' +
              '<div class="t-receipt-head">✓ VERIFIED EXECUTION RECEIPT · verify-receipt.py PASS</div>' +
              '<div>family=F2 · best=54ms (-87.1%) · oracle_violations=0 · anti_cheese=PASS</div>' +
              '<div>tree_sha256=8f4a9c...2e71 · safe_rollback=git checkout main</div>' +
            '</div>'
        }
      ]
    },

    f3: {
      family: 'F3',
      familyName: 'CRITIC C1',
      badgeClass: 'badge-f3',
      kpiClass: 'kpi-f3',
      runId: 'stripe-audit-01',
      branch: 'loop/stripe-audit-01',
      prompt: 'Harden Stripe webhook handler against replay, spoofing, and duplicate fulfillment.',
      vizTitle: 'Adversarial Critic · Clean-Context Tier C1 Duel',
      kpi: '5.8 → 9.4 / 10 APPROVE',
      legend: [
        { color: '#f43f5e', label: 'Red-Team Critic (Isolated C1)' },
        { color: '#10b981', label: 'Verified Defense Patch' },
        { color: '#38bdf8', label: 'Ship Gate: 0 P0 / 0 P1' }
      ],
      steps: [
        { phase: 1, delay: 400, status: 'Phase 1 · Detecting capabilities & risk signals...', vizStep: 0, html: '<span class="t-prompt"><span class="t-caret">$</span>codex "Harden Stripe webhook handler against replay &amp; spoofing"</span>' },
        { phase: 1, delay: 750, status: 'Phase 1 · Probing isolation capability (C1 subagent available)...', vizStep: 1, html: '<span class="t-dim">▸ detect-capabilities.py → tier=T3 · critic=C1 (clean-context subagent)</span>' },
        { phase: 1, delay: 700, status: 'Phase 1 · Matched Signal G3 (payments/auth high-risk domain)', vizStep: 1, html: '<span class="t-red">▸ router: payment webhook security → F3 (Adversarial Critic C1)</span>' },
        {
          phase: 2,
          delay: 900,
          waitForApproval: true,
          status: 'Phase 2 · Waiting for your 5-second approval ("go")...',
          vizStep: 2,
          html:
            '<div class="t-card">' +
              '<div class="t-card-head"><span>APPROVAL CARD · F3 ADVERSARIAL CRITIC</span><span>Tier C1</span></div>' +
              '<div class="t-card-row"><span>Mutable Scope</span><span>src/billing/webhook.ts, src/billing/idempotency.ts</span></div>' +
              '<div class="t-card-row"><span>Immutable Oracle</span><span>tests/billing/webhook.spec.ts</span></div>' +
              '<div class="t-card-row"><span>Ship Gate</span><span>Isolated C1 Critic ≥ 9.0/10 · 0 P0 · 0 P1 blockers</span></div>' +
              '<div class="t-card-row"><span>Circuit Breaker</span><span>max_rounds=3 · fresh-context critic only (anti-theater)</span></div>' +
              '<div class="t-card-row"><span>Prompt</span><span class="t-green">Reply "go" to lazy-load 03-adversarial-simulation.md</span></div>' +
            '</div>'
        },
        { phase: 3, delay: 450, status: 'Phase 3 · Approved! Implementing defense & spawning clean Critic...', vizStep: 2, html: '<span class="t-green">&gt; go</span>  <span class="t-dim"># branch loop/stripe-audit-01 · spawning clean-context C1 critic</span>' },
        { phase: 3, delay: 850, status: 'Phase 3 · Round 1: Isolated Critic attacking raw body + replay window...', vizStep: 3, html: '<span class="t-red">✗ round 1 (5.8/10) · P0: rawBody parsed as JSON before HMAC verify</span>' },
        { phase: 3, delay: 800, status: 'Phase 3 · Round 1 P1 finding: non-atomic idempotency check...', vizStep: 4, html: '<span class="t-amber">⚠ round 1 · P1: check-then-insert race allows double credit</span>' },
        { phase: 3, delay: 900, status: 'Phase 3 · Patching raw buffer HMAC, 300s tolerance & UNIQUE constraint...', vizStep: 5, html: '<span class="t-cyan">▸ generator patch: rawBuffer timingSafeEqual + SQL UNIQUE(event_id)</span>' },
        { phase: 3, delay: 850, status: 'Phase 3 · Round 2: Re-auditing with clean-context C1 Critic...', vizStep: 6, html: '<span class="t-green">✓ round 2 (9.4/10) · APPROVE · 0 P0 · 0 P1 · fuzz suite 28/28 PASS</span>' },
        {
          phase: 3,
          delay: 600,
          status: 'Done · Verified receipt emitted on branch loop/stripe-audit-01',
          vizStep: 7,
          html:
            '<div class="t-receipt">' +
              '<div class="t-receipt-head">✓ VERIFIED EXECUTION RECEIPT · verify-receipt.py PASS</div>' +
              '<div>family=F3 · critic=C1 (9.4/10) · oracle_violations=0 · anti_cheese=PASS</div>' +
              '<div>tree_sha256=3c91f2...a409 · compound_offer=60s rule ready</div>' +
            '</div>'
        }
      ]
    },

    f5: {
      family: 'F5',
      familyName: 'FLEET',
      badgeClass: 'badge-f5',
      kpiClass: 'kpi-f5',
      runId: 'migrate-v2-01',
      branch: 'loop/migrate-v2-01',
      prompt: 'Migrate 14 REST endpoints from Express v4 callbacks to typed Zod async handlers.',
      vizTitle: 'Industrial Fleet · Parallel External Worktrees + Ralph',
      kpi: '14 / 14 Routes PASS',
      legend: [
        { color: '#f59e0b', label: 'External Worktree ($TMPDIR)' },
        { color: '#10b981', label: 'Backpressure Gate PASS' },
        { color: '#38bdf8', label: 'Fresh-Context Ralph Merge' }
      ],
      steps: [
        { phase: 1, delay: 400, status: 'Phase 1 · Scanning backlog scope & git worktree support...', vizStep: 0, html: '<span class="t-prompt"><span class="t-caret">$</span>agy "Migrate 14 Express routes to typed Zod async handlers"</span>' },
        { phase: 1, delay: 750, status: 'Phase 1 · Probing capabilities (T3 parallel subagents + git worktree)...', vizStep: 1, html: '<span class="t-dim">▸ detect-capabilities.py → tier=T3 · backlog=14 routes · git_worktree=ok</span>' },
        { phase: 1, delay: 700, status: 'Phase 1 · Matched Signal G5 (large binary-spec backlog N=14 ≥ 4)', vizStep: 1, html: '<span class="t-amber">▸ router: N=14 independent specs + typecheck/test oracle → F5 (Industrial Fleet)</span>' },
        {
          phase: 2,
          delay: 900,
          waitForApproval: true,
          status: 'Phase 2 · Waiting for your 5-second approval ("go")...',
          vizStep: 2,
          html:
            '<div class="t-card">' +
              '<div class="t-card-head"><span>APPROVAL CARD · F5 INDUSTRIAL FLEET</span><span>3 Workers</span></div>' +
              '<div class="t-card-row"><span>Mutable Scope</span><span>src/routes/*.ts (14 files, disjoint partitions)</span></div>' +
              '<div class="t-card-row"><span>Immutable Oracle</span><span>tests/routes/**, tsconfig.json</span></div>' +
              '<div class="t-card-row"><span>Worktrees</span><span>$TMPDIR/agent-loops-wt/ (outside repo tree)</span></div>' +
              '<div class="t-card-row"><span>Backpressure</span><span>backpressure-run.py (tsc + vitest · 94% log filter)</span></div>' +
              '<div class="t-card-row"><span>Prompt</span><span class="t-green">Reply "go" to lazy-load 05-industrial-fleet.md</span></div>' +
            '</div>'
        },
        { phase: 3, delay: 450, status: 'Phase 3 · Creating 3 isolated external worktrees...', vizStep: 2, html: '<span class="t-green">&gt; go</span>  <span class="t-dim"># worktree-manager.py create wt-1 wt-2 wt-3 under $TMPDIR</span>' },
        { phase: 3, delay: 800, status: 'Phase 3 · Worker 1 (routes 1–5) running Ralph fresh-context...', vizStep: 3, html: '<span class="t-amber">▸ wt-1 [auth, users, orgs, keys, invites] · 5/5 migrated · tsc+vitest PASS</span>' },
        { phase: 3, delay: 800, status: 'Phase 3 · Worker 2 (routes 6–10) running Ralph fresh-context...', vizStep: 4, html: '<span class="t-amber">▸ wt-2 [orders, items, cart, tax, coupons] · 5/5 migrated · tsc+vitest PASS</span>' },
        { phase: 3, delay: 800, status: 'Phase 3 · Worker 3 (routes 11–14) running Ralph fresh-context...', vizStep: 5, html: '<span class="t-amber">▸ wt-3 [billing, hooks, audit, health]     · 4/4 migrated · tsc+vitest PASS</span>' },
        { phase: 3, delay: 800, status: 'Phase 3 · Merging worktrees & pruning $TMPDIR safely...', vizStep: 6, html: '<span class="t-green">✓ backpressure-run.py → tsc PASS · 118/118 tests PASS · 3 worktrees cleaned</span>' },
        {
          phase: 3,
          delay: 600,
          status: 'Done · Verified receipt emitted on branch loop/migrate-v2-01',
          vizStep: 7,
          html:
            '<div class="t-receipt">' +
              '<div class="t-receipt-head">✓ VERIFIED EXECUTION RECEIPT · verify-receipt.py PASS</div>' +
              '<div>family=F5 · 14/14 specs green · oracle_violations=0 · anti_cheese=PASS</div>' +
              '<div>tree_sha256=e17b04...9f3d · zero stale worktrees</div>' +
            '</div>'
        }
      ]
    },

    f1: {
      family: 'F1',
      familyName: 'SEARCH',
      badgeClass: 'badge-f1',
      kpiClass: 'kpi-f1',
      runId: 'ios-race-01',
      branch: 'loop/ios-race-01',
      prompt: 'Investigate flaky iOS OAuth refresh that randomly logs users out after backgrounding.',
      vizTitle: 'Reasoning & Search · Multi-Hypothesis Tree Pruning',
      kpi: 'H3 Root Cause Isolated',
      legend: [
        { color: '#38bdf8', label: 'Active Hypothesis Probe' },
        { color: '#f43f5e', label: 'Pruned (Refuted)' },
        { color: '#10b981', label: 'Confirmed Root Cause' }
      ],
      steps: [
        { phase: 1, delay: 400, status: 'Phase 1 · Detecting capabilities & uncertainty signal...', vizStep: 0, html: '<span class="t-prompt"><span class="t-caret">$</span>grok "Debug flaky iOS OAuth refresh logout after backgrounding"</span>' },
        { phase: 1, delay: 750, status: 'Phase 1 · Scanning auth logs & test harnesses...', vizStep: 1, html: '<span class="t-dim">▸ detect-capabilities.py → tier=T2 · repro=missing · files=src/auth/*</span>' },
        { phase: 1, delay: 700, status: 'Phase 1 · Matched Signal G1 (unknown root cause / intermittent race)', vizStep: 1, html: '<span class="t-cyan">▸ router: intermittent race condition, unknown root cause → F1 (Reasoning &amp; Search)</span>' },
        {
          phase: 2,
          delay: 900,
          waitForApproval: true,
          status: 'Phase 2 · Waiting for your 5-second approval ("go")...',
          vizStep: 2,
          html:
            '<div class="t-card">' +
              '<div class="t-card-head"><span>APPROVAL CARD · F1 REASONING &amp; SEARCH</span><span>Best-of-3</span></div>' +
              '<div class="t-card-row"><span>Mutable Scope</span><span>src/auth/tokenStore.ts, tests/auth/refresh.test.ts</span></div>' +
              '<div class="t-card-row"><span>Immutable Oracle</span><span>existing auth contract suite</span></div>' +
              '<div class="t-card-row"><span>Method</span><span>Generate 3 ranked hypotheses → minimal deterministic repro → patch</span></div>' +
              '<div class="t-card-row"><span>Circuit Breaker</span><span>max_hypotheses=3 · reflexion memory on refuted branches</span></div>' +
              '<div class="t-card-row"><span>Prompt</span><span class="t-green">Reply "go" to lazy-load 01-reasoning-search.md</span></div>' +
            '</div>'
        },
        { phase: 3, delay: 450, status: 'Phase 3 · Branching 3 hypotheses with Reflexion ledger...', vizStep: 2, html: '<span class="t-green">&gt; go</span>  <span class="t-dim"># branching H1 (Keychain lock), H2 (clock skew), H3 (concurrent refresh)</span>' },
        { phase: 3, delay: 800, status: 'Phase 3 · Testing H1: Keychain accessibility attribute...', vizStep: 3, html: '<span class="t-red">✗ H1 pruned · Keychain AfterFirstUnlock readable on resume</span>' },
        { phase: 3, delay: 800, status: 'Phase 3 · Testing H2: Device clock skew > 60s...', vizStep: 4, html: '<span class="t-red">✗ H2 pruned · Server exp delta within 2s; refresh token revoked 401</span>' },
        { phase: 3, delay: 850, status: 'Phase 3 · Testing H3: Concurrent AppState + API 401 double-refresh...', vizStep: 5, html: '<span class="t-green">✓ H3 confirmed · 2 parallel refresh calls invalidate single-use token!</span>' },
        { phase: 3, delay: 800, status: 'Phase 3 · Adding in-flight Promise mutex + deterministic race test...', vizStep: 6, html: '<span class="t-cyan">▸ minimal patch: single-flight refreshMutex + 20-concurrency repro test PASS</span>' },
        {
          phase: 3,
          delay: 600,
          status: 'Done · Verified receipt emitted on branch loop/ios-race-01',
          vizStep: 7,
          html:
            '<div class="t-receipt">' +
              '<div class="t-receipt-head">✓ VERIFIED EXECUTION RECEIPT · verify-receipt.py PASS</div>' +
              '<div>family=F1 · H3 isolated · repro fails-before / passes-after · anti_cheese=PASS</div>' +
              '<div>tree_sha256=5a2d19...7b88 · 100/100 stress runs green</div>' +
            '</div>'
        }
      ]
    },

    f4: {
      family: 'F4',
      familyName: 'COMPOUND',
      badgeClass: 'badge-f4',
      kpiClass: 'kpi-f4',
      runId: 'compound-d1-01',
      branch: 'loop/compound-d1-01',
      prompt: 'We hit inline UNIQUE on SQLite ALTER TABLE twice this month — prevent it permanently.',
      vizTitle: 'Compounding Flywheel · Plan → Work → Assess → Compound',
      kpi: 'Rule + Test Shipped',
      legend: [
        { color: '#a855f7', label: 'Executable Guardrail' },
        { color: '#10b981', label: 'Fails-Before / Passes-After' },
        { color: '#38bdf8', label: 'AGENTS.md Hygiene (≤2 lines)' }
      ],
      steps: [
        { phase: 1, delay: 400, status: 'Phase 1 · Scanning recurring failure history...', vizStep: 0, html: '<span class="t-prompt"><span class="t-caret">$</span>cursor "Prevent SQLite ALTER TABLE inline UNIQUE bugs permanently"</span>' },
        { phase: 1, delay: 750, status: 'Phase 1 · Checking migrations & CI lint hooks...', vizStep: 1, html: '<span class="t-dim">▸ detect-capabilities.py → tier=T3 · migrations=drizzle/ · AGENTS.md=present</span>' },
        { phase: 1, delay: 700, status: 'Phase 1 · Matched Signal G4 (recurring failure class / team guardrail)', vizStep: 1, html: '<span class="t-violet">▸ router: recurring migration failure class → F4 (Compounding Engineering)</span>' },
        {
          phase: 2,
          delay: 900,
          waitForApproval: true,
          status: 'Phase 2 · Waiting for your 5-second approval ("go")...',
          vizStep: 2,
          html:
            '<div class="t-card">' +
              '<div class="t-card-head"><span>APPROVAL CARD · F4 COMPOUNDING</span><span>Permanent Fix</span></div>' +
              '<div class="t-card-row"><span>Mutable Scope</span><span>scripts/lint-sql.py, tests/lint_sql_test.py, AGENTS.md</span></div>' +
              '<div class="t-card-row"><span>Immutable Oracle</span><span>existing migration history (read-only)</span></div>' +
              '<div class="t-card-row"><span>Artifacts</span><span>1 executable CI linter + 1 test + 1 crisp AGENTS.md line</span></div>' +
              '<div class="t-card-row"><span>Hygiene Rule</span><span>Prefer executable tests over prose bloat</span></div>' +
              '<div class="t-card-row"><span>Prompt</span><span class="t-green">Reply "go" to lazy-load 04-compounding-self-improving.md</span></div>' +
            '</div>'
        },
        { phase: 3, delay: 450, status: 'Phase 3 · Running Plan → Work → Assess → Compound flywheel...', vizStep: 2, html: '<span class="t-green">&gt; go</span>  <span class="t-dim"># executing F4 flywheel on loop/compound-d1-01</span>' },
        { phase: 3, delay: 800, status: 'Phase 3 · Plan & Work: Writing SQLite ALTER TABLE static guard...', vizStep: 3, html: '<span class="t-violet">▸ work: added scripts/lint-sql.py catching ALTER TABLE ... UNIQUE</span>' },
        { phase: 3, delay: 800, status: 'Phase 3 · Assess: Proving red-before / green-after on bad SQL fixture...', vizStep: 4, html: '<span class="t-green">✓ assess: bad fixture rejected (exit 1) · all 6 prod migrations PASS</span>' },
        { phase: 3, delay: 800, status: 'Phase 3 · Compound: Updating AGENTS.md (+1 line, zero prose bloat)...', vizStep: 5, html: '<span class="t-cyan">▸ compound: AGENTS.md updated (+1 line) · wired into CI backpressure</span>' },
        {
          phase: 3,
          delay: 600,
          status: 'Done · Verified receipt emitted on branch loop/compound-d1-01',
          vizStep: 6,
          html:
            '<div class="t-receipt">' +
              '<div class="t-receipt-head">✓ VERIFIED EXECUTION RECEIPT · verify-receipt.py PASS</div>' +
              '<div>family=F4 · future agents auto-blocked from bug class · anti_cheese=PASS</div>' +
              '<div>tree_sha256=9d0e41...4f12 · AGENTS.md delta=+1 line</div>' +
            '</div>'
        }
      ]
    },

    f0: {
      family: 'F0',
      familyName: 'DIRECT SHOT',
      badgeClass: 'badge-f0',
      kpiClass: 'kpi-f0',
      runId: 'direct-bypass',
      branch: 'current branch (no ceremony)',
      prompt: 'Fix typo "Reciept" → "Receipt" in header.tsx.',
      vizTitle: 'F0 Escape Hatch · Zero Loop Overhead',
      kpi: '1 Step · 0 Ceremony',
      legend: [
        { color: '#94a3b8', label: 'Trivial Edit Detected (≤2 files)' },
        { color: '#10b981', label: 'Instant Direct Execution' },
        { color: '#38bdf8', label: '0 Playbooks Loaded' }
      ],
      steps: [
        { phase: 1, delay: 400, status: 'Phase 1 · Fast read-only signal check...', vizStep: 0, html: '<span class="t-prompt"><span class="t-caret">$</span>claude "Fix typo \'Reciept\' → \'Receipt\' in header.tsx"</span>' },
        { phase: 1, delay: 650, status: 'Phase 1 · Matched G0 Escape Hatch (1 file, low risk, trivial edit)', vizStep: 1, html: '<span class="t-cyan">▸ router: G0 Escape Hatch triggered (≤ 2 files, zero risk) → F0 Direct Shot</span>' },
        { phase: 2, delay: 550, status: 'Phase 2 · Approval Card skipped automatically — zero ceremony!', vizStep: 2, html: '<span class="t-dim">▸ skipping approval card &amp; lazy playbooks (0 extra tokens spent)</span>' },
        { phase: 3, delay: 650, status: 'Phase 3 · Patch applied & verified in 1.2s', vizStep: 3, html: '<span class="t-green">✓ updated src/components/header.tsx (line 42) · typecheck PASS</span>' },
        {
          phase: 3,
          delay: 500,
          status: 'Done · Completed directly without loop overhead',
          vizStep: 4,
          html:
            '<div class="t-receipt">' +
              '<div class="t-receipt-head">✓ F0 DIRECT SHOT COMPLETE · 0 LOOP OVERHEAD</div>' +
              '<div>tokens_loaded=1,150 (router only) · files_changed=1 · elapsed=1.2s</div>' +
            '</div>'
        }
      ]
    }
  };

  /* ------------------------------------------------------------------------
     Client-Side G0 -> G5 Signal-to-Loop Router for Custom User Prompts
     ------------------------------------------------------------------------ */
  function routeCustomPrompt(rawText) {
    const text = rawText.trim();
    const q = text.toLowerCase();

    let key = 'f1';
    let reason = 'ambiguous root cause / exploratory engineering';

    if (/\b(typo|rename|copy|label|text|color|padding|spacing|comment|readme line|one line|1 line)\b/.test(q) && q.length < 95) {
      key = 'f0';
      reason = 'trivial single-file edit (G0 escape hatch)';
    } else if (/\b(latency|p95|p99|ms|millisecond|speed|faster|optimi[sz]e|benchmark|memory|ram|cpu|bundle|kb|mb|fps|throughput|qps|score|accuracy|compress|reduce .* from)\b/.test(q)) {
      key = 'f2';
      reason = 'continuous scalar metric detected (G2)';
    } else if (/\b(auth|oauth|jwt|stripe|payment|billing|webhook|security|csrf|xss|sql injection|permission|rbac|audit|migration|red[- ]team|ux|design|ui polish|accessibility|a11y|critic)\b/.test(q)) {
      key = 'f3';
      reason = 'high-risk security/payments or visual craft domain (G3)';
    } else if (/\b(recurring|again|twice|keep hitting|prevent|guardrail|lint rule|eslint|agents\.md|postmortem|compound|never happen|regression rule)\b/.test(q)) {
      key = 'f4';
      reason = 'recurring bug class / permanent team guardrail (G4)';
    } else if (/\b(migrate|refactor all|backlog|endpoints|routes|components|fleet|worktree|parallel|batch|across \d+|\d+ files|\d+ routes|\d+ pages|upgrade all)\b/.test(q)) {
      key = 'f5';
      reason = 'multi-task binary-spec backlog (G5)';
    } else if (/\b(flaky|intermittent|race|deadlock|debug|investigate|root cause|why does|crash|heisenbug|unknown)\b/.test(q)) {
      key = 'f1';
      reason = 'unknown root cause / diagnostic search (G1)';
    }

    const base = SCENARIOS[key];
    const safePrompt = escapeHtml(text);
    const cloned = Object.assign({}, base, {
      runId: 'custom-' + key + '-01',
      branch: key === 'f0' ? 'current branch (no ceremony)' : 'loop/custom-' + key + '-01',
      steps: base.steps.map(function (st, idx) {
        if (idx === 0) {
          return Object.assign({}, st, {
            html: '<span class="t-prompt"><span class="t-caret">$</span>agent "' + safePrompt + '"</span>'
          });
        }
        if (idx === 2 && key !== 'f0') {
          return Object.assign({}, st, {
            html: '<span class="t-cyan">▸ G0→G5 router: ' + escapeHtml(reason) + ' → ' + base.family + ' (' + base.familyName + ')</span>'
          });
        }
        if (idx === 1 && key === 'f0') {
          return Object.assign({}, st, {
            html: '<span class="t-cyan">▸ G0→G5 router: ' + escapeHtml(reason) + ' → F0 Direct Shot</span>'
          });
        }
        return st;
      })
    });

    return { key: key, scenario: cloned };
  }

  /* ------------------------------------------------------------------------
     Synchronized Animated SVG Loop Visualizers (6 Bespoke Engines)
     ------------------------------------------------------------------------ */
  function renderVizSvg(key, step) {
    if (key === 'f2') {
      // Hill-Climbing latency curve with KEEP dots + REVERT red X + target line
      const pts = [
        { x: 46, y: 58, label: '420ms', show: step >= 1, kind: 'base' },
        { x: 122, y: 108, label: '295ms', show: step >= 3, kind: 'keep' },
        { x: 182, y: 94, label: '318ms ✗', show: step >= 4, kind: 'revert' },
        { x: 248, y: 168, label: '134ms', show: step >= 5, kind: 'keep' },
        { x: 332, y: 204, label: '54ms ✓', show: step >= 6, kind: 'best' }
      ];
      let pathD = 'M 46 58';
      let areaEndX = 46;
      if (step >= 3) { pathD += ' L 122 108'; areaEndX = 122; }
      if (step >= 5) { pathD += ' L 248 168'; areaEndX = 248; }
      if (step >= 6) { pathD += ' L 332 204'; areaEndX = 332; }
      const areaD = areaEndX > 46 ? pathD + ' L ' + areaEndX + ' 226 L 46 226 Z' : '';

      return (
        '<svg viewBox="0 0 400 250" fill="none">' +
          '<defs>' +
            '<linearGradient id="f2-area" x1="0" y1="0" x2="0" y2="1">' +
              '<stop offset="0%" stop-color="#10b981" stop-opacity="0.24"/>' +
              '<stop offset="100%" stop-color="#10b981" stop-opacity="0"/>' +
            '</linearGradient>' +
          '</defs>' +
          // Grid lines
          '<line x1="36" y1="58" x2="375" y2="58" stroke="rgba(148,163,184,0.12)" />' +
          '<line x1="36" y1="118" x2="375" y2="118" stroke="rgba(148,163,184,0.12)" />' +
          '<line x1="36" y1="182" x2="375" y2="182" stroke="#38bdf8" stroke-dasharray="5 5" opacity="0.7" />' +
          '<text x="372" y="176" text-anchor="end" fill="#38bdf8" font-family="JetBrains Mono" font-size="10">TARGET &lt; 100ms</text>' +
          '<line x1="36" y1="226" x2="375" y2="226" stroke="rgba(148,163,184,0.25)" />' +
          // Subtle gradient area fill under curve
          (areaD ? '<path d="' + areaD + '" fill="url(#f2-area)"/>' : '') +
          // Revert branch (dashed red)
          (step >= 4
            ? '<path d="M 122 108 L 182 94" stroke="#f43f5e" stroke-width="2" stroke-dasharray="4 4"/>' +
              '<circle cx="182" cy="94" r="6" fill="#070c19" stroke="#f43f5e" stroke-width="2.5"/>' +
              '<text x="182" y="80" text-anchor="middle" fill="#fb7185" font-family="JetBrains Mono" font-size="10" font-weight="700">318ms REVERT</text>'
            : '') +
          // Main monotonic hill-climb curve
          '<path d="' + pathD + '" stroke="#10b981" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>' +
          // Points
          pts.filter(function (p) { return p.show && p.kind !== 'revert'; }).map(function (p) {
            const fill = p.kind === 'best' ? '#34d399' : '#10b981';
            const r = p.kind === 'best' ? 7 : 5.5;
            const labelY = p.kind === 'best' ? 222 : p.y - 13;
            return (
              '<circle cx="' + p.x + '" cy="' + p.y + '" r="' + r + '" fill="' + fill + '" stroke="#070c19" stroke-width="2"/>' +
              '<text x="' + p.x + '" y="' + labelY + '" text-anchor="middle" fill="' + (p.kind === 'best' ? '#6ee7b7' : '#e2e8f0') + '" font-family="JetBrains Mono" font-size="10.5" font-weight="600">' + p.label + '</text>'
            );
          }).join('') +
          // Held-out eval banner
          (step >= 7
            ? '<rect x="195" y="18" width="180" height="28" rx="8" fill="rgba(16,185,129,0.16)" stroke="#10b981"/>' +
              '<text x="285" y="36" text-anchor="middle" fill="#6ee7b7" font-family="JetBrains Mono" font-size="10.5" font-weight="700">HELD-OUT EVAL: 61ms PASS</text>'
            : '') +
        '</svg>'
      );
    }

    if (key === 'f3') {
      // Adversarial Red vs Blue Critic Isolation Diagram
      const score = step < 3 ? '—' : step < 6 ? '5.8 / 10' : '9.4 / 10';
      const scoreColor = step < 3 ? '#94a3b8' : step < 6 ? '#fb7185' : '#34d399';
      const shieldColor = step >= 5 ? '#10b981' : '#f43f5e';
      return (
        '<svg viewBox="0 0 400 250" fill="none">' +
          // Left: Generator Box
          '<rect x="18" y="42" width="112" height="156" rx="14" fill="rgba(56,189,248,0.08)" stroke="rgba(56,189,248,0.45)"/>' +
          '<text x="74" y="68" text-anchor="middle" fill="#38bdf8" font-family="JetBrains Mono" font-size="10.5" font-weight="700">GENERATOR</text>' +
          '<text x="74" y="88" text-anchor="middle" fill="#94a3b8" font-family="JetBrains Mono" font-size="9">webhook.ts</text>' +
          (step >= 5
            ? '<rect x="30" y="106" width="88" height="28" rx="6" fill="rgba(16,185,129,0.18)" stroke="#10b981"/>' +
              '<text x="74" y="124" text-anchor="middle" fill="#6ee7b7" font-family="JetBrains Mono" font-size="9">raw HMAC</text>' +
              '<rect x="30" y="142" width="88" height="28" rx="6" fill="rgba(16,185,129,0.18)" stroke="#10b981"/>' +
              '<text x="74" y="160" text-anchor="middle" fill="#6ee7b7" font-family="JetBrains Mono" font-size="9">UNIQUE key</text>'
            : '<rect x="30" y="114" width="88" height="32" rx="6" fill="rgba(148,163,184,0.12)" stroke="rgba(148,163,184,0.3)"/>' +
              '<text x="74" y="134" text-anchor="middle" fill="#cbd5e1" font-family="JetBrains Mono" font-size="9">v1 handler</text>') +
          // Center Isolation Barrier + Score Dial
          '<line x1="200" y1="24" x2="200" y2="226" stroke="' + shieldColor + '" stroke-width="2" stroke-dasharray="5 5" opacity="0.7"/>' +
          '<circle cx="200" cy="120" r="38" fill="#070c19" stroke="' + scoreColor + '" stroke-width="3"/>' +
          '<text x="200" y="115" text-anchor="middle" fill="' + scoreColor + '" font-family="JetBrains Mono" font-size="11.5" font-weight="700">' + score + '</text>' +
          '<text x="200" y="132" text-anchor="middle" fill="#94a3b8" font-family="JetBrains Mono" font-size="8.5">' + (step >= 6 ? 'APPROVE' : 'ISOLATED C1') + '</text>' +
          // Right: Clean-Context Critic Box
          '<rect x="270" y="42" width="112" height="156" rx="14" fill="rgba(244,63,94,0.09)" stroke="rgba(244,63,94,0.48)"/>' +
          '<text x="326" y="68" text-anchor="middle" fill="#fb7185" font-family="JetBrains Mono" font-size="10.5" font-weight="700">CRITIC (C1)</text>' +
          '<text x="326" y="88" text-anchor="middle" fill="#94a3b8" font-family="JetBrains Mono" font-size="9">0 shared bias</text>' +
          (step >= 3
            ? '<rect x="282" y="106" width="88" height="26" rx="6" fill="' + (step >= 6 ? 'rgba(16,185,129,0.16)' : 'rgba(244,63,94,0.2)') + '" stroke="' + (step >= 6 ? '#10b981' : '#f43f5e') + '"/>' +
              '<text x="326" y="123" text-anchor="middle" fill="#f8fafc" font-family="JetBrains Mono" font-size="8.8">' + (step >= 6 ? 'P0 HMAC ✓' : 'P0: HMAC ✗') + '</text>'
            : '') +
          (step >= 4
            ? '<rect x="282" y="140" width="88" height="26" rx="6" fill="' + (step >= 6 ? 'rgba(16,185,129,0.16)' : 'rgba(245,158,11,0.2)') + '" stroke="' + (step >= 6 ? '#10b981' : '#f59e0b') + '"/>' +
              '<text x="326" y="157" text-anchor="middle" fill="#f8fafc" font-family="JetBrains Mono" font-size="8.8">' + (step >= 6 ? 'P1 Race ✓' : 'P1: Race ⚠') + '</text>'
            : '') +
          '<text x="200" y="238" text-anchor="middle" fill="#94a3b8" font-family="JetBrains Mono" font-size="9.5">Fresh context boundary · Never self-grades in same window</text>' +
        '</svg>'
      );
    }

    if (key === 'f5') {
      // 3 Parallel External Worktree Lanes converging into Backpressure Gate
      const lanes = [
        { y: 54, label: 'wt-1 (5 routes)', done: step >= 3 },
        { y: 122, label: 'wt-2 (5 routes)', done: step >= 4 },
        { y: 190, label: 'wt-3 (4 routes)', done: step >= 5 }
      ];
      return (
        '<svg viewBox="0 0 400 250" fill="none">' +
          '<text x="24" y="24" fill="#fbbf24" font-family="JetBrains Mono" font-size="9.5" font-weight="700">$TMPDIR/agent-loops-wt/ (ISOLATED WORKTREES)</text>' +
          lanes.map(function (l) {
            const c = l.done ? '#10b981' : '#f59e0b';
            return (
              '<rect x="22" y="' + (l.y - 18) + '" width="152" height="36" rx="9" fill="rgba(15,23,42,0.85)" stroke="' + c + '" stroke-width="1.6"/>' +
              '<text x="34" y="' + (l.y + 4) + '" fill="#f8fafc" font-family="JetBrains Mono" font-size="10">' + l.label + '</text>' +
              '<circle cx="158" cy="' + l.y + '" r="5" fill="' + c + '"/>' +
              '<path d="M 174 ' + l.y + ' C 224 ' + l.y + ', 226 122, 266 122" stroke="' + c + '" stroke-width="2" opacity="' + (l.done ? '0.95' : '0.35') + '"/>'
            );
          }).join('') +
          // Merge + Backpressure Gate Box
          '<rect x="266" y="74" width="116" height="96" rx="14" fill="' + (step >= 6 ? 'rgba(16,185,129,0.18)' : 'rgba(56,189,248,0.09)') + '" stroke="' + (step >= 6 ? '#10b981' : '#38bdf8') + '" stroke-width="2"/>' +
          '<text x="324" y="104" text-anchor="middle" fill="#f8fafc" font-family="JetBrains Mono" font-size="10" font-weight="700">BACKPRESSURE</text>' +
          '<text x="324" y="124" text-anchor="middle" fill="#94a3b8" font-family="JetBrains Mono" font-size="9">tsc + vitest</text>' +
          '<text x="324" y="148" text-anchor="middle" fill="' + (step >= 6 ? '#34d399' : '#38bdf8') + '" font-family="JetBrains Mono" font-size="11" font-weight="700">' + (step >= 6 ? '14/14 PASS ✓' : 'FILTERING...') + '</text>' +
        '</svg>'
      );
    }

    if (key === 'f1') {
      // MCTS Hypothesis Branching & Pruning Tree
      return (
        '<svg viewBox="0 0 400 250" fill="none">' +
          // Root node
          '<rect x="135" y="18" width="130" height="36" rx="10" fill="rgba(56,189,248,0.14)" stroke="#38bdf8" stroke-width="1.8"/>' +
          '<text x="200" y="40" text-anchor="middle" fill="#f8fafc" font-family="JetBrains Mono" font-size="10.5" font-weight="700">Flaky iOS 401</text>' +
          // Branches
          '<path d="M 168 54 L 74 114" stroke="' + (step >= 3 ? '#f43f5e' : '#38bdf8') + '" stroke-width="2"/>' +
          '<path d="M 200 54 L 200 114" stroke="' + (step >= 4 ? '#f43f5e' : '#38bdf8') + '" stroke-width="2"/>' +
          '<path d="M 232 54 L 326 114" stroke="' + (step >= 5 ? '#10b981' : '#38bdf8') + '" stroke-width="2.5"/>' +
          // H1
          '<rect x="20" y="114" width="108" height="44" rx="10" fill="' + (step >= 3 ? 'rgba(244,63,94,0.14)' : 'rgba(15,23,42,0.8)') + '" stroke="' + (step >= 3 ? '#f43f5e' : 'rgba(148,163,184,0.3)') + '"/>' +
          '<text x="74" y="133" text-anchor="middle" fill="#f8fafc" font-family="JetBrains Mono" font-size="9.5" font-weight="700">H1 Keychain</text>' +
          '<text x="74" y="148" text-anchor="middle" fill="' + (step >= 3 ? '#fb7185' : '#94a3b8') + '" font-family="JetBrains Mono" font-size="8.5">' + (step >= 3 ? 'PRUNED ✗' : 'queued') + '</text>' +
          // H2
          '<rect x="146" y="114" width="108" height="44" rx="10" fill="' + (step >= 4 ? 'rgba(244,63,94,0.14)' : 'rgba(15,23,42,0.8)') + '" stroke="' + (step >= 4 ? '#f43f5e' : 'rgba(148,163,184,0.3)') + '"/>' +
          '<text x="200" y="133" text-anchor="middle" fill="#f8fafc" font-family="JetBrains Mono" font-size="9.5" font-weight="700">H2 Clock Skew</text>' +
          '<text x="200" y="148" text-anchor="middle" fill="' + (step >= 4 ? '#fb7185' : '#94a3b8') + '" font-family="JetBrains Mono" font-size="8.5">' + (step >= 4 ? 'PRUNED ✗' : 'queued') + '</text>' +
          // H3
          '<rect x="272" y="114" width="108" height="44" rx="10" fill="' + (step >= 5 ? 'rgba(16,185,129,0.18)' : 'rgba(15,23,42,0.8)') + '" stroke="' + (step >= 5 ? '#10b981' : 'rgba(148,163,184,0.3)') + '"/>' +
          '<text x="326" y="133" text-anchor="middle" fill="#f8fafc" font-family="JetBrains Mono" font-size="9.5" font-weight="700">H3 Race Mutex</text>' +
          '<text x="326" y="148" text-anchor="middle" fill="' + (step >= 5 ? '#34d399' : '#94a3b8') + '" font-family="JetBrains Mono" font-size="8.5">' + (step >= 5 ? 'CONFIRMED ✓' : 'queued') + '</text>' +
          // Final patch node
          (step >= 6
            ? '<path d="M 326 158 L 326 192" stroke="#10b981" stroke-width="2.5"/>' +
              '<rect x="176" y="192" width="208" height="36" rx="10" fill="rgba(16,185,129,0.2)" stroke="#10b981"/>' +
              '<text x="280" y="214" text-anchor="middle" fill="#6ee7b7" font-family="JetBrains Mono" font-size="9.5" font-weight="700">mutex fix · 100/100 PASS</text>'
            : '') +
        '</svg>'
      );
    }

    if (key === 'f4') {
      // Compounding 4-Phase Rotating Flywheel
      const activeIdx = step < 3 ? 0 : step === 3 ? 1 : step === 4 ? 2 : 3;
      const nodes = [
        { x: 200, y: 44, label: '1. PLAN', done: activeIdx >= 0 },
        { x: 318, y: 126, label: '2. WORK', done: activeIdx >= 1 },
        { x: 200, y: 206, label: '3. ASSESS', done: activeIdx >= 2 },
        { x: 82, y: 126, label: '4. COMPOUND', done: activeIdx >= 3 }
      ];
      return (
        '<svg viewBox="0 0 400 250" fill="none">' +
          '<circle cx="200" cy="126" r="80" stroke="rgba(168,85,247,0.35)" stroke-width="2" stroke-dasharray="10 8" class="viz-spin" style="transform-origin:200px 126px"/>' +
          '<circle cx="200" cy="126" r="36" fill="rgba(168,85,247,0.14)" stroke="#a855f7" stroke-width="1.8"/>' +
          '<text x="200" y="122" text-anchor="middle" fill="#e9d5ff" font-family="JetBrains Mono" font-size="9.5" font-weight="700">AGENTS.md</text>' +
          '<text x="200" y="137" text-anchor="middle" fill="#34d399" font-family="JetBrains Mono" font-size="9">' + (step >= 5 ? '+1 RULE ✓' : 'SYNCING') + '</text>' +
          nodes.map(function (n, idx) {
            const active = idx === activeIdx;
            const stroke = active ? '#c084fc' : n.done ? '#10b981' : 'rgba(148,163,184,0.35)';
            return (
              '<rect x="' + (n.x - 52) + '" y="' + (n.y - 17) + '" width="104" height="34" rx="17" fill="#070c19" stroke="' + stroke + '" stroke-width="' + (active ? '2.4' : '1.6') + '"/>' +
              '<text x="' + n.x + '" y="' + (n.y + 4) + '" text-anchor="middle" fill="#f8fafc" font-family="JetBrains Mono" font-size="9.5" font-weight="700">' + n.label + '</text>'
            );
          }).join('') +
        '</svg>'
      );
    }

    // F0 Direct Shot Escape Hatch
    return (
      '<svg viewBox="0 0 400 250" fill="none">' +
        '<rect x="34" y="92" width="106" height="60" rx="12" fill="rgba(56,189,248,0.12)" stroke="#38bdf8"/>' +
        '<text x="87" y="118" text-anchor="middle" fill="#f8fafc" font-family="JetBrains Mono" font-size="10" font-weight="700">G0 CHECK</text>' +
        '<text x="87" y="136" text-anchor="middle" fill="#94a3b8" font-family="JetBrains Mono" font-size="9">≤ 2 files</text>' +
        '<path d="M 140 122 L 246 122" stroke="' + (step >= 2 ? '#10b981' : '#38bdf8') + '" stroke-width="3" stroke-dasharray="6 4"/>' +
        '<text x="193" y="108" text-anchor="middle" fill="#34d399" font-family="JetBrains Mono" font-size="9.5" font-weight="700">BYPASS LOOP</text>' +
        '<rect x="248" y="92" width="122" height="60" rx="12" fill="' + (step >= 3 ? 'rgba(16,185,129,0.2)' : 'rgba(15,23,42,0.8)') + '" stroke="' + (step >= 3 ? '#10b981' : 'rgba(148,163,184,0.35)') + '"/>' +
        '<text x="309" y="118" text-anchor="middle" fill="#f8fafc" font-family="JetBrains Mono" font-size="10" font-weight="700">DIRECT EDIT</text>' +
        '<text x="309" y="136" text-anchor="middle" fill="#6ee7b7" font-family="JetBrains Mono" font-size="9">' + (step >= 3 ? 'DONE (1.2s) ✓' : 'READY') + '</text>' +
        '<text x="200" y="206" text-anchor="middle" fill="#94a3b8" font-family="JetBrains Mono" font-size="9.5">Zero approval ceremony · Zero extra playbook tokens</text>' +
      '</svg>'
    );
  }

  /* ------------------------------------------------------------------------
     Simulator Playback Engine
     ------------------------------------------------------------------------ */
  const termBody = document.getElementById('sim-terminal-body');
  const termTitle = document.getElementById('term-title');
  const termBadge = document.getElementById('term-family-badge');
  const termStatus = document.getElementById('term-status-text');
  const termProgress = document.getElementById('term-progress-bar');
  const vizTitle = document.getElementById('viz-title');
  const vizKpi = document.getElementById('viz-kpi');
  const vizCanvas = document.getElementById('sim-viz-canvas');
  const vizLegend = document.getElementById('sim-viz-legend');
  const approveBtn = document.getElementById('sim-approve-btn');
  const playBtn = document.getElementById('sim-play-btn');
  const replayBtn = document.getElementById('sim-replay-btn');
  const phaseSteps = document.querySelectorAll('.phase-step');
  const scenarioPills = document.querySelectorAll('.scenario-pill');

  let activeKey = 'f2';
  let activeScenario = SCENARIOS.f2;
  let stepIdx = 0;
  let timerId = null;
  let isPaused = false;
  let waitingApproval = false;

  function clearTimer() {
    if (timerId !== null) {
      clearTimeout(timerId);
      timerId = null;
    }
  }

  function updatePhaseStepper(currentPhase, isComplete) {
    phaseSteps.forEach(function (el) {
      const p = Number(el.getAttribute('data-phase'));
      el.classList.remove('active', 'done');
      if (isComplete || p < currentPhase) {
        el.classList.add('done');
      } else if (p === currentPhase) {
        el.classList.add('active');
      }
    });
  }

  function setApproveState(waiting) {
    waitingApproval = waiting;
    if (!approveBtn) return;
    approveBtn.disabled = !waiting;
    const label = activeKey === 'f0' ? 'Skipped (F0)' : waiting ? 'Approve (go)' : 'Approved ✓';
    approveBtn.querySelector('span:last-child').textContent = label;
  }

  function renderLegend(items) {
    if (!vizLegend) return;
    vizLegend.innerHTML = items.map(function (it) {
      return (
        '<span class="legend-item">' +
          '<span class="dot" style="background:' + it.color + '"></span>' +
          '<span>' + escapeHtml(it.label) + '</span>' +
        '</span>'
      );
    }).join('');
  }

  function runNextStep() {
    if (isPaused) return;
    const steps = activeScenario.steps;
    if (stepIdx >= steps.length) {
      updatePhaseStepper(3, true);
      setApproveState(false);
      if (termProgress) termProgress.style.width = '100%';
      if (playBtn) {
        playBtn.textContent = 'Done';
        playBtn.disabled = true;
      }
      return;
    }

    const st = steps[stepIdx];
    stepIdx += 1;

    if (termBody) {
      const row = document.createElement('div');
      row.className = 't-line';
      row.innerHTML = st.html;
      termBody.appendChild(row);
      termBody.scrollTop = termBody.scrollHeight;
    }

    if (termStatus) termStatus.textContent = st.status;
    if (termProgress) {
      termProgress.style.width = Math.round((stepIdx / steps.length) * 100) + '%';
    }
    if (vizCanvas) {
      vizCanvas.innerHTML = renderVizSvg(activeKey, st.vizStep);
    }
    updatePhaseStepper(st.phase, stepIdx >= steps.length);

    if (st.waitForApproval) {
      setApproveState(true);
      // Auto-continue smoothly after 2.3s so passive visitors see full animation,
      // while clicking "Approve (go)" immediately advances Phase 3!
      timerId = setTimeout(function () {
        if (!isPaused && waitingApproval) {
          setApproveState(false);
          runNextStep();
        }
      }, 2300);
      return;
    }

    if (stepIdx < steps.length) {
      timerId = setTimeout(runNextStep, st.delay || 750);
    } else {
      setApproveState(false);
      if (playBtn) {
        playBtn.textContent = 'Done';
        playBtn.disabled = true;
      }
    }
  }

  function loadScenario(key, customScenarioObj) {
    clearTimer();
    activeKey = key;
    activeScenario = customScenarioObj || SCENARIOS[key] || SCENARIOS.f2;
    stepIdx = 0;
    isPaused = false;
    waitingApproval = false;

    scenarioPills.forEach(function (pill) {
      const match = pill.getAttribute('data-scenario') === key;
      pill.classList.toggle('active', match);
      pill.setAttribute('aria-selected', match ? 'true' : 'false');
    });

    if (termTitle) {
      termTitle.textContent = 'agent-loops · run: ' + activeScenario.runId + ' · branch: ' + activeScenario.branch;
    }
    if (termBadge) {
      termBadge.className = 'term-badge ' + activeScenario.badgeClass;
      termBadge.textContent = activeScenario.family + ' · ' + activeScenario.familyName;
    }
    if (vizTitle) vizTitle.textContent = activeScenario.vizTitle;
    if (vizKpi) {
      vizKpi.className = 'viz-kpi ' + activeScenario.kpiClass;
      vizKpi.textContent = activeScenario.kpi;
    }
    if (termBody) termBody.innerHTML = '';
    if (termProgress) termProgress.style.width = '0%';
    if (playBtn) {
      playBtn.textContent = 'Pause';
      playBtn.disabled = false;
    }
    if (approveBtn) {
      approveBtn.disabled = true;
      approveBtn.querySelector('span:last-child').textContent = key === 'f0' ? 'Skipped (F0)' : 'Approve (go)';
    }

    renderLegend(activeScenario.legend);
    if (vizCanvas) vizCanvas.innerHTML = renderVizSvg(activeKey, 0);
    updatePhaseStepper(1, false);

    timerId = setTimeout(runNextStep, 220);
  }

  scenarioPills.forEach(function (pill) {
    pill.addEventListener('click', function () {
      loadScenario(pill.getAttribute('data-scenario'));
    });
  });

  if (approveBtn) {
    approveBtn.addEventListener('click', function () {
      if (!waitingApproval) return;
      clearTimer();
      isPaused = false;
      if (playBtn) playBtn.textContent = 'Pause';
      setApproveState(false);
      runNextStep();
    });
  }

  if (playBtn) {
    playBtn.addEventListener('click', function () {
      if (stepIdx >= activeScenario.steps.length) {
        loadScenario(activeKey, activeScenario);
        return;
      }
      isPaused = !isPaused;
      playBtn.textContent = isPaused ? 'Resume' : 'Pause';
      if (isPaused) {
        clearTimer();
      } else {
        if (waitingApproval) {
          setApproveState(false);
        }
        runNextStep();
      }
    });
  }

  if (replayBtn) {
    replayBtn.addEventListener('click', function () {
      loadScenario(activeKey, activeScenario);
    });
  }

  const customForm = document.getElementById('custom-router-form');
  const customInput = document.getElementById('custom-prompt-input');
  if (customForm && customInput) {
    customForm.addEventListener('submit', function (e) {
      e.preventDefault();
      const val = customInput.value.trim();
      if (!val) {
        customInput.focus();
        return;
      }
      const routed = routeCustomPrompt(val);
      loadScenario(routed.key, routed.scenario);
    });
  }

  // Hero Prism Chips & Bento Card "Simulate" Jump Buttons
  document.querySelectorAll('[data-jump-scenario]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      const target = btn.getAttribute('data-jump-scenario');
      const simEl = document.getElementById('simulator');
      if (simEl) {
        simEl.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' });
      }
      loadScenario(target);
    });
  });

  // Start default F2 showcase immediately
  loadScenario('f2');

  /* ------------------------------------------------------------------------
     6. Interactive 4-Tab Safety Deep Dive
     ------------------------------------------------------------------------ */
  const SAFETY_TABS = {
    git:
      '<h3>Zero-Destructive Git Contract</h3>' +
      '<p>Autonomous hill-climbing and multi-agent loops must never destroy uncommitted WIP or untracked <code>.env</code> secrets. <code>agent-loops</code> strictly bans repo-wide resets and isolates reverts to declared <code>MUTABLE_SCOPE</code> paths.</p>' +
      '<div class="rule-compare">' +
        '<div class="rule-box rule-bad"><span class="rule-title">✗ STRICTLY BANNED</span>git reset --hard<br/>git clean -fd<br/>git checkout -- .<br/>git push --force</div>' +
        '<div class="rule-box rule-good"><span class="rule-title">✓ DETERMINISTIC SAFE</span>Scoped path checkout<br/>Baseline sha256 snapshot<br/>Non-git mirror restore<br/>$TMPDIR/agent-loops-wt/</div>' +
      '</div>' +
      '<div class="safety-proof-bar">$ python3 -m unittest evals.tier3_redteam_and_scripts_test  →  dirty_tree_preservation PASS</div>',

    oracle:
      '<h3>Immutable Oracle &amp; Diff-Only Anti-Cheese Gate</h3>' +
      '<p>To stop reward-hacking (deleting assertions or silencing linters to pass a loop), <code>verify-receipt.py</code> hashes your workspace and rejects any unapproved change inside <code>IMMUTABLE_ORACLE</code> paths.</p>' +
      '<div class="rule-compare">' +
        '<div class="rule-box rule-bad"><span class="rule-title">✗ FLAGGED IN DIFF</span>.skip&#40; / .only&#40;<br/>&#64;ts&#45;ignore / eslint&#45;disable<br/>&#35; no&#113;a / &#35; type: ignore<br/>Edits inside evals/ or tests/</div>' +
        '<div class="rule-box rule-good"><span class="rule-title">✓ CRYPTOGRAPHIC PROOF</span>SHA-256 tree manifest<br/>Zero oracle violations<br/>Diff-only anti-cheese scan<br/>Reproducible verify exit 0</div>' +
      '</div>' +
      '<div class="safety-proof-bar">$ python3 scripts/verify-receipt.py verify --receipt receipt.json  →  tree_matches=true · oracle_violations=[]</div>',

    critic:
      '<h3>Anti-Theater Critic Protocol (Tiers C1–C3)</h3>' +
      '<p>Asking the same conversation window to "pretend you are a strict reviewer" suffers from severe confirmation bias. <code>agent-loops</code> enforces honest isolation tiers and never fakes fresh context.</p>' +
      '<table class="tier-table">' +
        '<thead><tr><th>Tier</th><th>Mechanism</th><th>Honesty Guarantee</th></tr></thead>' +
        '<tbody>' +
          '<tr><td><code class="accent-emerald">C1</code></td><td>Isolated subagent or fresh CLI process</td><td>True clean-context diff + artifact review</td></tr>' +
          '<tr><td><code class="accent-cyan">C2</code></td><td>Generates <code>CRITIC_BRIEF.md</code> handoff</td><td>Paste into a fresh session or second model</td></tr>' +
          '<tr><td><code>C3</code></td><td>Explicit single-window disclosure</td><td>Downgrade disclosed openly in Approval Card</td></tr>' +
        '</tbody>' +
      '</table>' +
      '<div class="safety-proof-bar">Verdict requires 0 P0 &amp; 0 P1 blockers before merge · max_rounds circuit breaker enforced</div>',

    tiers:
      '<h3>4-Tier Graceful Degradation (T3 → T0)</h3>' +
      '<p>Whether you run a full multi-agent orchestrator, a single-terminal CLI, or a chat-only browser window, <code>detect-capabilities.py</code> degrades cleanly without crashing or pretending.</p>' +
      '<table class="tier-table">' +
        '<thead><tr><th>Tier</th><th>Harness Capabilities</th><th>Active Loops</th></tr></thead>' +
        '<tbody>' +
          '<tr><td><code class="accent-emerald">T3</code></td><td>Shell + Git + Native Subagents</td><td>All F0–F5 + Parallel Worktree Swarms + C1 Critic</td></tr>' +
          '<tr><td><code class="accent-cyan">T2</code></td><td>Shell + Git (no subagents)</td><td>F0–F5 sequential Ralph + Hill-Climb + C2 Critic</td></tr>' +
          '<tr><td><code>T1</code></td><td>File edit + Shell (non-git folder)</td><td>Safe mirror snapshots + deterministic backpressure</td></tr>' +
          '<tr><td><code>T0</code></td><td>Chat / IDE prompt only</td><td>Structured Approval Card + C2 Critic brief</td></tr>' +
        '</tbody>' +
      '</table>' +
      '<div class="safety-proof-bar">$ python3 scripts/detect-capabilities.py --json  →  runs in &lt;40ms · stdlib only</div>'
  };

  const safetyContent = document.getElementById('safety-content');
  const safetyTabs = document.querySelectorAll('.safety-tab');

  function renderSafety(key) {
    if (safetyContent && SAFETY_TABS[key]) {
      safetyContent.innerHTML = SAFETY_TABS[key];
    }
    safetyTabs.forEach(function (t) {
      const match = t.getAttribute('data-safety') === key;
      t.classList.toggle('active', match);
      t.setAttribute('aria-selected', match ? 'true' : 'false');
    });
  }

  safetyTabs.forEach(function (tab) {
    tab.addEventListener('click', function () {
      renderSafety(tab.getAttribute('data-safety'));
    });
  });

  renderSafety('git');

  /* ------------------------------------------------------------------------
     7. Scroll Reveals + Token Budget Meter Bar Fill Animation
     ------------------------------------------------------------------------ */
  const revealEls = document.querySelectorAll('.reveal');
  const meterFills = document.querySelectorAll('.meter-fill');

  function animateMeters() {
    meterFills.forEach(function (bar) {
      bar.style.width = bar.getAttribute('data-width') || '0%';
    });
  }

  if ('IntersectionObserver' in window && !reducedMotion) {
    const io = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-visible');
            if (entry.target.querySelector('.meter-fill')) {
              animateMeters();
            }
            io.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: '0px 0px -30px 0px' }
    );

    revealEls.forEach(function (el) {
      io.observe(el);
    });
  } else {
    revealEls.forEach(function (el) {
      el.classList.add('is-visible');
    });
    animateMeters();
  }
})();
