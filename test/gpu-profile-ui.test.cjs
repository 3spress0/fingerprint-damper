const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {test} = require('node:test');
const path = require('node:path');
const script = fs.readFileSync(path.join(__dirname, '../src/gpu-profile-ui.js'), 'utf8');
const template = 'user_pref("webgl.disabled", true);\nuser_pref("dom.webgpu.enabled", false);';
function fixture(clipboard, missing) {
  const actions=[]; let click;
  const button={disabled:false,addEventListener(type, cb){assert.equal(type,'click');click=cb;}};
  const field={value:template,focus(){actions.push('focus');},select(){actions.push('select');}};
  const status={textContent:''};
  const elements={'gpu-profile-copy':button,'gpu-profile-config':field,'gpu-profile-status':status};
  if(missing) delete elements[missing];
  const navigator=clipboard===undefined?{}:{clipboard};
  const document={getElementById(id){return elements[id]??null;}};
  vm.runInNewContext(script,{document,navigator},{timeout:1000});
  return {button,field,status,actions,click:()=>click?.()};
}
test('loads without copying or focusing',()=>{
 let calls=0; const f=fixture({writeText(){calls++;}});assert.equal(calls,0);assert.deepEqual(f.actions,[]);
});
test('one explicit click copies exact settings',async()=>{
 let calls=[];const f=fixture({async writeText(text){calls.push(text);}});await f.click();assert.deepEqual(calls,[template]);assert.match(f.status.textContent,/copied/i);assert.equal(f.button.disabled,false);
});
test('permission failure focuses selectable fallback, no false success',async()=>{
 const f=fixture({async writeText(){throw Error('Denied');}});await f.click();assert.deepEqual(f.actions,['focus','select']);assert.match(f.status.textContent,/manual|select|copy/i);assert.doesNotMatch(f.status.textContent,/\bcopied\b/i);assert.equal(f.button.disabled,false);
});
test('missing clipboard supports the manual fallback',async()=>{
 const f=fixture(undefined);await f.click();assert.deepEqual(f.actions,['focus','select']);assert.match(f.status.textContent,/manual|select|copy/i);
});
test('missing UI element does not throw',()=>{ for(const id of ['gpu-profile-copy','gpu-profile-config','gpu-profile-status']) assert.doesNotThrow(()=>fixture(undefined,id)); });
test('pending clipboard operation suppresses duplicate clicks',async()=>{
 let resolve; let calls=0; const f=fixture({writeText(){calls++;return new Promise(r=>{resolve=r;});}});
 const running=f.click(); assert.equal(f.button.disabled,true); await f.click(); assert.equal(calls,1); resolve(); await running; assert.equal(f.button.disabled,false);
});
test('the actual options markup has a labelled read-only manual fallback with exact text',()=>{
 const html=fs.readFileSync(path.join(__dirname,'../src/options.html'),'utf8');
 const match=html.match(/<textarea\b[^>]*id="gpu-profile-config"[^>]*>([\s\S]*?)<\/textarea>/);
 assert.ok(match); assert.match(match[0],/\breadonly\b/); assert.equal(match[1],template);
 assert.match(html,/<label for="gpu-profile-config">/);assert.match(html,/<p id="gpu-profile-status"[^>]*role="status"[^>]*aria-live="polite"/);
 assert.match(html,/<button id="gpu-profile-copy" type="button" hidden>/);assert.equal((html.match(/<script src="gpu-profile-ui\.js"><\/script>/g)||[]).length,1);
});
test('UI template matches the standalone profile assignments',()=>{
 const profile=fs.readFileSync(path.join(__dirname,'../profiles/gpu-restriction/user.js'),'utf8');
 const assignments=profile.split(/\r?\n/).filter(line=>line.startsWith('user_pref('));
 assert.equal(assignments.join('\n'),template);
});
test('helper contains no network, extension storage or settings API calls',()=>{
 assert.doesNotMatch(script,/\b(fetch|XMLHttpRequest|WebSocket|sendBeacon)\b|\b(browser|chrome)\s*\./);
});
