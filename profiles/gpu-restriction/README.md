# Optional native GPU API restriction profile

This standalone Firefox profile template disables direct website access to WebGL and WebGPU using native browser preferences, rather than altering reported graphics identity. This is separate from the Fingerprint Damper extension. It is not part of the XPI and is not installed or applied by the add-on.

## Opt in

1. Create a separate browsing profile in Firefox at `about:profiles`. In its Root Directory, check there is no existing `user.js` file. Do not copy over an existing configuration.
2. Close that profile. Copy the supplied `user.js` to its Root Directory, then reopen that profile.
3. In `about:config`, confirm `webgl.disabled` is true and `dom.webgpu.enabled` is false. If a preference is absent, do not assume the setting is effective on that browser version.

This can break web games, 3D maps, model viewers and other graphics-intensive sites. The browser may still use the GPU for compositing, media or other work. It does not isolate GPU queues or establish that arbitrary GPU side-channel leakage, including GPUScope, has been eliminated. It does not promise a particular fingerprint or anonymity outcome.

## Undo

Close the dedicated profile and remove only the `user.js` file copied above. Reopen it and reset both preferences to their defaults in `about:config`; simply deleting `user.js` does not reset values already written to the profile. The main profile is unaffected.

References: [Mozilla WebGL instructions](https://support.mozilla.org/en-US/kb/upgrade-graphics-drivers-use-hardware-acceleration#w_disabling-webgl), [Mozilla WebGPU preference handling](https://bugzilla.mozilla.org/show_bug.cgi?id=1987533), [Firefox profile manager](https://support.mozilla.org/en-US/kb/profile-manager-create-remove-switch-firefox-profiles).

## Validation (2026-12-28)

- Syntax and isolated preference-call check: exactly the two expected preference assignments, no additional actions.
- Official Firefox 162.0.1 Linux release archive: SHA-256 verified against Mozilla's release checksum list. Started separate clean and restricted local headless profiles and rendered a local-only capability page. Both exited successfully and displayed WebGL 1/2 unavailable, WebGPU unavailable, and 2D canvas available. The restricted profile recorded `webgl.disabled = true`; WebGPU is already disabled by default on this configuration. The screenshots matched exactly. **This is a startup/compatibility check, not evidence that the settings changed GPU access on GPU-capable hardware.** No side-channel attack was run.
- Independent source review confirmed the documented names and platform caveats. A GPU-capable desktop acceptance check remains open; no current attack mitigation effectiveness is established. Recheck preferences after major Firefox updates.
