# Optional native GPU API restriction profile

This standalone Firefox profile template disables direct website access to WebGL and WebGPU using native browser preferences, rather than altering reported graphics identity. This is separate from the Fingerprint Damper extension. It is not part of the XPI and is not installed or applied by the add-on.

## Opt in

1. Create a separate browsing profile in Firefox at `about:profiles`. In its Root Directory, check there is no existing `user.js` file. Do not copy over an existing configuration.
2. Close that profile. Copy the supplied `user.js` to its Root Directory, then reopen that profile.
3. In `about:config`, confirm `webgl.disabled` is true and `dom.webgpu.enabled` is false. If a preference is absent, do not assume the setting is effective on that browser version.

This can break web games, 3D maps, model viewers and other graphics-intensive sites. The browser may still use the GPU for compositing, media or other work. It does not isolate GPU queues or establish that arbitrary GPU side-channel leakage, including GPUScope, has been eliminated. It does not promise a particular fingerprint or anonymity outcome.

## Undo

**You can undo this without deleting your Firefox profile or losing its browsing data.**

1. Identify the dedicated profile you created using `about:profiles`. Close that profile, leaving your normal profile untouched.
2. In the dedicated profile's Root Directory, remove only the `user.js` file supplied by this template. Do not remove any other files, and do not delete the profile itself.
3. Reopen the dedicated profile and visit `about:config`. Search for `webgl.disabled` and use the native **Reset** control if the preference is modified. Repeat for `dom.webgpu.enabled`. If a preference is missing, leave it missing. Do not manually force either preference to a value: Firefox defaults can vary by version and platform.
4. Restart the dedicated profile and confirm the preferences are at their browser defaults. If a preference still appears modified, check whether another user or administrator configuration manages it; do not overwrite that configuration.

Removing the file alone is insufficient because Firefox persists preference values in the profile. The normal profile is unaffected. Restoring defaults does not guarantee that graphics APIs are available on every device or browser version.

For details on the native Reset control, see [Mozilla's about:config guide](https://support.mozilla.org/en-US/kb/about-config-editor-firefox).

References: [Mozilla WebGL instructions](https://support.mozilla.org/en-US/kb/upgrade-graphics-drivers-use-hardware-acceleration#w_disabling-webgl), [Mozilla WebGPU preference handling](https://bugzilla.mozilla.org/show_bug.cgi?id=1987533), [Firefox profile manager](https://support.mozilla.org/en-US/kb/profile-manager-create-remove-switch-firefox-profiles).

## Validation (2026-12-28)

- Syntax and isolated preference-call check: exactly the two expected preference assignments, no additional actions.
- Official Firefox 162.0.1 Linux release archive: SHA-256 verified against Mozilla's release checksum list. Started separate clean and restricted local headless profiles and rendered a local-only capability page. Both exited successfully and displayed WebGL 1/2 unavailable, WebGPU unavailable, and 2D canvas available. The restricted profile recorded `webgl.disabled = true`; WebGPU is already disabled by default on this configuration. The screenshots matched exactly. **This is a startup/compatibility check, not evidence that the settings changed GPU access on GPU-capable hardware.** No side-channel attack was run.
- Independent source review confirmed the documented names and platform caveats. No current side-channel mitigation effectiveness is established. Recheck preferences after major Firefox updates.

### Windows desktop acceptance

Firefox 162.0.2 on Windows 11, on the user's RTX 4080 SUPER desktop. Two clean isolated headless profiles opened a local static page; the restricted profile used a byte-identical copy of the committed configuration (SHA-256 `ac16f12110e6706aee1eab138985e59990bf3e25f19e6792593e898d6edc42f0`). Both preferences persisted and both launches exited successfully.

| Local API availability | Default profile | Restricted profile |
| --- | --- | --- |
| WebGL 1 context | Available | Unavailable |
| WebGL 2 context | Available | Unavailable |
| WebGPU interface | Available | Unavailable |
| 2D canvas | Available | Available |

A repeat of the restricted run with the exact committed file produced the same screenshot. This verifies direct API availability changed on this machine; not hardware scheduling isolation, general fingerprint anonymity, or a verified GPUScope countermeasure. No other tabs, third-party websites or attack scripts were tested; the normal profile was untouched.

### Restart and rollback acceptance

Using the same closed, disposable Windows Firefox 162.0.2 profile, verified three additional successful local-page launches:

| State | WebGL 1/2 | WebGPU interface | 2D canvas |
| --- | --- | --- | --- |
| Restart with exact configuration | Unavailable | Unavailable | Available |
| Remove only the supplied configuration file | Unavailable | Unavailable | Available |
| Reset exactly the two persisted preferences | Available | Available | Available |

The first two screenshots matched the original restricted screenshot byte-for-byte; both preference values remained persisted. For the third run, the two preference entries were removed from the closed disposable profile after backing up its preferences (a file-level equivalent of restoring defaults; the about:config reset UI itself was not tested). The baseline capabilities returned. This corroborates the rollback instructions and shows that deleting the template alone is insufficient. No normal Firefox profile or other system settings were changed.
