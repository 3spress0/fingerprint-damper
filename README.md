<p align="center">
  <img src="icons/icon.svg" alt="Fingerprint Damper logo" width="80" height="80">
</p>

<h1 align="center">Fingerprint Damper</h1>

<p align="center">
  API-level fingerprint damping for Firefox.
</p>

<p align="center">
  <img alt="Firefox 142+" src="https://img.shields.io/badge/Firefox-142%2B-FF7139?logo=firefoxbrowser&logoColor=white">
  <img alt="Manifest V3" src="https://img.shields.io/badge/Manifest-V3-2b5fd9">
  <img alt="License GPL-3.0-or-later" src="https://img.shields.io/badge/license-GPL--3.0--or--later-blue">
</p>

## What is it?

Fingerprint Damper reduces browser fingerprinting by changing selected JavaScript APIs that expose identifying information.

It complements network blockers such as uBlock Origin:

**Network blockers** stop requests.
**Fingerprint Damper** changes what already-loaded scripts can read.

The goal is a consistent browser profile, not random values on every read.
Randomized surfaces use a seed scoped to the top-level and frame origins
for the browser session. Other protections keep their generic defaults.

## Protects

Default protections include:

* Canvas
* WebGL
* Hardware concurrency
* Device memory
* Battery information

Additional protections are available as optional features.

See [docs/coverage.md](docs/coverage.md) for details.

## Install

Requires **Firefox 142+**.

For development, load `manifest.json` through:

`about:debugging#/runtime/this-firefox`

A signed XPI can be installed normally.

## Test

```bash
node --test test/*.test.cjs
./package.sh --verify
```

## Check the current tab

Open the toolbar popup on the page you are testing. **Settings sent** means the
top-frame bridge forwarded the current Canvas and WebGL settings. **Pause sent**
means it forwarded the site's pause setting. **Not verified** means the bridge
hasn't confirmed the current settings; reload and check site access in Firefox.
These statuses do not prove the page-world hooks ran. Use an on/off canvas
comparison to verify behavior.

## Limitations

Fingerprint Damper is not a complete anti-fingerprinting solution.

Page scripts can detect some protections, workers are not fully covered, and fingerprinting methods outside JavaScript API access remain out of scope.

The extension complements, rather than replaces, [Firefox's built-in fingerprinting protection](https://support.mozilla.org/en-US/kb/firefox-protection-against-fingerprinting). Its interaction with native protections has not been independently evaluated.

Changing selected graphics API readouts does not isolate GPU activity between tabs or prevent GPU timing leaks. A changed hash or a successful diagnostic does not establish protection from such side channels. Some pages, including accessibility-related features, can behave differently when optional controls are enabled.

See [docs/coverage.md](docs/coverage.md).

## Experimental

An optional global lockdown mode provides much more aggressive browser-enforced restrictions.

See [docs/lockdown.md](docs/lockdown.md).

## Privacy

No telemetry. No analytics. No remote JavaScript. No browsing data is transmitted.

## License

[GPL-3.0-or-later](LICENSE)
