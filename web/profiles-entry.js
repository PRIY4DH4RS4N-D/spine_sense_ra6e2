/* Profile selection configures focus and coaching; it never diagnoses disease. */
(()=>{
 const $=id=>document.getElementById(id);let catalog=null,choice=localStorage.getItem('spinesense.profile5')||'',pending=null,lastState=null;
 const gate=document.createElement('div');gate.id='profile-gate';gate.className='profile-gate';gate.setAttribute('role','dialog');gate.setAttribute('aria-modal','true');gate.setAttribute('aria-labelledby','profile-entry-title');
 gate.innerHTML='<div class="profile-entry"><div class="profile-entry-top"><img src="mark.svg" alt=""><span>SPINESENSE / PERSONAL MOVEMENT STUDIO</span><span class="profile-step">01 / YOUR PROFILE</span></div><p class="eyebrow">A LITTLE CONTEXT. A MORE PERSONAL SESSION.</p><h1 id="profile-entry-title">Movement starts<br>with <em>you.</em></h1><p class="profile-entry-copy">Choose a condition you already know about, or Healthy individual. We will adapt the focus and coaching to your selection.</p><div id="profile-entry-cards" class="profile-entry-cards"></div><div class="profile-entry-bottom"><div><label class="entry-voice"><input id="entry-voice" type="checkbox" checked> Voice guidance</label><p>Profile choice is not a diagnosis. Condition-specific alerts need your clinician-approved settings.</p></div><button id="profile-entry-start" class="primary" disabled>Open my studio <span>→</span></button></div><p id="profile-entry-status" role="status"></p></div>';
 document.body.append(gate);
 function blocked(value){document.body.classList.toggle('profile-pending',value);for(const selector of ['.app-header','.navigation','main']){const e=document.querySelector(selector);if(e)e.inert=value;}gate.hidden=!value;}
 function sync(){if(!pending||!lastState)return;try{window.spineV1Send({action:'select_profile',profile_id:pending});pending=null;}catch{}}
 function choose(pid){choice=pid;gate.querySelectorAll('[data-entry-profile]').forEach(b=>{const checked=b.dataset.entryProfile===pid;b.classList.toggle('selected',checked);b.setAttribute('aria-pressed',String(checked));});$('profile-entry-start').disabled=!catalog[pid];}
 function open(){blocked(true);if(window.SpineIntro?.active)window.SpineIntro.finish();$('profile-entry-start').focus();}
 $('profile-entry-start').onclick=()=>{
  if(!catalog?.[choice])return;localStorage.setItem('spinesense.profile5',choice);sessionStorage.setItem('spinesense.profileConfirmed5','yes');pending=choice;sync();blocked(false);
  const prefs=JSON.parse(localStorage.getItem('spinesense.preferences')||'{}');prefs.voice=$('entry-voice').checked;localStorage.setItem('spinesense.preferences',JSON.stringify(prefs));const voice=$('voice-enabled');voice.checked=$('entry-voice').checked;voice.dispatchEvent(new Event('change'));
  window.dispatchEvent(new CustomEvent('spinesense-profile-choice',{detail:{id:choice,...catalog[choice]}}));
  window.SpineIntro?.playOnEntry();
 };
 const change=document.createElement('button');change.id='change-profile-entry';change.className='outline';change.textContent='Change my monitoring profile';document.querySelector('#tab-settings .section-intro').after(change);change.onclick=open;
 fetch('profile-catalog.json').then(r=>{if(!r.ok)throw Error('Profile catalog unavailable');return r.json();}).then(data=>{
  catalog=data;$('profile-entry-cards').innerHTML=Object.entries(data).map(([pid,p],i)=>`<button type="button" data-entry-profile="${pid}" class="profile-option" style="--profile-color:${p.color}" aria-pressed="false"><span class="profile-number">0${i+1}</span><span class="profile-option-copy"><strong>${p.title}</strong><span>${p.includes}</span><b>${p.focus}</b></span><span class="profile-check">✓</span></button>`).join('');
  gate.querySelectorAll('[data-entry-profile]').forEach(b=>b.onclick=()=>choose(b.dataset.entryProfile));if(catalog[choice])choose(choice);
  if(sessionStorage.getItem('spinesense.profileConfirmed5')&&catalog[choice]){blocked(false);pending=choice;sync();window.SpineIntro?.playOnEntry();}
 }).catch(()=>{$('profile-entry-status').textContent='Profile options could not load. Refresh the page to retry.';});
 blocked(true);
 window.addEventListener('spinesense-state',e=>{lastState=e.detail;sync();});
 gate.addEventListener('keydown',e=>{if(e.key!=='Tab')return;const list=[...gate.querySelectorAll('button:not(:disabled),input')];if(e.shiftKey&&document.activeElement===list[0]){e.preventDefault();list[list.length-1]?.focus();}else if(!e.shiftKey&&document.activeElement===list[list.length-1]){e.preventDefault();list[0]?.focus();}});
 window.SpineProfiles={get catalog(){return catalog;},get selected(){return choice;},get pending(){return !gate.hidden;},open};
})();
