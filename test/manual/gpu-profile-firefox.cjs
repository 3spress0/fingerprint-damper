/* Local-only browser test for the optional manual profile panel.
 * Run from the repository with FIREFOX_BIN=/path/to/firefox node test/manual/gpu-profile-firefox.cjs
 * No extension installation, remote websites, or browser profile changes.
 */
'use strict';
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');

const root = path.resolve(__dirname, '../..');
const bin = process.env.FIREFOX_BIN;
if (!bin) throw new Error('Set FIREFOX_BIN to a Firefox executable.');
const markup = fs.readFileSync(path.join(root, 'src/options.html'), 'utf8');
const helper = fs.readFileSync(path.join(root, 'src/gpu-profile-ui.js'), 'utf8');
const expected = fs.readFileSync(path.join(root, 'profiles/gpu-restriction/user.js'), 'utf8')
  .split(/\r?\n/).filter(line => line.startsWith('user_pref(')).join('\n');
// Keep the actual options HTML and helper; do not activate any other extension scripts.
const fixture = markup.replace(/<script\b[^>]*>[^]*?<\/script>/gi, '')
  .replace('</body>', '<script src="/gpu-profile-ui.js"></script><script src="/harness.js"></script></body>');
const harness = `(async () => {
  const results = [];
  const check = (name, value) => results.push({name, pass: Boolean(value)});
  const field = document.getElementById('gpu-profile-config');
  const button = document.getElementById('gpu-profile-copy');
  const status = document.getElementById('gpu-profile-status');
  const details = field.closest('details');
  const expected = ${JSON.stringify(expected)};
  const settled = async () => {
    for (let i=0; button.disabled && i<100; i++) await new Promise(r=>setTimeout(r,25));
    if (button.disabled) throw Error('Copy operation did not settle');
  };
  const report = async (result) => fetch('/result', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(result)});
  try {
    check('manual settings exact and readonly', field.value === expected && field.readOnly);
    check('label associated with real DOM input', field.labels.length === 1 && field.labels[0].htmlFor === field.id);
    check('status polite, no automatic copy feedback', status.getAttribute('aria-live') === 'polite' && status.textContent === '');
    check('manual disclosure starts closed', !details.open);
    details.querySelector('summary').click();
    check('disclosure opens and copy control visible', details.open && !button.hidden && button.getClientRects().length > 0);
    // A synthetic click deliberately supplies no trusted user activation.
    button.click(); await settled();
    const nativeFallback = status.textContent.includes('manually');
    check('native clipboard rejection selects exact text', nativeFallback && document.activeElement === field && field.selectionStart === 0 && field.selectionEnd === field.value.length);
    let writes = 0, copied = '';
    Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText: async text => {writes++; copied=text;}}});
    button.click(); await settled();
    check('stubbed clipboard success copies exact text', writes === 1 && copied === expected && /copied/i.test(status.textContent));
    Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText: async () => {throw Error('denied');}}});
    button.click(); await settled();
    check('explicit rejection restores button and selects entire text', !button.disabled && document.activeElement === field && field.selectionEnd === field.value.length && !/settings copied/i.test(status.textContent));
    Object.defineProperty(navigator,'clipboard',{configurable:true,value:undefined});
    button.click(); await settled();
    check('unsupported clipboard fallback stays usable', !button.disabled && field.selectionEnd === field.value.length && /manually/.test(status.textContent));
    let resolve; writes = 0;
    Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText: () => {writes++;return new Promise(r=>{resolve=r;});}}});
    button.click(); button.click();
    check('duplicate click suppressed while pending', button.disabled && writes === 1);
    resolve(); await settled();
    check('button restores after pending copy', !button.disabled);
    await report({results, nativeFallback});
  } catch(e) { await report({results,error:String(e)}); }
})();`;
(async () => {
  const dir = fs.mkdtempSync(path.join(root, 'gpu-panel-test-'));
  let child;
  let timeout;
  let server;
  try {
    const report = await new Promise((resolve, reject) => {
      server = http.createServer((req,res) => {
        if(req.method === 'POST' && req.url === '/result') {
          let body='';
          req.on('data', chunk => body += chunk);
          req.on('end',()=>{res.end('ok');try{resolve(JSON.parse(body));}catch(e){reject(e);}});
          return;
        }
        const file = {'/': [fixture,'text/html'], '/gpu-profile-ui.js':[helper,'text/javascript'], '/harness.js':[harness,'text/javascript']}[req.url];
        if (!file) { res.writeHead(404);res.end();return; }
        res.writeHead(200, {'Content-Type':file[1]});res.end(file[0]);
      });
      server.on('error',reject);
      server.listen(0,'127.0.0.1',() => {
        const profile = path.join(dir,'profile');fs.mkdirSync(profile);
        child = spawn(bin,['--headless','-no-remote','-profile',profile,`http://127.0.0.1:${server.address().port}/`],{env:{...process.env,HOME:dir,XDG_CONFIG_HOME:dir,XDG_CACHE_HOME:dir},stdio:['ignore','ignore','inherit']});
        child.on('error',reject);
        child.on('exit',code => reject(Error('Firefox exited early: '+code)));
      });
      timeout = setTimeout(()=>reject(Error('Browser fixture timed out')),30000);
    });
    console.log(JSON.stringify(report,null,2));
    assert.equal(report.error,undefined);
    assert.equal(report.results.length,11);
    assert.ok(report.results.every(result=>result.pass),'Browser fixture assertion failed');
  } finally {
    clearTimeout(timeout);
    if(child && child.exitCode === null) {
      child.kill('SIGTERM');
      await new Promise(resolve=>{const timer=setTimeout(()=>{child.kill('SIGKILL');resolve();},3000);child.once('exit',()=>{clearTimeout(timer);resolve();});});
    }
    if(server) { server.closeAllConnections();server.close(); }
    fs.rmSync(dir,{recursive:true,force:true});
  }
})().catch(err=>{console.error(err.message);process.exitCode=1;});
