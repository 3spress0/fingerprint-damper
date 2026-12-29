// Optional Firefox profile configuration, separate from the extension.
// This reduces direct WebGL and WebGPU exposure, not all GPU side channels.
// Apply only to a dedicated profile with no existing user.js.
user_pref("webgl.disabled", true);
user_pref("dom.webgpu.enabled", false);
