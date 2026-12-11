/* Profile-aware awareness cues. Clinical limits remain explicitly configured. */
(()=>{
 const $=id=>document.getElementById(id);let last=null,lastAttempt=-Infinity,lastSpoken=-Infinity,wasAlert=false,spokenEpisode=false,count=0,lastPhrase='';
 const card=document.createElement('section');card.className='panel care-context';card.innerHTML='<div class="card-heading"><div><span class="eyebrow">YOUR MONITORING CONTEXT</span><h2 id="care-profile-name">Choose your profile</h2></div><span id="care-focus" class="badge"></span></div><p id="care-position" class="body-copy"></p><div class="care-grid"><div><span>Movement focus</span><strong id="care-movements"></strong></div><div><span>Alert settings</span><strong id="care-plan-state"></strong></div></div><div class="care-voice-row"><span id="care-voice-status" role="status">Voice follows your Settings preference.</span><button id="care-voice-preview" class="outline">Hear my guidance</button></div><p class="caption">This is profile-aware coaching, not a pain or defect detector. <a href="https://www.nhs.uk/conditions/back-pain/" target="_blank" rel="noopener">General back-care information</a> · <a href="https://www.nice.org.uk/guidance/ng59/chapter/recommendations" target="_blank" rel="noopener">Individualised care guidance</a></p>';
 document.querySelector('#tab-coach .section-intro').after(card);
 const insight=document.createElement('section');insight.className='panel decision-evidence';insight.innerHTML='<div class="card-heading"><div><span class="eyebrow">A DECISION YOU CAN FOLLOW</span><h2>What the measurements suggest</h2></div><span id="decision-status" class="badge">WAITING</span></div><div class="decision-grid"><div><span>Largest reference deviation</span><strong id="decision-angle">—</strong></div><div><span>Most active region</span><strong id="decision-region">—</strong></div><div><span>Current direction</span><strong id="decision-direction">—</strong></div></div><p id="decision-explanation" class="body-copy">Three sensor orientations and the verified tree work together. This does not measure pain.</p>';
 document.querySelector('#tab-live .v1-panel').after(insight);
 $('care-voice-preview').onclick=()=>{const c=window.SpineProfiles?.catalog?.[last?.profiles?.active_profile];if(c)window.SpineVoice?.speak(c.position,true);};
 function evidence(s){
  const v=s.v1||{},m=s.ml||{},p=s.profiles?.profiles?.[s.profiles.active_profile];
  const valid=s.all_ready&&s.calibrated&&v.fresh&&v.calibration===2;
  if(!valid){$('decision-status').textContent='WAITING';for(const id of ['decision-angle','decision-region','decision-direction'])$(id).textContent='—';$('decision-explanation').textContent='Set your reference with Calibrate. No current posture decision is claimed without fresh calibrated data.';return;}
  const readings=s.sensors.map((x,i)=>({index:i,angles:x.angles_deg||[0,0],size:Math.max(Math.abs(x.angles_deg?.[0]||0),Math.abs(x.angles_deg?.[1]||0))})).filter(x=>(p?.sensor_mask||7)&(1<<x.index)).sort((a,b)=>b.size-a.size),r=readings[0];if(!r)return;
  const flex=r.angles[0],lat=r.angles[1],direction=r.size<2?'Near your reference':Math.abs(lat)>Math.abs(flex)?(lat>0?'Side bend +':'Side bend −'):(flex>0?'Forward flexion':'Backward extension');
  $('decision-angle').textContent=r.size.toFixed(1)+'°';$('decision-region').textContent=['MPU1 / upper','MPU2 / middle','MPU3 / lower'][r.index];$('decision-direction').textContent=direction;
  const stable=m.fresh&&!m.quality_flags&&m.stable_class>=0,transition=m.fresh&&m.raw_class!==m.stable_class;
  $('decision-status').textContent=m.quality_flags?'SIGNAL CHECK':!stable?'BUILDING AGREEMENT':transition?'TRANSITION':'STABLE OUTPUT';
  $('decision-explanation').textContent=m.quality_flags?'A signal-quality gate rejected the input window.':!stable?'The classifier is waiting for three agreeing outputs. Prolonged disagreement clears an old label.':`The displayed ${direction.toLowerCase()} describes the latest angles; the tree uses a two-second window. ${transition?'A new movement is being checked before changing the stable label.':'A stable movement label is available.'} Sustained state 5 depends on your saved range and duration.`;
 }
 function update(s){
  last=s;evidence(s);const pid=s.profiles?.active_profile,p=s.profiles?.profiles?.[pid],c=window.SpineProfiles?.catalog?.[pid];if(!p||!c)return;
  $('care-profile-name').textContent=c.title;$('care-focus').textContent=c.focus;$('care-position').textContent=c.position;$('care-movements').textContent=c.movements;$('care-plan-state').textContent=p.configured?(pid==='P5'?'Your saved personal limits':'Your confirmed clinical settings'):'Alerts off — set your approved limits in Coach';
  const enabled=!!window.SpineVoice?.enabled,available=!!window.SpineVoice?.available;
  $('care-voice-status').textContent=!enabled?'Voice is off. Enable Voice coaching in Settings.':!available?'Voice engine unavailable or still loading.':s.synthetic?'Voice ready. Synthetic replay does not speak automatic alerts.':'Voice ready for configured alerts.';
  const v=s.v1||{},valid=!s.synthetic&&s.all_ready&&s.calibrated&&v.fresh&&v.calibration===2&&v.configured&&v.config_applied,alert=valid&&!!v.alert,now=Date.now();
  if(alert&&enabled&&!window.SpineProfiles?.pending&&now-lastAttempt>2000&&(!wasAlert||!spokenEpisode||now-lastSpoken>=30000)){
   lastAttempt=now;if(now-lastSpoken>=30000&&window.SpineVoice?.speak(c.voice)){lastSpoken=now;spokenEpisode=true;count++;lastPhrase=c.voice;}
  }
  if(!alert){spokenEpisode=false;}wasAlert=alert;
 }
 window.addEventListener('spinesense-state',e=>update(e.detail));
 window.SpineCoaching={get spokenAlerts(){return count;},get lastPhrase(){return lastPhrase;},get activeProfile(){return last?.profiles?.active_profile;},update};
})();
