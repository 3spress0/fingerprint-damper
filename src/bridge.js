/* Fingerprint Damper - API-level fingerprint damping for Firefox.
 * Copyright (C) 2026 espress0
 * SPDX-License-Identifier: GPL-3.0-or-later
 *
 * This program is free software: you can redistribute it and/or modify it
 * under the terms of the GNU General Public License as published by the Free
 * Software Foundation, either version 3 of the License, or (at your option)
 * any later version. It is distributed WITHOUT ANY WARRANTY; without even the
 * implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
 * See the GNU General Public License (LICENSE) for more details.
 */

/*
 * Fingerprint Damper - isolated-world bridge.
 *
 * The MAIN-world script cannot touch browser.* APIs, and this script cannot
 * touch page objects. This file is the only link between them.
 *
 * detail is passed as a JSON *string* on purpose: strings clone cleanly across
 * Firefox's Xray boundary, whereas plain objects need cloneInto() and fail
 * silently if you forget.
 *
 * Bootstrap order: at document_start this script asks the background for the
 * current scoped seed, settings and pause state through runtime.sendMessage. That
 * wake also (re)creates the browser-session salt on the background side,
 * where storage.session is a supported trusted context. Shipped defaults stay
 * active until the asynchronous response arrives, so very early page reads
 * can precede configuration reconciliation - see README "Honest limitations".
 * (Firefox does not expose storage.session to content scripts, so a
 * session-storage fast path here would not work.)
 */
(() => {
  'use strict';

  const api = typeof browser !== 'undefined' ? browser : chrome;

  let lastForwarded = null;
  let requestId = 0;

  async function deliver() {
    const id = ++requestId;
    let res;
    try {
      res = await api.runtime.sendMessage({ type: 'getConfig' });
    } catch (_) {
      return;   // background not ready; shipped defaults stay in force
    }
    if (id !== requestId || !res || !res.settings ||
        typeof res.allowlisted !== 'boolean') return;
    try {
      document.dispatchEvent(new CustomEvent('__fpd_config', {
        detail: JSON.stringify({
          seed: res.seed,
          settings: res.settings,
          allowlisted: res.allowlisted
        })
      }));
      // Extension-only status; never return the seed or any sampled values.
      lastForwarded = {
        origin: location.origin,
        allowlisted: res.allowlisted,
        seeded: typeof res.seed === 'string' && /^[0-9a-f]{64}$/.test(res.seed),
        canvas: res.settings.canvas === true,
        webgl: res.settings.webgl === true
      };
    } catch (_) {}
  }

  // The MAIN script announces itself; if we missed it, deliver anyway.
  document.addEventListener('__fpd_ready', deliver, { once: true });
  deliver();

  // ------------------------------------------------------------- stats relay
  let pending = null;
  let timer = null;

  document.addEventListener('__fpd_stats', (ev) => {
    let counts;
    try { counts = JSON.parse(ev.detail); } catch (_) { return; }
    pending = counts;
    if (timer) return;
    timer = setTimeout(() => {
      timer = null;
      const payload = pending;
      pending = null;
      if (!payload) return;
      try {
        api.runtime.sendMessage({ type: 'stats', counts: payload, href: location.href });
      } catch (_) {}
    }, 700);
  });

  // The popup asks only the top-frame bridge what it forwarded. This
  // cannot prove that page-world hooks are installed or untampered.
  api.runtime.onMessage.addListener((msg) => {
    if (!msg) return;
    if (msg.type === 'tabConfigStatus') {
      return Promise.resolve(lastForwarded || { origin: location.origin, waiting: true });
    }
    if (msg.type === 'configChanged') deliver();
  });
})();
