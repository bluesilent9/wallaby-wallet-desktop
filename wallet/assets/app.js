'use strict';
(() => {
const $=s=>document.querySelector(s);
const icons={mobile:'M8 2h8a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2ZM9 5h6m-4 14h2',receive:'M4 4h10v16H4Zm3 4h4m-4 4h4m6-6v8m-4-4h8m-4 4v7m-3-3 3 3 3-3',delete:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',rename:'M4 20h4L21 7l-4-4L4 16v4Zm10-14 4 4M3 23h18',multisig:'M8 6a3 3 0 1 1-6 0 3 3 0 0 1 6 0ZM8 6h14m-3 0v3m-4-3v2M8 17a3 3 0 1 1-6 0 3 3 0 0 1 6 0Zm0 0h14m-3 0v3m-4-3v2',disc:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0ZM5 8l3-3m8 14 3-3',smsf:'M16 3a2 2 0 1 1-4 0 2 2 0 0 1 4 0ZM13 6c-3-1-6 2-6 6l3 3-2 7m3-8 3 3 1 5M9 9l5 3h4m0 10V12a1.5 1.5 0 0 1 3 0',eye:'M2 12c5-9 15-9 20 0-5 9-15 9-20 0Zm13 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',extinct:'M2 42C19 44 24 36 39 32C50 27 61 32 69 34L78 23 81 16 97 10 114 14 123 23 122 34 114 34 111 31 108 35 104 31 100 35 96 31 92 33 100 39 112 39 117 36 115 44 101 47 90 43 83 52 78 58 86 63 91 62 92 66 89 70 85 69 83 66 74 64 69 68 65 75 67 82 78 84 80 89 62 89 57 78 59 66 52 67 46 78 42 84 48 85 50 89 29 89 30 84 36 80 38 69 44 59C33 56 23 54 14 50ZM96 20a2.4 2.4 0 1 0 0 4.8 2.4 2.4 0 0 0 0-4.8Z',node:'M7 5.5h10m-10.5 2 4 9m7-9-4 9M7 5.5a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0Zm15 0a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0Zm-7 14a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',user:'M12 3a4 4 0 1 1 0 8 4 4 0 0 1 0-8ZM4 21c0-10 16-10 16 0Z',settings:'M12 3v3m0 12v3M3 12h3m12 0h3M6 6l2 2m8 8 2 2M6 18l2-2M16 8l2-2M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0',vault:'M4 3h16v18H4Zm4 4h8v10H8Zm4 3v4m-2-2h4M6 6h.01M6 18h.01',upload:'M12 17V3m-5 5 5-5 5 5M4 15v6h16v-6',bell:'M6 9a6 6 0 0 1 12 0v6l3 3H3l3-3Zm4 12h4',book:'M4 3h15v18H4Zm0 4H2m2 5H2m2 5H2m6-10h7m-7 4h7',copy:'M8 8h12v13H8ZM4 16H2V2h13v2',folder:'M3 7h6l2-3h5l3 3h2v13H3Z',activity:'M3 12h4l3-8 4 16 3-8h4',chart:'M4 19V5m0 14h16M8 15v-4m5 4V7m5 8V3',route:'M5 5h5v5H5Zm9 9h5v5h-5ZM10 7h6v7M7 10v7h7',download:'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5',arrow:'M4 12h16m-6-6 6 6-6 6',file:'M6 3h8l4 4v14H6Zm8 0v5h4M9 12h6m-6 4h6',wallet:'M20 8V5a1 1 0 0 0-1-1H6a3 3 0 0 0 0 6h14v10H6a3 3 0 0 1-3-3V7m17 6h-5v4h5m-3-2h.01',exchange:'M4 8h16M7 4l-3 4 3 4m10 0 3 4-3 4M4 16h16',check:'m5 12 4 4 10-10',lock:'M6 10h12v11H6Zm3 0V7a3 3 0 0 1 6 0v3',search:'M16 16l5 5M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0',clock:'M12 7v5l3 2M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0',info:'M12 11v6m0-10v1M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0',refresh:'M20 8A9 9 0 0 0 4 6L2 9m0-6v6h6M4 16a9 9 0 0 0 16 2l2-3m0 6v-6h-6',close:'m6 6 12 12M6 18 18 6',fee:'M5 4h14v16H5Zm4 4h6m-6 4h6m-6 4h3',external:'M14 3h7v7m0-7L10 14M11 5H3v16h16v-8'};
function icon(name){const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox',name==='extinct'?'0 0 128 96':'0 0 24 24');svg.setAttribute('fill',name==='extinct'?'#000':'none');svg.setAttribute('stroke',name==='extinct'?'none':'currentColor');svg.setAttribute('stroke-width','1.5');svg.setAttribute('stroke-linecap','round');svg.setAttribute('stroke-linejoin','round');svg.setAttribute('aria-hidden','true');if(['wallet','exchange','smsf','extinct','eye','vault','multisig','disc','fee','node'].includes(name))svg.setAttribute('data-resource-icon',name);const p=document.createElementNS(svg.namespaceURI,'path');p.setAttribute('d',icons[name]||icons.file);if(name==='server'){p.setAttribute('d','M4 3h16a1 1 0 0 1 1 1v6H3V4a1 1 0 0 1 1-1Zm-1 7h18v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-9Zm4-3h.01M7 15h.01M12 7h5m-5 8h5');svg.append(p);return svg;}if(name==='laptop'){const path=document.createElementNS(svg.namespaceURI,'path');path.setAttribute('d','M4 4h16v12H4zM2 21h20l-2-5H4z');svg.append(path);return svg;}if(name==='extinct')p.setAttribute('fill-rule','evenodd');svg.append(p);return svg;}
function resourceIcons(item){
 const kinds=[(item.extinct||item.kind==='wallet'?'extinct':['bitaroo','exchange'].includes(item.kind)?'exchange':'wallet'),...(item.has_vault?['vault']:[]),...(item.multisig?.length?['multisig']:[]),...(item.smsf?['smsf']:[]),...(!item.disc_only&&item.watch_only?['eye']:[]),...(item.disc_only||item.has_disc?['disc']:[])];
 const labels={disc:'Loaded archival disc — no persistent node copy is connected',multisig:'Multiple signatures required',vault:'Block-height vault policy detected',extinct:'Extinct wallet',wallet:'Wallet',exchange:'Exchange',eye:'Watch-only wallet (no private keys)',smsf:'Self-managed superannuation fund'};
 return el('span',{class:'ownership-icons balance-icons',style:'grid-template-columns:repeat('+Math.max(4,kinds.length)+',22px);width:auto'},...kinds.concat([null,null,null,null]).slice(0,Math.max(4,kinds.length)).map(kind=>el('span',{class:'ownership-icon-slot','data-icon-kind':kind||''},kind?icon(kind):null)));
}
function el(tag,attrs,...children){const n=document.createElement(tag);for(const [key,value]of Object.entries(attrs||{})){if(value===null||value===undefined)continue;if(key==='class')n.className=value;else if(key.startsWith('on'))n.addEventListener(key.slice(2),value);else if(key==='text')n.textContent=value;else if(key in n&&typeof value!=='object')n[key]=value;else n.setAttribute(key,String(value));}for(const c of children.flat(Infinity)){if(c!==null&&c!==undefined)n.append(c instanceof Node?c:document.createTextNode(String(c)));}return n;}
function button(text,kind,fn,ic){return el('button',{type:'button',class:'button '+kind,onclick:fn},ic?icon(ic):null,text);}
function note(text){return el('p',{class:'subtle'},text);}
function humanDate(value){if(!value)return 'Time not recorded';const m=String(value).match(/^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(?:Z|\+00:00))?/);return m?m[3]+'/'+m[2]+'/'+m[1]+(m[4]?' '+m[4]+':'+m[5]+':'+m[6]+'z':''):String(value);}
function displayText(value){return String(value).replace(/\b(\d{2})(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d{2})\b/g,(_,d,m,y)=>d+'/'+String(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'].indexOf(m)+1).padStart(2,'0')+'/20'+y).replace(/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|\+00:00)/g,humanDate).replace(/(?<![\w$.,])([+-]?\d[\d,]*(?:\.\d+)?(?:e[+-]?\d+)?)\s+BTC\b/gi,(_,amount)=>btc(amount.replaceAll(',','')));}
function cash(value){const num=Number(value);return Number.isFinite(num)?new Intl.NumberFormat('en-AU',{style:'currency',currency:'AUD',minimumFractionDigits:2,maximumFractionDigits:2}).format(num):String(value);}
function walletCardCash(value){
 const m=String(value).match(/^([+-]?)(\d+)(?:\.(\d*))?(?:e([+-]?\d+))?$/i);
 if(!m)return cash(value);const scale=(m[3]||'').length-Number(m[4]||0);if(Math.abs(scale)>100)return cash(value);
 let digits=BigInt(m[2]+(m[3]||'')),denominator=1n;if(scale>0)denominator=10n**BigInt(scale);else digits*=10n**BigInt(-scale);
 if(digits<denominator){const cents=(digits*100n+denominator/2n)/denominator;return (m[1]==='-'&&cents?'-':'')+cents+'¢';}
 if(digits<100n*denominator)return cash(value);const rounded=(digits+denominator/2n)/denominator;
 return new Intl.NumberFormat('en-AU',{style:'currency',currency:'AUD',minimumFractionDigits:0,maximumFractionDigits:0}).format(m[1]==='-'?-rounded:rounded);
}

function btc(value){
const match=String(value).trim().match(/^([+-]?)(\d*)(?:\.(\d*))?(?:e([+-]?\d+))?$/i);if(!match||(!match[2]&&!match[3]))return String(value);
let digits=(match[2]||'0')+(match[3]||'');const shift=8+Number(match[4]||0)-(match[3]||'').length;
if(Math.abs(shift)>1000)return String(value);
let sats;if(shift>=0)sats=BigInt(digits||'0')*10n**BigInt(shift);else{const cut=-shift;digits=digits.padStart(cut+1,'0');sats=BigInt(digits.slice(0,-cut)||'0')+(Number(digits.at(-cut))>=5?1n:0n);}
if(sats<1000000n)return (match[1]==='-'&&sats?'−':'')+sats.toLocaleString('en-AU')+' sats';
const head=sats/1000000n,tail=sats%1000000n;const whole=head/100n,cents=String(head%100n).padStart(2,'0');return (match[1]==='-'&&sats?'−':'')+'₿'+whole.toLocaleString('en-AU')+'.'+cents+' | '+tail.toLocaleString('en-AU')+' sats';}
const initial=$('#report-data');let report=initial?JSON.parse(initial.textContent):null;
const offline=!!initial;
let token='';
try{token=sessionStorage.getItem('wallaby-session-v1-build1')||'';}catch{}
let sessionReady=null,authPending=false,authFinishing=false,authError='',pollTimer=null,privateDraftSession=null;
async function initialiseSession(){
 if(token){try{const state=await fetch('/api/state',{headers:{'X-Session-Token':token}});if(state.ok)return;}catch{}token='';}
 const response=await fetch('/api/session',{method:'POST',headers:{'X-Wallaby-Request':'1'}}),result=await response.json();
 if(!response.ok)throw Error(result.error||'Could not open a browser workspace.');
 token=result.token;try{sessionStorage.setItem('wallaby-session-v1-build1',token);}catch{}
}
function ensureSession(){
 if(sessionReady)return sessionReady;
 authPending=true;authError='';
 sessionReady=initialiseSession().then(()=>{authPending=false;if(!pollTimer)pollTimer=setInterval(poll,750);render();}).catch(e=>{authPending=false;authError=e.message;token='';sessionReady=null;try{sessionStorage.removeItem('wallaby-session-v1-build1');}catch{}render();throw e;});
 return sessionReady;
}
const selected={}, logs=[];let status=offline?'complete':'idle',lastSequence=0,pending=null,stage='loading',stageLabel='',pollBusy=false,answering=false;
let applicationClosed=false,activityStarted=false,requestBusy=0,serverBusy=false,lastView=null,feeRefreshTimer=null;
let discoveryActivity={active:false,phase:'',lines:[]};
let feeActivity={active:false,phase:'',lines:[]};
function terminalActive(){return ['error','cancelled'].includes(status)&&activityStarted||jobActive()||requestBusy>0||serverBusy||bitarooCurrent()?.activity.active||feeActivity.active||discoveryActivity.active;}
let settings={taxpayer:'',financial_year:'',timezone:'',carried_losses:'0',include_fiat_fees:false,matching_window:'week',refresh_descriptor_history:false};
let family={loaded:false,loading:false,user:null,users:[],ownership:[],inventory:[],inventory_ready:false,ownership_ready:false,report_ready:false,revision:0,error:''},jobMode='cgt',jobLoaded=false,followJob=false,jobEpoch=0;
let addressOwnerFilter='all';
let filter='all',query='',auditOpen=new Set(),tipPinned=false,tipTimer;
const pageNames={connectivity:'Connections',authorise:'Authorise',burn:'Disc Operations',message:'Sign Message',synchronisation:'Synchronisation',salary:'Salary Builder',walletbuilder:'Wallet Builder',clients:'Clients',notifications:'Notifications',builder:'Transaction Builder',login:'Choose user',admin:'Administration',vaults:'Vaults',ownership:'Ownership',addresses:'Address Book',fees:'Mempool',setup:'CGT Report',activity:'Terminal Activity',totals:'Financial Year Totals',history:'CGT Event History',balances:'Wallets'};
function route(){let requested=location.hash.replace(/^#\//,'');requested=({nodes:'clients',mobiles:'connectivity',peers:'connectivity',connections:'connectivity',dashboard:'ownership',templates:'builder',descriptors:'ownership',login:'admin'})[requested]||requested;return pageNames[requested]?requested:(offline?'totals':'admin');}
const lockedRoutes=new Set(['setup','totals','history','balances','builder','templates']);
function walletCreationActive(){return !!(family.builders?.wallet?.workspace||(window.WallabyWorkspace?.active?.kind==='wallet'&&window.WallabyWorkspace.active.root?.isConnected&&window.WallabyWorkspace.active.workspace));}
function backgroundJob(){return ['inventory','balances','descriptors'].includes(jobMode);}
function jobBlocks(name){return jobActive()&&lockedRoutes.has(name)&&!(backgroundJob()&&(['setup','totals','history','builder','templates'].includes(name)||family.ownership_available&&name==='balances'));}
function jobActive(){return ['running','waiting','uploading'].includes(status);}
function lockReason(name){
 if(name==='builder'&&currentPrivateBuilder()?.reviewId)return '';
 if(window.WallabyDesktop){const reason=WallabyDesktop.lock(name,family,report);if(reason!==null)return reason;}
 if(family.user&&family.builders?.wallet?.workspace?.renewal&&!['walletbuilder','builder','balances','addresses','admin','clients','notifications','activity'].includes(name))return 'Complete or cancel the linked vault policy in Wallet Builder first.';
if(!offline){
 if(!family.user&&name!=='admin')return 'Select a user in Administration first.';
 if(name==='ownership'&&!family.ownership_assignment_required&&!family.descriptors_ready&&!family.ownership_available)return 'Waiting for automatic wallet discovery from a connected node.';

 if(name==='notifications'&&!noticeData.notifications.length)return 'There are no notifications';
 if(['vaults','setup','walletbuilder','builder','templates'].includes(name)&&!family.node_ready&&!(name==='walletbuilder'&&walletCreationActive()||name==='builder'&&family.builders?.wallet?.workspace?.renewal))return 'Connect a fully synchronised Bitcoin Core node through Wallaby Agent to unlock this page.';
 if(['builder','templates'].includes(name)&&family.ownership_assignment_required)return 'Assign the newly discovered wallets in Ownership first.';
 if(name==='salary'&&!family.balance_report&&!family.node_ready)return 'Connect a fully synchronised Bitcoin Core node through Wallaby Agent to unlock this page.';
 if(name==='addresses'&&!family.ownership_available)return 'Complete Ownership Run and complete all ownership assignments to unlock the Address Book';
 if(name==='setup'&&family.ownership_assignment_required)return 'Assign the newly discovered wallets in Ownership first.';
 if(name==='activity'&&!terminalActive())return 'Terminal Activity is available while a process is running. Save session logs in Administration.';
}
if(name==='balances'&&!offline&&!family.balance_report&&family.ownership_assignment_required)return 'Verify Balances in Ownership to unlock this page.';
if(['totals','history'].includes(name)&&!report)return 'Complete the CGT Report to unlock this page.';
if(!offline&&jobBlocks(name))return 'Available when the current activity finishes.';
return '';
}
let noticeData={notifications:[],unread_count:0},noticeUser=null,noticeError='',noticeBusy=false,noticeVersion=0;
let presenceUsers=[],presenceBusy=false,accountSessionSnapshot=null,accountSessionTimer=null;
function canManageUser(id){
 return !!family.user&&id!==family.user.id&&!!accountSessionSnapshot&&
  accountSessionSnapshot.session===token&&accountSessionSnapshot.profile===WallabyDesktop.profileScope()&&
  accountSessionSnapshot.expires>performance.now()&&accountSessionSnapshot.accounts.get(id)===false;
}
function setAccountSessionSnapshot(value){
 clearTimeout(accountSessionTimer);
 accountSessionSnapshot=value;
 const refresh=()=>$('#user-administration .profile-chooser')?.refreshUserActions?.();
 refresh();
 if(value)accountSessionTimer=setTimeout(refresh,Math.max(0,value.expires-performance.now())+5);
}
let lastInteraction=performance.now();
for(const type of ['pointerdown','pointermove','keydown','wheel','input'])document.addEventListener(type,event=>{if(event.isTrusted)lastInteraction=performance.now();},{passive:true,capture:true});
function updateUsers(){
 const area=$('#sidebar-users'),list=$('#sidebar-user-list');area.hidden=offline||!family.user;
 if(area.hidden){list.replaceChildren();delete list.dataset.signature;return;}
 const states=new Map(presenceUsers.map(u=>[u.id,u.presence|| (u.online?'active':'offline')]));
 if(!states.has(family.user.id))states.set(family.user.id,'active');
 const users=family.users||[],signature=JSON.stringify([users,family.user.id,[...states],jobActive()]);
 if(list.dataset.signature===signature)return;list.dataset.signature=signature;list.replaceChildren();
 for(const user of users){
  const own=user.id===family.user.id,state=states.get(user.id)||'offline',live=state!=='offline',label=state==='active'?'Online · active in the last 5 minutes':state==='idle'?'Online · idle for 5 minutes or more':'Offline';
  const b=el('button',{type:'button',class:'sidebar-user'+(live?' user-online':' user-offline')+(own?' current-user':''),'data-user-id':user.id,'aria-label':user.name+' · '+label+(own?' · User Administration':live?' · Send a message':' · Switch user'),title:label+(own?' · User Administration':live?' · Send a message':' · Switch to this user'),onclick:()=>own?go('admin'):live?composeMessage(user):familyAction('/api/login',{user_id:user.id},'home')},WallabyFamily.avatar(el,user),el('span',{class:'sidebar-user-name'},user.name),el('span',{class:'presence-dot presence-'+state,title:label,'aria-label':label}));
  b.disabled=!own&&!live&&jobActive();if(b.disabled)b.title='Finish or cancel the current activity before switching users.';list.append(b);
 }
}
async function pollPresence(){
 if(offline||!token||!family.user||presenceBusy)return;
 const user=family.user.id,session=token,profile=WallabyDesktop.profileScope();
 const valid=()=>family.user?.id===user&&token===session&&WallabyDesktop.profileScope()===profile;
 presenceBusy=true;
 try{
  const age=Math.max(0,Math.floor(performance.now()-lastInteraction));
  const state=await(await api('/api/presence?activity_age_ms='+age+'&page='+encodeURIComponent(route()))).json();
  if(!valid())return;
  if(!Array.isArray(state.users))throw Error('Wallaby Dashboard presence is unavailable.');
  presenceUsers=state.users;family.users=state.users.map(({online,presence,account_signed_in,...u})=>u);
  const current=family.users.find(u=>u.id===user);if(current)family.user=current;
  setAccountSessionSnapshot(state.account_presence_version===1?{session,profile,
   expires:performance.now()+7000,accounts:new Map(state.users.map(u=>[u.id,u.account_signed_in]))}:null);
  updateHeader();
 }catch{if(valid())setAccountSessionSnapshot(null);}
 finally{presenceBusy=false;}
}
function composeMessage(user){if(document.querySelector('.message-dialog'))return;const text=el('textarea',{id:'user-message-text',rows:5,maxLength:4000,required:true,placeholder:'Write your message…'}),error=el('p',{class:'signing-error',role:'alert'}),send=button('Send','primary',async()=>{if(!text.value.trim()){error.textContent='Enter a message first.';text.focus();return;}send.disabled=true;try{await post('/api/messages/send',{user_id:user.id,text:text.value});dialog.close();toast('Message sent to '+user.name+'.');}catch(e){error.textContent=e.message;send.disabled=false;}},'arrow'),dialog=el('dialog',{class:'wallaby-dialog message-dialog','aria-labelledby':'user-message-heading'},el('h2',{id:'user-message-heading'},'Message '+user.name),el('label',{for:'user-message-text'},'Message'),text,error,el('div',{class:'family-actions'},button('Cancel','outline',()=>dialog.close()),send));dialog.addEventListener('close',()=>dialog.remove());document.body.append(dialog);dialog.showModal();text.focus();}
setInterval(pollPresence,3000);window.addEventListener('pageshow',pollPresence);document.addEventListener('visibilitychange',()=>{if(!document.hidden)pollPresence();});window.addEventListener('pagehide',()=>{if(!offline&&token)fetch('/api/presence/leave',{method:'POST',headers:{'X-Session-Token':token,'Content-Type':'application/json'},body:'{}',keepalive:true}).catch(()=>{});});
function localCalendarDate(){const d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');}
function updateNotificationDots(){const visible=!offline&&!!family.user;$('#notification-bell').hidden=offline;$('#notification-bell').disabled=!visible||!noticeData.notifications.length;const any=visible&&noticeData.unread_count>0,transaction=visible&&noticeData.notifications.some(n=>n.job_id&&!n.read&&!n.cancelled&&!n.completed);$('#notification-bell .notification-dot').hidden=!any;const side=$('[data-route=notifications] .notification-dot');if(side)side.hidden=!any;const builder=$('[data-route=builder] .notification-dot');if(builder)builder.hidden=!transaction;}
async function pollNotices(){
 if(offline||!token||!family.user||noticeBusy)return;
 const user=family.user.id,version=noticeVersion;
 const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),20000);
 const current=()=>family.user?.id===user&&noticeVersion===version;
 noticeBusy=true;
 try{
  const query=new URLSearchParams({local_date:localCalendarDate(),page:route(),timezone:Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC'});
  const result=await(await api('/api/notifications?'+query,{signal:controller.signal})).json();
  if(!current())return;
  if(!Array.isArray(result?.notifications)||result.notifications.some(n=>!n||typeof n!=='object')||!Number.isInteger(result.unread_count))
   throw Error('Wallaby Dashboard returned an invalid notification list.');
  const changed=noticeUser!==user||!!noticeError||JSON.stringify(noticeData)!==JSON.stringify(result);
  noticeData=result;noticeUser=user;noticeError='';
  if(changed&&route()==='notifications')renderLive();
  else{updateHeader();if(changed&&['balances','vaults'].includes(route()))refreshArchiveNotices();}
  if(route()==='notifications'&&noticeData.unread_count)void markNoticesRead();
 }catch(e){
  if(!current())return;
  const message=controller.signal.aborted?'The request timed out.':e.message||'The request failed.';
  if(message!==noticeError){
   noticeError=message;
   if(route()==='notifications')renderLive();
  }
 }finally{clearTimeout(timeout);noticeBusy=false;}
}
function resetNotices(){
 noticeData={notifications:[],unread_count:0};
 noticeUser=null;noticeError='';noticeVersion++;
}
async function markNoticesRead(){if(!family.user)return;const user=family.user.id;noticeVersion++;noticeData={notifications:noticeData.notifications.map(n=>({...n,read:true})),unread_count:0};updateNotificationDots();try{const result=await post('/api/notifications/read',{});if(family.user?.id===user){noticeData=result;if(route()==='notifications')render();else updateHeader();}}catch(e){toast(e.message);}}
async function deleteNotice(id){const user=family.user?.id;try{const result=await post('/api/notifications/delete',{id});if(family.user?.id!==user)return;noticeData=result;noticeVersion++;render();}catch(e){toast(e.message);}}

$('#notification-bell').addEventListener('click',()=>go('notifications'));setInterval(pollNotices,2000);
let navHintOwner=null;
function showNavigationHint(wrap){navHintOwner=wrap;const reason=wrap.dataset.lockReason,tip=$('#nav-tooltip');if(!reason||!tip)return;const box=wrap.getBoundingClientRect();tip.textContent=reason;tip.hidden=false;const width=tip.offsetWidth,height=tip.offsetHeight;tip.style.left=Math.max(12,Math.min(window.innerWidth-width-12,box.right+10))+'px';tip.style.top=Math.max(12,Math.min(window.innerHeight-height-12,box.top))+'px';wrap.setAttribute('aria-describedby','nav-tooltip');}
function hideNavigationHint(){navHintOwner=null;const tip=$('#nav-tooltip');if(tip)tip.hidden=true;}
function repositionNavigationHint(){const owner=navHintOwner;if(owner?.isConnected&&(owner.matches(':hover')||document.activeElement===owner))showNavigationHint(owner);else hideNavigationHint();}
function lockControl(control,name){
const reason=lockReason(name),wrap=control.parentElement;
control.disabled=!!reason;control.title=reason;control.setAttribute('aria-disabled',String(!!reason));
if(wrap?.classList.contains('nav-hint')){wrap.dataset.lockReason=reason;wrap.classList.toggle('is-locked',!!reason);wrap.tabIndex=reason?0:-1;wrap.setAttribute('aria-label',pageNames[name]+(reason?' — '+reason:''));if(!reason){wrap.removeAttribute('aria-describedby');if(navHintOwner===wrap)hideNavigationHint();}}
}
function navigationControl(control,name){const wrap=el('div',{class:'nav-hint',role:'group','data-route-target':name});if(control.parentElement)control.before(wrap);wrap.append(control);wrap.addEventListener('pointerenter',()=>showNavigationHint(wrap));wrap.addEventListener('pointerleave',hideNavigationHint);wrap.addEventListener('focus',()=>showNavigationHint(wrap));wrap.addEventListener('blur',hideNavigationHint);lockControl(control,name);return wrap;}
function openWorkflowPage(name){if(name==='builder'&&WallabyBuilder.hasWorkflow(family.user.id+':'+family.ownership_context)){if(route()==='builder')render();else location.hash='/builder';}else go(name);}
let navigationTarget=null;
function settleNavigation(){const target=navigationTarget;if(!target||target.page!==route()||performance.now()>target.until)return;requestAnimationFrame(()=>requestAnimationFrame(()=>{if(navigationTarget!==target||target.page!==route())return;const node=document.getElementById(target.id);if(!node)return;node.setAttribute('tabindex','-1');window.scrollTo({top:window.scrollY+node.getBoundingClientRect().top-90,left:0,behavior:'instant'});node.focus({preventScroll:true});}));}
let sidebarPage=null,sidebarRevealQueued=false;
function revealActiveNavigation(){if(sidebarRevealQueued)return;sidebarRevealQueued=true;requestAnimationFrame(()=>{sidebarRevealQueued=false;const name=route();if(sidebarPage===name)return;const nav=document.getElementById('navigation'),item=nav?.querySelector('[data-route="'+name+'"]');if(!item||!nav.clientHeight)return;const area=nav.getBoundingClientRect(),box=item.getBoundingClientRect();if(box.top<area.top+8)nav.scrollTop-=area.top+8-box.top;else if(box.bottom>area.bottom-8)nav.scrollTop+=box.bottom-area.bottom+8;sidebarPage=name;});}
let discardDialog=null,builderNavigationConfirmed=false;
function confirmBuilderDiscard(leave){
 const builder=currentPrivateBuilder();
 if(!builder?.dirty?.()){leave();return;}
 if(discardDialog?.open)return;
 const dialog=el('dialog',{class:'wallaby-dialog','aria-labelledby':'discard-changes-title'},
  el('h2',{id:'discard-changes-title'},'Discard Changes?'),
  el('p',{},'Your unsaved changes to this transaction template will be lost.'));
 const keep=button('Keep editing','primary',()=>dialog.close());
 dialog.append(el('div',{class:'family-actions'},button('Discard and leave','danger',()=>{
  dialog.close();
  if(currentPrivateBuilder()===builder&&!builder.reviewId)leave();
 }),keep));
 dialog.addEventListener('click',event=>{if(event.target===dialog)dialog.close();});
 dialog.addEventListener('close',()=>{if(discardDialog===dialog)discardDialog=null;dialog.remove();},{once:true});
 document.body.append(dialog);discardDialog=dialog;dialog.showModal();keep.focus();
}
document.addEventListener('click',event=>{
 if(route()!=='builder'||!currentPrivateBuilder()?.dirty?.())return;
 const link=event.target.closest?.('a[href^="#/"]');
 const target=link?.getAttribute('href').slice(2);
 if(target&&target!=='builder'){
  event.preventDefault();
  confirmBuilderDiscard(()=>go(target,true));
 }
},true);
function go(name,confirmed=false){name=({nodes:'clients',mobiles:'connectivity',peers:'connectivity',connections:'connectivity',dashboard:'ownership',templates:'builder',descriptors:'ownership',login:'admin'})[name]||name;if(!confirmed&&route()==='builder'&&name!=='builder'&&currentPrivateBuilder()?.dirty?.()){confirmBuilderDiscard(()=>go(name,true));return;}if(name!==route()){bitarooDialog?.discard();WallabyBuilder.leave?.(family.user?.id+':'+family.ownership_context);navigationTarget=null;}if(!offline&&jobBlocks(name)){toast(status==='waiting'?'Your answer is needed on Terminal Activity.':'A job is running. Follow its progress on Terminal Activity.');name='activity';}const reason=lockReason(name);if(reason){toast(reason);return;}if(['addresses','builder'].includes(name)&&!offline)queueMicrotask(async()=>{if(name==='addresses'&&WallabyWorkspace.active?.kind==='wallet')try{await WallabyWorkspace.active.flush();}catch(e){toast(e.message);return;}loadFamily(true);});if(!offline)queueMicrotask(pollNotices);if(route()===name)render();else{builderNavigationConfirmed=confirmed;location.hash='/'+name;}}

function toast(message){const t=$('#toast');t.textContent=message;t.hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>t.hidden=true,4500);}
async function api(path,options={}){
 const operation=['/api/descriptors/nodes','/api/profile/save','/api/profile/load','/api/builder/estimate','/api/builder/prepare','/api/transaction/combine'].includes(path.split('?')[0]);
 if(operation){requestBusy++;updateHeader();}
 try{return await requestApi(path,options);}
 finally{if(operation){requestBusy--;updateHeader();}}
}
function resetServerWorkspace(){
 bitarooDialog?.discard();bitarooSync=null;
 privateDraftSession=null;resetWalletOwner();resetMempoolTracking(); family.loaded=false;family.loading=false;family.user=null;family.node_ready=false;
 activityStarted=false;token='';sessionReady=null;report=null;pending=null;
 lastSequence=0;status='idle';stage='loading';logs.length=0;
 clientState=null;resetNotices();
 try{sessionStorage.removeItem('wallaby-session-v1-build1');}catch{}
}
async function requestApi(path,options={}){
 const publicFee=path.split('?')[0]==='/api/fees'&&(!options.method||options.method==='GET');
 if(!publicFee)await ensureSession();
 const requestToken=token;const send=()=>fetch(path,{...options,headers:{...(!publicFee||token&&family.user?{'X-Session-Token':token}:{}),...(options.headers||{})}});
 let response=await send();
 if(!publicFee&&response.status===403&&!path.startsWith('/api/auth/')){
  if(authFinishing||token!==requestToken)
   throw Object.assign(new Error('The account session changed.'),{status:409});
  // A restarted server has no previous workspace. Reconnect without exposing an ID to the user.
  if(token===requestToken){
   const lostReport=!!report||['running','waiting','uploading'].includes(status);
   resetServerWorkspace();
   if(lostReport)toast('The server workspace expired or restarted. Choose your profile again to reopen saved records and completed reports.');
  }
  await ensureSession();
  if(options.method&&options.method!=='GET')throw Error('Your server session changed. Log in and review the operation before submitting it again.');
  response=await send();
 }
 if(!response.ok){let message='The wallet server could not complete this request.';try{message=(await response.json()).error||message;}catch{}throw Object.assign(new Error(message),{status:response.status});}return response;
}
async function templateVault(action,data){
 const response=await fetch('/desktop/api/template-vault.'+action,{
  method:data===undefined?'GET':'POST',
  headers:{'X-Session-Token':token,...(data===undefined?{}:{'Content-Type':'application/json'})},
  body:data===undefined?undefined:JSON.stringify(data)
 });
 const result=await response.json();
 if(!response.ok)throw Error(result.error||'Encrypted template vault operation failed.');
 return result;
}
async function post(path,data){
 const finishing=path==='/api/auth/finish';
 if(finishing){
  if(authFinishing)throw Error('An account sign-in is already in progress.');
  authFinishing=true;
 }
 try{
  const result=await(await api(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})).json();
  if(finishing&&result.session_token){
   token=result.session_token;
   try{sessionStorage.setItem('wallaby-session-v1-build1',token);}catch{}
   delete result.session_token;
  }
  return result;
 }finally{if(finishing)authFinishing=false;}
}
function updateOwnershipWarning(){
 const banner=$('#ownership-warning'),page=route(),cgt=['history','setup','totals'].includes(page);
 const warning=cgt?noticeData.notifications.find(n=>n.kind==='run_freshness'&&n.run_kind==='cgt'):null;
 const disconnected=!family.node_ready&&['history','setup','totals','balances','builder','vaults'].includes(page);
 banner.hidden=applicationClosed||offline||!family.user||(!warning&&!disconnected);
 banner.classList.toggle('overdue',warning?.severity==='red');
 const link=banner.querySelector('a');link.hidden=!!warning&&!family.node_ready;
 if(warning){banner.querySelector('span').textContent=warning.text;link.href='#/setup';link.textContent='Open CGT Report';banner.title='Last successfully completed CGT report';}
 else if(disconnected){banner.querySelector('span').textContent='Node not connected. Data may be out of date.';link.href='#/clients';link.textContent='Open Clients';banner.title='';}
}

const desktopTitle=document.title;
function updateHeader(){revealActiveNavigation();updateNotificationDots();updateOwnershipWarning();const profile=$('#current-profile');profile.hidden=offline;profile.disabled=!family.user;const identity=JSON.stringify([family.user?.id,family.user?.name,family.user?.colour,family.user?.gender]);if(profile.dataset.identity!==identity){profile.dataset.identity=identity;profile.replaceChildren(WallabyFamily.avatar(el,family.user||{name:'No user',colour:'neutral',gender:'male'}),el('span',{},family.user?.name||'No user'));}profile.title=family.user?'Administration':'No user';profile.setAttribute('aria-label',family.user?family.user.name+' · Administration':'No user');updateUsers();document.title=desktopTitle+(report?' · '+report.financial_year:'');$('#page-name').textContent=pageNames[route()];for(const b of document.querySelectorAll('[data-route]')){b.classList.toggle('active',b.dataset.route===route());if(offline&&['activity','ownership','addresses','descriptors','builder','templates','notifications','admin','vaults','clients','walletbuilder'].includes(b.dataset.route))b.hidden=true;lockControl(b,b.dataset.route);b.setAttribute('aria-current',b.dataset.route===route()?'page':'false');}const banner=$('#run-banner');banner.hidden=offline||!family.user||!jobActive();banner.classList.toggle('needs-answer',status==='waiting');banner.textContent=status==='waiting'?'Your input is needed · Open Terminal Activity to answer the question':'Processing your records · Follow progress on Terminal Activity';const activityLink=$('[data-route=activity]');activityLink.classList.toggle('needs-answer',status==='waiting');activityLink.setAttribute('aria-label',status==='waiting'?'Terminal Activity — your input is needed':'Terminal Activity');$('#download-report').hidden=!report;$('#report-badge').hidden=false;$('#report-badge').textContent=report?report.financial_year.slice(0,4)+' - '+(Number(report.financial_year.slice(0,4))+1)+' Financial Year':'No Financial Year loaded';}
const FEE_REFERENCE_VBYTES=140;
let feeState={data:null,loading:false,tried:false,error:null};
const blockState={offset:0,mode:'fees',tracked:null,input:'',error:'',tracking:false,explorer:null,searchSequence:0,initialMinedLoaded:false};
let mempoolScope=null;
function mempoolGuest(){return window.WallabyDesktop?.guestMempool(family)||false;}
function currentMempoolScope(){
 const guest=mempoolGuest();
 return guest?JSON.stringify(['guest',guest,guest==='server'?window.WallabyDesktop?.guestMempoolScope():null]):JSON.stringify([window.WallabyDesktop?.profileScope(),family.user?.id,token]);
}
function syncMempoolScope(){
 const scope=currentMempoolScope();
 if(scope===mempoolScope)return false;
 mempoolScope=scope;resetMempoolTracking();return true;
}
function resetMempoolTracking(){
 clearTimeout(feeRefreshTimer);clearTimeout(broadcastLookupTimer);
 feeState={data:null,loading:false,tried:false,error:null};

 Object.assign(blockState,{input:'',tracked:null,tracking:false,explorer:null,error:'',broadcast:null,loadedSession:null,restoredTxid:null});
 blockState.searchSequence++;
}
async function mempoolTracking(action,txid,session=token){
 if(!session||session!==token||!family.user)return null;
 const response=await fetch('/desktop/api/mempool.'+action,{method:'POST',
  headers:{'X-Session-Token':session,'Content-Type':'application/json'},
  body:JSON.stringify(txid?{txid}:{})});
 if(!response.ok||token!==session)return null;
 return response.json();
}
async function restoreMempoolTracking(){
 const session=token,sequence=blockState.searchSequence,scope=currentMempoolScope();
 if(mempoolGuest()||blockState.loadedSession===session||blockState.input||!family.user)return;
 try{
  const result=await mempoolTracking('read',null,session);
  if(!result||session!==token||scope!==currentMempoolScope()||sequence!==blockState.searchSequence)return;
  blockState.loadedSession=session;
  if(route()!=='fees'||blockState.input||sequence!==blockState.searchSequence)return;
  if(result.txid){blockState.input=result.txid;blockState.restoredTxid=result.txid;void searchBlockchain();}
 }catch{}
}

let profileBusy=false;
function resetProfileBrowser(){try{sessionStorage.removeItem('wallaby-session-v1-build1');}catch{}token='';sessionReady=null;location.hash='/admin';location.reload();}
function confirmProfile(message){return new Promise(resolve=>{let answer=false;const dialog=el('dialog',{class:'wallaby-dialog','aria-labelledby':'profile-confirm-question'},el('h2',{id:'profile-confirm-question'},message),el('div',{class:'family-actions'},button('No','outline',()=>dialog.close()),button('Yes','danger',()=>{answer=true;dialog.close();})));dialog.addEventListener('close',()=>{dialog.remove();resolve(answer);},{once:true});document.body.append(dialog);dialog.showModal();dialog.querySelector('button').focus();});}
function askBackupPassphrase(creating){
 return new Promise(resolve=>{
  const label=creating?'Set a backup passphrase':'Enter the backup passphrase';
  const input=el('input',{type:'password',minLength:12,maxLength:256,autocomplete:creating?'new-password':'off',
   required:true,'aria-label':label});
  const confirm=creating?el('input',{type:'password',minLength:12,maxLength:256,autocomplete:'new-password',
   required:true,'aria-label':'Confirm backup passphrase'}):null;
  const form=el('form',{},el('h2',{},label),el('p',{},
   creating?'This encrypts the Bitaroo API keys inside profile.7z. Keep the passphrase for restoring those keys.':'This opens the encrypted Bitaroo API keys inside profile.7z.'),
   field(label,input),confirm?field('Confirm backup passphrase',confirm):null,
   el('div',{class:'family-actions'},button('Cancel','outline',()=>dialog.close()),el('button',{type:'submit',class:'button primary'},'Continue')));
  const dialog=el('dialog',{class:'wallaby-dialog','aria-label':label},form);
  let answer=null;
  confirm?.addEventListener('input',()=>confirm.setCustomValidity(''));
  input.addEventListener('input',()=>confirm?.setCustomValidity(''));
  form.addEventListener('submit',event=>{
   event.preventDefault();
   if(confirm&&confirm.value!==input.value){confirm.setCustomValidity('The passphrases do not match.');confirm.reportValidity();return;}
   const bytes=new TextEncoder().encode(input.value);
   answer=btoa(String.fromCharCode(...bytes)).replace(/=/g,'').replace(/\+/g,'-').replace(/\//g,'_');
   dialog.close();
  });
  dialog.addEventListener('close',()=>{input.value='';if(confirm)confirm.value='';dialog.remove();resolve(answer);},{once:true});
  document.body.append(dialog);dialog.showModal();input.focus();
 });
}
async function profileArchiveRequest(path,options,creating){
 try{return await api(path,options);}
 catch(error){if(error.status!==428)throw error;}
 const passphrase=await askBackupPassphrase(creating);
 if(passphrase===null)return null;
 return api(path,{...options,headers:{...options.headers,'X-Wallaby-Profile-Passphrase':passphrase}});
}
function administrationView(){
 const state=el('p',{class:'subtle',role:'status'},profileBusy?'Working with the shared wallet server profile…':''),input=el('input',{type:'file',accept:'.7z','aria-label':'Load profile.7z',hidden:true});
 const save=button('Save','primary',async()=>{if(profileBusy)return;profileBusy=true;state.textContent='Compressing the shared profile…';sync();try{const response=await profileArchiveRequest('/api/profile/save',{},true);if(!response){state.textContent='Profile save cancelled.';return;}const blob=await response.blob();const url=URL.createObjectURL(blob),link=el('a',{href:url,download:'profile.7z'});link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);state.textContent='Profile download ready: profile.7z';}catch(error){state.textContent=error.message;}finally{profileBusy=false;if(route()==='admin'&&!state.isConnected)render();else sync();}},'download');
 const load=button('Load','outline',()=>input.click(),'upload'),clear=button('Clear','danger',async()=>{if(profileBusy||!await confirmProfile('Clear the entire shared wallet server profile for every connected browser? Save profile.7z first if you want to keep it. Original files outside the wallet server will not be changed.'))return;profileBusy=true;sync();state.textContent='Clearing the shared profile…';try{await post('/api/profile/clear',{});resetProfileBrowser();}catch(error){state.textContent=error.message;profileBusy=false;sync();}},'refresh');
 function sync(){for(const b of [save,load,clear])b.disabled=profileBusy;}
 input.addEventListener('change',async()=>{const file=input.files?.[0];if(!file)return;if(file.name!=='profile.7z'){state.textContent='Select the file named exactly profile.7z.';input.value='';return;}if(file.size>256*1024*1024){state.textContent='Select a profile archive up to 256 MB.';return;}if(!await confirmProfile('Load this profile and replace the shared wallet server data for every connected browser? Save the current profile first if you want to keep it.')){input.value='';return;}profileBusy=true;sync();state.textContent='Validating and loading profile.7z…';try{const response=await profileArchiveRequest('/api/profile/load?name='+encodeURIComponent(file.name),{method:'POST',headers:{'Content-Type':'application/x-7z-compressed'},body:file},false);if(!response){state.textContent='Profile load cancelled.';profileBusy=false;sync();input.value='';return;}resetProfileBrowser();}catch(error){state.textContent=error.message;profileBusy=false;sync();input.value='';}});
 sync();return el('section',{class:'administration-page'},el('p',{class:'eyebrow'},'SYSTEM'),el('h1',{},'Administration'),el('section',{class:'card profile-management'},el('div',{class:'section-title'},icon('settings'),el('h2',{},'Wallaby Dashboard Profile')),el('p',{class:'intro'},'Load, save or clear the shared family wallet server: users, public descriptors, records, reports, templates and prepared transactions.'),el('div',{class:'family-actions'},load,save,clear),input,state,el('p',{class:'subtle'},'Downloads use the fixed filename profile.7z. If the profile has Bitaroo API keys, saving and restoring those keys requires a backup passphrase.')),WallabyFamily.admin(familyContext()),WallabyDesktop.logDownloads());
}

function openWalletHistory(w,card){hideTip();WallabyWalletHistory.open({el,btc,api,hideTip,navigate:query=>{setMempoolInput(query);go('fees');void searchBlockchain();}},w,card);}
function vaultsView(){return el('div',{},walletArchiveNotices(false),WallabyVaults.view({known:family.known_vaults,el,icon,resourceIcons,btc,api,showTip,delayHideTip,openHistory:openWalletHistory,historyOpen:()=>WallabyWalletHistory.isOpen(),refresh:renderLive,active:()=>route()==='vaults'}));}
let clientState=null,clientsBusy=false;
function clientScope(){return WallabyDesktop.profileScope()+'|'+family.user?.id+'|'+token;}
function legacyClientRows(nodes,offlineOnly){
 if(!Array.isArray(nodes))throw Error('Wallaby Dashboard returned an invalid node list.');
 return nodes.filter(n=>!offlineOnly||!n.connected).map(n=>({
  id:'node-'+n.id,node_id:n.id,kind:'node',hostname:n.hostname,connected:n.connected,
  mac:n.mac,last_seen_utc:n.last_seen_utc,client_version:null,
  canDelete:!n.connected
 }));
}
async function pollClients(){
 if(offline||applicationClosed||!family.user||route()!=='clients'||clientsBusy)return;
 const scope=clientScope();clientsBusy=true;
 try{
  const inventory=WallabyDesktop.clientInventory();
  if(inventory===undefined)return;
  const legacy=inventory!==1;
  let roster=null;
  if(!legacy){
   const response=await fetch('/wallet-api/client/v1/clients',{headers:{'X-Session-Token':token}});
   if(!response.ok)throw Error('Clients inventory unavailable.');
   roster=await response.json();
  }
  if(roster&&(roster.version!==1||!Array.isArray(roster.clients)))throw Error('Invalid Clients inventory.');
  let rows=[];
  try{const registered=await(await api('/api/nodes')).json();rows=legacyClientRows(registered.nodes,!!roster);}
  catch(error){if(!roster)throw error;}
  if(roster){
   const linked=new Set(roster.clients.map(n=>n.node_id).filter(Boolean));
   for(let i=rows.length-1;i>=0;i--)if(linked.has(rows[i].node_id))rows.splice(i,1);
   for(const n of roster.clients){
    if(!n||typeof n.id!=='string'||!['desktop','node','mobile'].includes(n.kind))continue;
    rows.push({...n,connected:true,canDelete:false});
   }
  }
  if(clientScope()!==scope)return;
  const unique=new Map(rows.map(n=>[n.id,n]));
  const ordered=[...unique.values()].sort((a,b)=>String(a.hostname).localeCompare(String(b.hostname),undefined,{sensitivity:'base'})||a.id.localeCompare(b.id));
  clientState={scope,rows:ordered,legacy,error:''};
 }catch(error){
  if(clientScope()!==scope)return;
  clientState={scope,rows:clientState?.scope===scope?clientState.rows:[],
   legacy:clientState?.scope===scope&&clientState.legacy,error:'Could not refresh Clients from Wallaby Dashboard.'};
 }finally{
  clientsBusy=false;
  if(route()==='clients'&&clientScope()===scope&&$('#clients-inventory'))paintClients($('#clients-inventory'));
 }
}
setInterval(pollClients,4000);
function deleteNodeControl(n){
 return button('Delete Node','small danger',()=>{
  const feedback=el('p',{role:'alert'}),dialog=el('dialog',{class:'wallaby-dialog'},
   el('h2',{},'Delete '+n.hostname+' from Wallaby Dashboard?'),
   el('p',{},'This removes the remembered node and its pending requests. Remote wallets are not deleted. Existing signing keys and confirmed history remain recorded. Portable disc work can be assigned to another Agent with the matching disc loaded. A wallet creation using this node may need to be restarted.'),feedback);
  const close=()=>{dialog.close();dialog.remove();};
  dialog.append(button('Keep node','outline',close),button('Delete Node','danger',async()=>{
   try{await post('/api/nodes/delete',{node_id:n.node_id,confirmed:true});close();await pollClients();toast('Node removed. Remote wallets were not deleted.');}
   catch(error){feedback.textContent=error.message;}
  }));
  document.body.append(dialog);dialog.showModal();
 });
}
function clientVersion(value){
 const match=typeof value==='string'&&value.match(/^([1-9]\d*)\.\d+\.\d+(?:~dev([1-9]\d*))?$/);
 return match?'V'+match[1]+(match[2]?' Build '+match[2]:''):value||'Not reported';
}
function paintClients(page){
 const state=clientState?.scope===clientScope()?clientState:null;
 const status=page.querySelector('.client-summary'),warning=page.querySelector('.client-refresh-warning');
 const message=!state?'Checking for clients…':state.legacy?'This Server reports registered nodes only. Update Wallaby Dashboard for Desktop and mobile reporting.':'';
 if(status.textContent!==message)status.textContent=message;
 const error=state?.error||'';
 if(warning.textContent!==error)warning.textContent=error;
 warning.hidden=!error;
 const rows=state?.rows||[],empty=page.querySelector('.client-empty');
 empty.hidden=!state||!!error||!!rows.length;
 const grid=page.querySelector('.node-grid'),prior=new Map([...grid.children].map(card=>[card.dataset.clientId,card]));
 for(const [index,n] of rows.entries()){
  const connected=n.connected===true,label=connected?'Connected':'Disconnected';
  const key=JSON.stringify([n.kind,n.desktop_signed_in,n.hostname,connected,n.mac,n.client_version,connected?null:n.last_seen_utc,n.node_id,n.canDelete,n.node_rpc_verified]);
  let card=prior.get(n.id);
  const kinds=n.kind==='node'?(n.desktop_signed_in===true?['node','laptop']:['node']):n.kind==='mobile'?['mobile']:['laptop'];
  const action=n.kind==='node'&&(n.canDelete||n.node_rpc_verified===true&&n.node_id);
  if(!card){
   card=el('article',{class:'card node-card','data-client-id':n.id},
    el('span',{class:'card-icon'}),el('h2'),el('p',{class:'node-connection'},
     el('span',{'aria-hidden':'true'}),el('span')),
    el('dl',{class:'node-details'},el('dt',{},'Client version'),el('dd'),el('dt',{},'MAC Address'),el('dd')),
    el('div',{class:'family-actions'}));
  }
  if(card._snapshot!==key){
   if(card._kind!==kinds.join(',')){card.querySelector('.card-icon').replaceChildren(...kinds.map(icon));card._kind=kinds.join(',');}
   const heading=card.querySelector('h2');
   if(heading.textContent!==n.hostname)heading.textContent=n.hostname||'Unnamed client';
   const [dot,text]=card.querySelector('.node-connection').children;
   const dotClass='node-dot '+(connected?'connected':'disconnected');
   if(dot.className!==dotClass)dot.className=dotClass;
   if(text.textContent!==label)text.textContent=label;
   card.classList.toggle('offline-node',!connected);
   const details=card.querySelector('.node-details');
   const values=details.querySelectorAll('dd');
   values[0].textContent=clientVersion(n.client_version);
   values[1].textContent=n.mac||'Not reported';
   const lastSeen=details.querySelector('.node-last-seen');
   if(connected){if(lastSeen){lastSeen.previousElementSibling.remove();lastSeen.remove();}}
   else{
    const when=n.last_seen_utc?humanDate(n.last_seen_utc):'Not reported';
    if(lastSeen)lastSeen.textContent=when;
    else details.append(el('dt',{},'Last Seen UTC'),el('dd',{class:'node-last-seen'},when));
   }
   const actions=card.querySelector('.family-actions'),controlKey=action?JSON.stringify([n.node_id,n.hostname,connected]):null;
   if(card._controlKey!==controlKey){
    const control=action?deleteNodeControl(n):null;
    if(control){control.disabled=connected;control.title=connected?'Disconnect this node before deleting it.':'';}
    actions.replaceChildren(...(control?[control]:[]));card._controlKey=controlKey;
   }
   card._snapshot=key;
  }
  if(grid.children[index]!==card){
   const next=grid.children[index]||null;
   if(grid.moveBefore&&card.isConnected)grid.moveBefore(card,next);else grid.insertBefore(card,next);
  }
  prior.delete(n.id);
 }
 for(const card of prior.values())card.remove();
}
function clientsView(){
 const page=el('section',{class:'nodes-page',id:'clients-inventory'},el('p',{class:'eyebrow'},'SYSTEM'),el('h1',{},'Clients'),
  el('p',{class:'client-summary subtle',role:'status'}),el('p',{class:'client-refresh-warning error-banner',role:'alert',hidden:true}),
  el('p',{class:'client-empty subtle'},'No clients are listed.'),el('div',{class:'node-grid'}));
 paintClients(page);return page;
}

let broadcastFollowTimer=null,broadcastFollowBusy=false,broadcastLookupTimer=null;
const broadcastLookupDelays=[750,1500,3000];
function setMempoolInput(value){
 if(blockState.input.trim()===value.trim()){blockState.input=value;return;}
 clearTimeout(broadcastLookupTimer);
 if(blockState.broadcast)blockState.broadcast.lookupPending=false;
 Object.assign(blockState,{input:value,tracked:null,explorer:null,error:'',tracking:false,restoredTxid:null});
 blockState.searchSequence++;
}
function runBroadcastLookup(){
 const follow=blockState.broadcast;
 if(route()!=='fees'||!follow?.lookupPending||follow.lookupStarted||
   follow.user_id!==family.user?.id||follow.session!==token||follow.txid!==blockState.input.trim())return;
 follow.lookupStarted=true;
 const current=()=>blockState.broadcast===follow&&follow.lookupPending&&follow.session===token&&
  follow.user_id===family.user?.id&&follow.txid===blockState.input.trim()&&!applicationClosed;
 async function attempt(index){
  if(!current())return;
  if(route()!=='fees'){follow.lookupStarted=false;return;}
  const result=await searchBlockchain(index>0,follow);
  if(!current())return;
  if(result==='found'||index>=broadcastLookupDelays.length){
   follow.lookupPending=false;
   if(route()==='fees'&&document.activeElement?.id!=='track-txid')renderLive();
   return;
  }
  broadcastLookupTimer=setTimeout(()=>void attempt(index+1),broadcastLookupDelays[index]);
 }
 void attempt(0);
}
function followBroadcast(result,row){
 if(!/^[0-9a-f]{64}$/.test(result?.txid||''))throw Error('The broadcast request did not return a transaction ID.');
 const current=blockState.broadcast;if(current?.job_id===row.id&&current.txid===result.txid&&current.user_id===family.user.id&&!current.completed){current.state='pending';current.error='';void pollBroadcastFollow();return;}
 clearTimeout(broadcastFollowTimer);blockState.broadcast={job_id:row.id,txid:result.txid,user_id:family.user.id,state:'pending',completed:false,error:''};
 blockState.input=result.txid;blockState.tracked=null;blockState.explorer=null;blockState.error='';blockState.offset=0;blockState.searchSequence++;
 void pollBroadcastFollow();
}
function followVerifiedDesktopBroadcast(result,account,session){
 if(result.state!=='broadcast'||!(/^[0-9a-f]{64}$/).test(result.final_txid||'')||
    family.user?.id!==account||token!==session||route()!=='builder')return;
 const txid=result.final_txid;
 if(blockState.broadcast?.desktop_id===result.id&&blockState.broadcast?.user_id===account)return;
 clearTimeout(broadcastFollowTimer);
 blockState.broadcast={desktop_id:result.id,txid,user_id:account,state:'broadcast',completed:true,error:''};
 blockState.input=txid;blockState.tracked=null;blockState.explorer=null;blockState.tracking=false;
 blockState.error='';blockState.offset=0;blockState.restoredTxid=null;blockState.searchSequence++;
 Object.assign(blockState.broadcast,{session,lookupPending:true,lookupStarted:false,
  saved:mempoolTracking('pending',txid,session).catch(()=>{})});
 // This is the verified completion of the current review, not abandoning
 // an unsubmitted edit. Do not wait for persistence or a future network poll.
 go('fees',true);
}
async function pollBroadcastFollow(){
 clearTimeout(broadcastFollowTimer);const follow=blockState.broadcast;if(!follow||follow.completed||broadcastFollowBusy||family.user?.id!==follow.user_id||applicationClosed)return;broadcastFollowBusy=true;
 try{
  const result=await(await api('/api/transaction/status?id='+encodeURIComponent(follow.job_id))).json();if(blockState.broadcast!==follow||family.user?.id!==follow.user_id)return;
  follow.state=result.broadcast_txid?'broadcast':result.broadcast_request?.state||'pending';follow.error='';
  if(result.broadcast_txid){
   if(result.broadcast_txid!==follow.txid)throw Error('The confirmed broadcast transaction differs from the requested transaction.');
   if(!result.completed)await post('/api/transaction/complete',{id:follow.job_id});
   follow.completed=true;window.WallabyBuilder?.finishWorkflow?.(follow.job_id);if(route()==='builder')go('fees');await loadFamily(true);
   if(blockState.input.trim()===follow.txid){await searchBlockchain(true);void refreshFees(true);}
  }
 }catch(e){follow.error=e.message;}
 finally{broadcastFollowBusy=false;if(route()==='fees')renderLive();if(blockState.broadcast===follow&&!follow.completed&&family.user?.id===follow.user_id&&!applicationClosed)broadcastFollowTimer=setTimeout(pollBroadcastFollow,2000);}
}
function mempoolBlockData(){
 const data=feeState.data||{};
 return {...data,initial_wait:!feeState.error&&(!feeState.data||data.loading||data.waiting),network_error:!!(feeState.error||data.network_error)};
}
function updateMempoolLive(){
 const current=document.querySelector('#main > .fees-page');if(!current||current.mempoolScope!==mempoolScope)return false;
 const next=feesView(true),placeholder=next.querySelector('[data-block-placeholder]');let panel=current.querySelector('.node-block-panel');
 if(placeholder){if(panel)WallabyNodeBlocks.update(panel,{el,button,data:mempoolBlockData(),state:blockState,changed:renderLive});else panel=WallabyNodeBlocks.view({el,button,data:mempoolBlockData(),state:blockState,changed:renderLive});}
 // Keep the entire block panel attached while replacing the surrounding facts.
 for(const child of [...current.childNodes])if(child!==panel)child.remove();
 let after=false;for(const child of [...next.childNodes]){if(child===placeholder){if(!panel.isConnected)current.append(panel);after=true;}else if(panel?.parentNode===current&&!after)current.insertBefore(child,panel);else current.append(child);}
 if(!placeholder)panel?.remove();return true;
}
async function refreshFees(force=true){
 const guest=mempoolGuest(),scope=currentMempoolScope(),state=feeState;
 const current=()=>state===feeState&&scope===currentMempoolScope();
 if(offline||state.loading||applicationClosed||guest==='unavailable')return;
 state.loading=true;state.tried=true;state.error=null;
 try{
  const data=guest?await WallabyDesktop.action('mempool.guest.snapshot',{refresh:force!==false||Boolean(blockState.needsTipRefresh)})
   :await(await api('/api/fees'+(force||blockState.needsTipRefresh?'?refresh=1':''))).json();
  if(!current())return;
  if(guest){
   const quote=WallabyDesktop.mempoolPrice();
   if(quote!=null)data.price={aud_per_btc:quote};
  }
  state.data=data;
  if((blockState.tracked||blockState.explorer||blockState.restoredTxid)&&!data.waiting)await refreshTrackedTransaction();
 }catch(e){
  if(current()){
   state.error=e.message;
   if(guest==='server')state.data=null;
  }
 }
 finally{
  if(current()){
   state.loading=false;clearTimeout(feeRefreshTimer);
   if(route()==='fees'){
    if(document.activeElement?.id!=='track-txid')renderLive();
    else {
     const panel=$('#main .node-block-panel');
     if(panel)WallabyNodeBlocks.update(panel,{el,button,data:mempoolBlockData(),state:blockState,changed:renderLive});
    }
    feeRefreshTimer=setTimeout(()=>{if(route()==='fees'&&!document.hidden)refreshFees(false);},
     state.data?.loading||state.data?.waiting||blockState.needsTipRefresh?1500:
     state.error||blockState.tracked||state.data?.network_error||state.data?.projection_error?15000:120000);
   }
  }
 }
}
async function refreshTrackedTransaction(){if(blockState.tracking||blockState.broadcast?.lookupPending||(!blockState.explorer&&blockState.input.trim()!==(blockState.tracked?.txid||blockState.restoredTxid))||(blockState.explorer&&blockState.input.trim()!==blockState.explorer.query))return;return searchBlockchain(true);}
async function searchBlockchain(silent=false,automatic=null){
 const guest=mempoolGuest(),entered=blockState.input.trim(),query=guest?entered.toLowerCase():entered;
 if(guest==='unavailable')return;
 if(guest&&/^[0-9a-f]{64}$/.test(query))blockState.input=query;
 if(!silent&&!automatic&&blockState.broadcast?.lookupPending){
  clearTimeout(broadcastLookupTimer);blockState.broadcast.lookupPending=false;
 }
 const sequence=++blockState.searchSequence,session=token,scope=currentMempoolScope();
 const current=()=>sequence===blockState.searchSequence&&session===token&&scope===currentMempoolScope()&&
  blockState.input.trim().toLowerCase()===entered.toLowerCase();
 if(!entered){
  Object.assign(blockState,{tracked:null,explorer:null,tracking:false,error:''});
  if(route()==='fees')updateMempoolLive();
  return;
 }
 blockState.tracking=true;blockState.error='';
 if(!silent){blockState.tracked=null;blockState.explorer=null;}
 try{
  const data=guest?await WallabyDesktop.action('mempool.guest.transaction',{txid:query})
   :await(await api('/api/explorer?q='+encodeURIComponent(query))).json();
  if(!current())return;
  if(guest==='server'){
   if(data.txid!==query||!['confirmed','mempool'].includes(data.status))throw Error('The lookup did not return the requested transaction.');
   blockState.tracked=data;
   blockState.explorer=null;
   return 'found';
  }
  const followed=blockState.broadcast;
  if((guest||followed?.desktop_id&&followed.user_id===family.user?.id&&followed.txid===query)&&
    (data.query!==query||data.available&&(data.kind!=='transaction'||data.transaction?.txid!==query)))
   throw Error('The lookup did not return the requested transaction.');
  blockState.explorer=data;
  const candidate=data.kind==='transaction'&&data.available===true?data.transaction:null;
  const tx=typeof candidate?.status?.confirmed==='boolean'?candidate:null;
  blockState.tracked=tx?{txid:tx.txid,status:tx.status.confirmed?'confirmed':'mempool',
   block_height:tx.status.block_height,block_hash:tx.status.block_hash,confirmations:tx.status.confirmations||0}
   :silent&&!guest?blockState.tracked:null;
  if(!guest&&tx&&/^[0-9a-f]{64}$/.test(query.toLowerCase())&&tx.txid===query.toLowerCase())
   void Promise.resolve(followed?.txid===tx.txid?followed.saved:null)
    .then(()=>{if(current())return mempoolTracking(tx.status.confirmed?'confirmed':'pending',tx.txid,session);}).catch(()=>{});
  if(!current())return;
  blockState.needsTipRefresh=!!tx?.status.confirmed&&Number(tx.status.block_height)>Number(feeState.data?.recent_blocks?.[0]?.height??-1);
  return tx?'found':'unavailable';
 }catch(e){
  if(current()){
   if(guest){blockState.tracked=null;blockState.explorer=null;}
   blockState.error=e.message;
  }
 }finally{
  if(current()){
   blockState.tracking=false;
   if(route()==='fees'){
    if(silent)renderLive();
    else updateMempoolLive();
   }
  }
 }
}

function feeCards(data){const grid=el('div',{class:'fee-grid'}),size=FEE_REFERENCE_VBYTES;
for(const [index,rate]of data.rates.entries()){
 const converted=WallabyFees.rates(rate.sat_per_vbyte),estimate=WallabyFees.estimate(rate.sat_per_vbyte,size,data.price?.aud_per_btc);
 const copyValue=(unit,raw)=>{const copy=el('button',{type:'button',class:'fee-copy','aria-label':'Copy '+rate.label+' '+unit,'data-copy-value':raw,title:'Copy '+raw+' (without spaces)',onclick:async()=>{try{await navigator.clipboard.writeText(raw);toast('Copied '+raw+' '+unit);}catch{const value=copy.parentElement.querySelector('.fee-rate-value');value.textContent=raw;const range=document.createRange();range.selectNodeContents(value);const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);toast('Plain number selected. Press Ctrl+C to copy.');}}},icon('copy'));return copy;};
 const card=el('article',{class:'fee-card fee-priority-'+index,'data-priority':rate.label,tabindex:'0','aria-label':rate.label+' fee estimate'},el('div',{class:'fee-card-heading'},el('span',{class:'fee-level-mark','aria-hidden':'true'}),el('h2',{},rate.label)),el('div',{class:'fee-primary'},el('span',{class:'fee-rate-value','data-unit':'sats/vB'},WallabyFees.displayRate(rate.sat_per_vbyte)),el('span',{class:'fee-primary-unit'},'sats/vB'),copyValue('sats/vB',converted.sat_vb)));
 const list=el('dl',{class:'fee-rates'},el('div',{class:'fee-rate-row'},el('dt',{},'AUD · '+size+' vB'),el('dd',{},el('span',{class:'fee-rate-value fee-aud','data-unit':'AUD',title:'Estimated AUD fee for a '+size+' vB reference transaction'},estimate?.aud||'Unavailable'))));
 for(const [unit,raw]of [['sat/KB',converted.sat_kb],['BTC/vB',converted.btc_vb],['BTC/KB',converted.btc_kb]]){const small=unit==='BTC/KB'&&WallabyFees.btcTooSmall(raw),display=small?'Fee number too small to be displayed in these units':unit.startsWith('BTC')?WallabyFees.grouped(raw):raw,copy=copyValue(unit,raw);if(small){copy.disabled=true;copy.title=display;copy.removeAttribute('data-copy-value');}list.append(el('div',{class:'fee-rate-row'},el('dt',{},unit),el('dd',{},el('span',{class:'fee-rate-value'+(small?' fee-too-small':''),'data-unit':unit},display),copy)));}card.append(list);grid.append(card);
}return grid;}
function feesView(deferBlocks=false){const guest=mempoolGuest();const view=el('section',{class:'fees-page'},hero('YOUR NODE’S MEMPOOL','Mempool',guest==='server'?'Estimate fees, view pending and mined blocks, and look up transaction IDs through Wallaby Dashboard.':guest?'Estimate fees, view pending and mined blocks, and look up transaction IDs using local Bitcoin Core.':'Estimate fees, view pending and mined blocks, and search Bitcoin transactions, outputs and addresses through your connected nodes.'));
view.mempoolScope=mempoolScope;
if(offline){view.append(el('div',{class:'info-banner'},icon('info'),'Live fee estimates are available in the running Wallaby wallet server. This saved report stays offline and does not refresh market data.'));return view;}
if(guest==='unavailable'){view.append(note('Connect Bitcoin Core in Connections to use Mempool while signed out.'));return view;}
const following=blockState.broadcast;if(following&&following.user_id===family.user?.id)view.append(el('div',{class:'info-banner',role:'status'},following.error?following.error:following.state==='broadcast'?'Broadcast confirmed by the node. Following transaction '+following.txid:following.state==='denied'||following.state==='error'?'The Agent did not broadcast this transaction. Review the request in Transaction Builder.':'Broadcast request sent. waiting for the Agent to confirm automatic broadcast. The transaction is not yet confirmed as broadcast.',following.completed?null:button('Open Transaction Builder','small outline',()=>go('builder'))));
const refresh=button(feeState.loading?'Refreshing…':'Refresh estimates','outline',refreshFees,'refresh');refresh.id='refresh-fees';refresh.disabled=feeState.loading;
const cards=el('div',{id:'fee-results'});view.append(el('div',{class:'fee-toolbar'},el('p',{class:'subtle'},'Current priorities · AUD figures use a 140 vB reference transaction.'),refresh));
const data=feeState.data;
if(feeState.error)view.append(errorPanel('Fee refresh failed: '+feeState.error+(data?' Previous estimates are shown below.':'')));
if(data){if(data.waiting||data.warning)view.append(el('div',{class:'info-banner'},data.warning||'Fee updates wait while the node completes higher-priority work.'));if(data.stale)view.append(el('div',{class:'info-banner fee-warning'},icon('info'),'Previous estimates · '+(data.warning||'These estimates are no longer current.')));if(data.price_error)view.append(el('div',{class:'info-banner'},icon('info'),data.price_error));if(data.rates?.length){cards.append(feeCards(data));view.append(cards);}else if(data.loading)view.append(el('p',{class:'fee-loading',role:'status'},'Estimating fees · '+(data.warning||'Waiting for the connected node…')));else view.append(el('p',{class:'subtle'},'No fee estimates available. Check Connections and select Refresh estimates.'));if(data.block_error)view.append(el('p',{class:'subtle'},data.block_error));
const price=data.price?el('span',{},'BTC/AUD: AUD$'+Number(data.price.aud_per_btc).toLocaleString('en-AU',{minimumFractionDigits:2,maximumFractionDigits:2})):el('span',{},'AUD quote unavailable');view.append(el('div',{class:'fee-provenance'},el('span',{},data.retrieved_utc?'Fee recommendations retrieved '+humanDate(data.retrieved_utc):'Fee recommendations not yet available'),price));
}else view.append(el('div',{class:'fee-loading',role:'status'},feeState.loading?'Fetching current fee estimates…':'Mempool estimates will appear here.'));
const txInput=el('input',{id:'track-txid',type:'text',value:blockState.input,maxLength:guest?64:180,placeholder:guest?'Bitcoin transaction ID (TXID)':'TXID, Bitcoin address or TXID:output_index','aria-label':guest?'Search by Bitcoin transaction ID':'Search Bitcoin transactions, addresses or outputs',oninput:e=>{setMempoolInput(e.target.value);const panel=$('#main .node-block-panel');if(panel)WallabyNodeBlocks.update(panel,{el,button,data:mempoolBlockData(),state:blockState,changed:renderLive});},onkeydown:e=>{if(e.key==='Enter')searchBlockchain();}});
view.append(el('div',{class:'node-track-form'},txInput,button(blockState.tracking?'Searching…':'Search','primary',()=>searchBlockchain())));if(blockState.error)view.append(errorPanel(blockState.error));
view.append(deferBlocks?el('div',{'data-block-placeholder':''}):WallabyNodeBlocks.view({el,button,data:mempoolBlockData(),state:blockState,changed:renderLive}));
if(guest==='server'&&blockState.tracked){
 const tracked=blockState.tracked;
 view.append(el('p',{role:'status'},tracked.status==='confirmed'?'Confirmed in block '+tracked.block_height:'In the mempool'));
}
if(blockState.explorer)view.append(WallabyExplorer.view({el,button,data:blockState.explorer,txidOnly:!!guest,search:value=>{setMempoolInput(value);void searchBlockchain();}}));
view.append(el('p',{class:'fee-unit-note'},'KB here means 1,000 virtual bytes (Bitcoin Core’s kvB), not 1,024 bytes. The sats/vB display is rounded; conversions and copied values retain the source precision. Spaces group BTC decimals for readability. BTC/vB rounds half up to a whole satoshi; its copy button uses that rounded value. BTC/KB values below one satoshi are unavailable for copying. Other copy buttons copy plain numbers. The AUD estimate rounds the transaction fee up to a whole satoshi and shows cents.'),el('p',{class:'subtle'},'Fee estimates refresh when you open this page and every 2 minutes while it stays open. Updates pause for higher-priority processes. Predictions describe the local mempool and do not guarantee confirmation times.'));
return view;}

function hero(eyebrow,title,description,art=false){return el('section',{class:'hero'},el('div',{class:'hero-copy'},el('p',{class:'eyebrow'},eyebrow),el('h1',{},title),el('p',{class:'intro'},description)),art?heroArt():null);}
function heroArt(){const wrap=el('div',{class:'hero-art','aria-hidden':'true'});wrap.innerHTML='<svg viewBox="0 0 270 150" fill="none"><path d="M42 105C80 105 70 45 107 45S174 45 202 105S226 105 236 105" stroke="#b4cbb0" stroke-width="1.3"/><path d="M107 45v-16h70" stroke="#d4dfc9" stroke-width="1.3" stroke-dasharray="3 5"/><rect x="17" y="82" width="58" height="46" rx="9" fill="#fff8ed" stroke="#dcc6a5"/><rect x="79" y="22" width="58" height="46" rx="9" fill="#edf4e5" stroke="#b8cdb0"/><rect x="174" y="82" width="70" height="46" rx="9" fill="#fff8ed" stroke="#dcc6a5"/><circle cx="75" cy="105" r="4" fill="#61905a" stroke="#f6f7f2" stroke-width="2"/><circle cx="108" cy="68" r="4" fill="#61905a" stroke="#f6f7f2" stroke-width="2"/><circle cx="174" cy="105" r="4" fill="#61905a" stroke="#f6f7f2" stroke-width="2"/><path d="M36 96v18m7-18v18m-11-15h13c5 0 5 5 0 5H32m0 0h14c5 0 5 6 0 6H32" stroke="#bb8949" stroke-width="1.5"/><path d="M98 38h21v16H98Zm0 0v-3h17m-4 9h9v6h-9Z" stroke="#6b9260" stroke-width="1.5"/><path d="M196 104h23m-4-4 4 4-4 4m-19 3h23m-19-4-4 4 4 4" stroke="#bb8949" stroke-width="1.5"/><text x="45" y="143" fill="#8d9d84" font-size="8" font-family="Arial" text-anchor="middle">ACQUIRED</text><text x="109" y="15" fill="#8d9d84" font-size="8" font-family="Arial" text-anchor="middle">TRACED</text><text x="209" y="143" fill="#8d9d84" font-size="8" font-family="Arial" text-anchor="middle">ACCOUNTED FOR</text></svg>';return wrap;}
function balanceSourceLabel(value){const text=String(value||'');if(text.startsWith('ACCOUNT:')){const match=text.match(/^ACCOUNT:([^:]+):(.+):(\d+):(\d+)$/);return match?'Bitaroo statement: '+match[2].replaceAll('\\','/').split('/').at(-1)+' · page '+match[3]+' · account record '+(Number(match[4])+1)+' (statement evidence, not a TXID)':'Bitaroo statement transfer (statement evidence, not a TXID)';}if(/^(ODS|PDF):/.test(text)){const [kind,...rest]=text.split(':');return kind+':'+rest.join(':').replaceAll('\\','/').split('/').at(-1);}return text;}
function errorPanel(message){return el('div',{class:'error-banner',role:'alert'},message);}
const slotInfo={exchanges:{title:'Other Exchanges spreadsheet',description:'Exchange transactions in the required ODS format.',kind:'exchange',accept:'.ods'},quotes:{title:'Verified historical quotes',description:'Optional supplied historical price CSV.',kind:'file',accept:'.csv'},cpi:{title:'Quarterly CPI file',description:'Optional verified CPI CSV.',kind:'file',accept:'.csv'},tax_context:{title:'Whole-return tax context',description:'Optional JSON with users and financial years for each whole-return tax calculation.',kind:'file',accept:'.json'}};
function familyUploadReady(){
 const personal=settings.non_bitaroo||[],smsf=settings.non_bitaroo_smsf??family.users.map(u=>u.id);
 const own=bitarooCurrent()?.accounts;
 const ready=(u,k)=>u.id===family.user?.id&&own?.[k] ? own[k].ready===true : family.bitaroo_sync_ready?.[u.id]?.[k]===true;
 return !!(selected.exchanges??family.loaded_slots?.exchanges)?.length
  &&family.users.every(u=>(personal.includes(u.id)||ready(u,'personal'))&&(smsf.includes(u.id)||ready(u,'smsf')));
}
function updateOwnershipUploads(){const run=$('#ownership-run');if(run)run.disabled=!family.descriptors_ready||!familyUploadReady();}
let bitarooSync=null,bitarooDialog=null;
const BITAROO_LIMIT=45*1024*1024;
function bitarooCurrent(){
 if(!token||!family.user||offline)return null;
 const identity=JSON.stringify([window.WallabyDesktop?.profileScope(),family.user.id,token]);
 if(bitarooSync?.identity!==identity)bitarooSync={identity,token,owner:family.user.id,accounts:null,activity:{},pulsed:false,serial:0,saving:new Set(),expires:0,pending:null,failures:0,lastSuccess:0,error:''};
 return bitarooSync;
}
function bitarooActivity(value){
 if(!value||typeof value!=='object')return {};
 return {active:value.active===true,phase:String(value.phase||'').slice(0,280),
  lines:Array.isArray(value.lines)?value.lines.slice(-40).map(line=>String(line).slice(0,280)):[]};
}
function bitarooObserve(value){
 const state=bitarooCurrent();if(!state||!value||typeof value!=='object')return false;
 const next=bitarooActivity(value),previous=state.activity;
 state.pulsed=true;state.activity=next;
 const changed=!!previous.active!==next.active;
 if(changed)state.expires=0;
 return changed||route()==='activity'&&JSON.stringify(previous)!==JSON.stringify(next);
}
function bitarooApply(state,data,submitted=false){
 if(bitarooCurrent()!==state)return;
 state.accounts=data.accounts;
 state.verificationSupported=data.verification_version===1;
 state.keyControlsSupported=data.key_controls_version===1;
 state.annualZipSupported=data.annual_zip_version===1;
 if(!state.pulsed||submitted)state.activity=bitarooActivity(data.activity);
 state.error='';state.failures=0;
 state.lastSuccess=Date.now();state.expires=state.lastSuccess+(state.activity.active?2500:12000);
}
function bitarooPaint(){
 bitarooDialog?.refresh?.();
 for(const card of document.querySelectorAll('[data-bitaroo-connection]'))card.paintBitaroo?.();
 updateOwnershipUploads();
}
async function bitarooRequest(state,payload){
 const response=await fetch('/desktop/api/bitaroo.sync',payload?{method:'POST',headers:{'Content-Type':'application/json','X-Session-Token':state.token},body:JSON.stringify(payload)}:{headers:{'X-Session-Token':state.token}});
 if(response.status===404)throw Error('Update Wallaby Dashboard to enable Bitaroo API sync.');
 if(response.status===409){
  const result=await response.json().catch(()=>null);
  throw Error(result?.error||'Your Wallet session changed. Reopen Ownership before retrying.');
 }
 if(response.status===503)throw Error('Wallaby Dashboard could not be reached. Check Connections.');
 if(!response.ok){
  const result=await response.json().catch(()=>null);
  throw Error((payload?.verify||payload?.annual_action)&&result?.error?result.error:'Wallaby Dashboard could not save or check Bitaroo settings. Check the selection and try again.');
 }
 return await response.json();
}
async function refreshBitarooSync(force=false){
 const state=bitarooCurrent();if(!state||!window.WallabyDesktop)return;
 if(state.pending||state.saving.size||!force&&Date.now()<state.expires)return;
 const serial=state.serial,wasActive=!!state.activity.active,activity=JSON.stringify(state.activity);
 state.pending=(async()=>{
  try{
   const data=await bitarooRequest(state);
   if(bitarooCurrent()===state&&state.serial===serial)bitarooApply(state,data);
  }catch(e){
   if(bitarooCurrent()!==state||state.serial!==serial)return;
   state.expires=Date.now()+12000;
   if(++state.failures>2||!state.accounts||Date.now()-state.lastSuccess>=3600000){
    state.error=e.message;if(!state.pulsed)state.activity={};
   }
  }finally{state.pending=null;}
  if(bitarooCurrent()!==state||state.serial!==serial)return;
  bitarooPaint();
  if(wasActive!==!!state.activity.active||route()==='activity'&&JSON.stringify(state.activity)!==activity)renderLive();
 })();
 return state.pending;
}
function bitarooFiles(files){
 return Promise.all(files.map(file=>new Promise((resolve,reject)=>{
  const reader=new FileReader();
  reader.onload=()=>resolve({name:file.name,base64:String(reader.result).split(',',2)[1]});
  reader.onerror=reader.onabort=()=>reject(Error('A selected Bitaroo PDF could not be read.'));
  reader.readAsDataURL(file);
 })));
}
async function bitarooSave(state,kind,changes,files=[]){
 if(bitarooCurrent()!==state||state.saving.size)throw Error('Wait for the current Bitaroo change to finish.');
 state.serial++;state.saving.add(kind);bitarooPaint();
 try{
  const payload={kind,...changes};
  if(files.length){
   payload.timezone=Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC';
   payload.files=await bitarooFiles(files);
  }
  if(bitarooCurrent()!==state) return;
  const result=await bitarooRequest(state,payload);
  bitarooApply(state,result,true);
  if(payload.verify&&bitarooCurrent()===state){
   const statements={verified:'Bitaroo records verified.',partial:'Bitaroo verification is incomplete. Open the account for details.',
    discrepancy:'Bitaroo records differ. Open the account for details.'};
   toast(statements[result.verification_result?.status]||'Open the account for the verification result.');
  }
  return result;
 }finally{
  state.saving.delete(kind);
  if(bitarooCurrent()===state){state.expires=0;bitarooPaint();updateHeader();void refreshBitarooSync();}
 }
}
function openBitaroo(account,title,card){
 const state=bitarooCurrent();if(bitarooDialog||!state||state.saving.size)return;
 const accountInfo=()=>state.accounts?.[account];
 const keyRow=el('div',{class:'bitaroo-key-row'});
 const keyError=el('p',{class:'bitaroo-key-error',role:'alert'});
 let keyBox=null, keyInput=null, keyBusy=false;
 async function updateKey(value){
  if(keyBusy||closed)return;
  if(value===null&&!keyInput?.value.trim()){keyError.textContent='Enter the complete Bitaroo API key.';return;}
  keyBusy=true;keyError.textContent='';
  keyRow.querySelector('button').disabled=true;
  try{
   await bitarooSave(state,account,{api_key:value===null?keyInput.value.trim():''});
   if(!closed&&bitarooCurrent()===state)renderKey();
  }catch(error){
   if(!closed)keyError.textContent=error.message;
  }finally{
   keyBusy=false;
   const action=keyRow.querySelector('button');
   if(action)action.disabled=false;
  }
 }
 function paintKey(){
  if(keyBox)keyBox.dataset.health=accountInfo()?.key_health||'checking';
 }
 function renderKey(){
  if(keyInput)keyInput.value='';
  if(keyBox)keyBox.textContent='';
  keyBox=keyInput=null;
  keyRow.replaceChildren();
  if(!state.keyControlsSupported){
   keyRow.append(el('p',{class:'subtle'},'Update Wallaby Dashboard to manage the API key.'));
   return;
  }
  if(accountInfo()?.configured){
   const box=keyBox=el('div',{class:'bitaroo-key-value','aria-label':'Saved Bitaroo API key'},'Loading saved key…');
   keyRow.append(box,el('button',{type:'button',class:'bitaroo-key-delete','aria-label':'Delete API key',
    title:'Delete API key',onclick:()=>void updateKey('')},'×'));
   paintKey();
   void bitarooRequest(state,{kind:account,reveal_key:true}).then(result=>{
    if(!closed&&bitarooCurrent()===state&&keyBox===box)box.textContent=result.api_key??'Saved key unavailable';
   }).catch(()=>{
    if(!closed&&keyBox===box)box.textContent='Saved key unavailable';
   });
   return;
  }
  keyInput=el('input',{id:'bitaroo-api-key',type:'password',maxLength:4096,autocomplete:'off',spellcheck:false,
   'aria-label':'Bitaroo API key',placeholder:'Enter a Bitaroo read-only key'});
  keyInput.addEventListener('keydown',event=>{
   if(event.key==='Enter'){event.preventDefault();void updateKey(null);}
  });
  keyRow.append(keyInput,el('button',{type:'button',class:'bitaroo-key-save','aria-label':'Check and save API key',
   title:'Check and save API key',onclick:()=>void updateKey(null)},'✓'));
  keyInput.focus();
 }
 const input=el('input',{type:'file',accept:'.zip,application/zip',hidden:true,id:'bitaroo-zip-input'});
 const hint=el('p',{class:'subtle',role:'status'},'');
 let selectedYear=null,annualBusy=false,paged=null;
 async function annualAction(changes,file){
  if(closed||annualBusy)return;
  annualBusy=true;hint.textContent=file?'Checking the Bitaroo ZIP…':'Updating the review…';paintDetails();
  try{
   if(file)changes.zip=(await bitarooFiles([file]))[0].base64;
   if(bitarooCurrent()!==state)return;
   if(changes.annual_action==='page'){
    paged=(await bitarooRequest(state,{kind:account,...changes})).annual_review;
   }else{
    await bitarooSave(state,account,changes);
    paged=null;
   }
   if(!closed)hint.textContent='';
  }catch(error){
   if(!closed)hint.textContent=error.message;
  }finally{
   annualBusy=false;
   if(!closed)paintDetails();
  }
 }
 input.addEventListener('change',()=>{
  const [file]=input.files,year=selectedYear;
  input.value='';selectedYear=null;
  if(!file)return;
  if(!file.name.toLowerCase().endsWith('.zip')||file.size===0||file.size>12*1024*1024){
   hint.textContent='Choose one Bitaroo ZIP file up to 12 MiB.';return;
  }
  void annualAction({annual_action:'upload',year},file);
 });
 const yearLabel=year=>(year-1)+' - '+year+' Financial Year';
 function discrepancyTable(review){
  const section=el('section',{class:'bitaroo-discrepancies'},el('h3',{},'Transaction Discrepancies'),
                   el('p',{class:'subtle'},yearLabel(review.year)));
  if(!review.pending){section.append(el('p',{},'No discrepancies remain.'));return section;}
  const table=el('table',{},el('thead',{},el('tr',{},
   ...['Date and time (UTC)','Type','Saved records','Bitaroo PDFs','Correct'].map(text=>el('th',{scope:'col'},text)))),
   el('tbody',{},...review.rows.map(row=>el('tr',{},
    el('td',{},row.when.replace('T',' ').replace('+00:00','')),el('td',{},row.kind),
    el('td',{},row.before||'No record'),el('td',{},row.after||'No record'),
    el('td',{},el('button',{type:'button',class:'bitaroo-key-save',disabled:annualBusy,
     'aria-label':'Correct '+row.kind+' at '+row.when,onclick:()=>void annualAction({
      annual_action:'accept',review_id:review.id,discrepancy_id:row.id})},'✓'))))));
  const changePage=page=>void annualAction({annual_action:'page',review_id:review.id,page});
  section.append(el('div',{class:'bitaroo-table-scroll'},table));
  if(review.pending>20)section.append(el('div',{class:'bitaroo-review-pages'},
   el('button',{type:'button',disabled:annualBusy||review.page===0,onclick:()=>changePage(review.page-1)},'Previous'),
   el('span',{},(review.page*20+1)+'–'+(review.page*20+review.rows.length)+' of '+review.pending),
   el('button',{type:'button',disabled:annualBusy||(review.page+1)*20>=review.pending,onclick:()=>changePage(review.page+1)},'Next')));
  return section;
 }
 const status=el('div',{class:'bitaroo-check-details'});
 function paintDetails(){
  const info=accountInfo(),check=info?.verification,last=info?.verification_result;
  const errors=[];
  if(state.error)errors.push(state.error);
  if(info?.status!=='green'&&info?.message)errors.push(info.message,...(info.history_details||[]));
  for(const {year,verified} of check?.years||[]){
   if(!verified)errors.push('Verify the '+(year-1)+' - '+year+' Financial Year using the AUD and BTC PDFs.');
  }
  if(last&&last.status!=='verified'){
   errors.push(last.status==='discrepancy'?'The last PDF upload differs from saved records.':'The last PDF upload did not verify a complete financial year.',
    ...(last.details||[]));
  }
  status.replaceChildren();
  if(errors.length)status.append(el('h3',{},'Errors'),el('ul',{},...[...new Set(errors)].map(line=>el('li',{},line))));
  if(!check)return;
  status.append(el('h3',{},'Verified Financial Years'));
  const years=check.years?.length?check.years:
   !info.ready&&state.annualZipSupported&&check.financial_year?
   [{year:2000+Number(check.financial_year.slice(-2)),verified:false}]:[];
  if(years.length){
   status.append(el('ul',{class:'bitaroo-verified-years'},...years.map(({year,verified})=>
    el('li',{class:verified?'year-verified':'year-unverified'},
     el('button',{type:'button',disabled:annualBusy||!state.annualZipSupported,
      'aria-label':yearLabel(year)+', '+(verified?'verified':'unverified')+'. Upload Bitaroo ZIP',
      onclick:()=>{selectedYear=year;input.click();}},yearLabel(year))))));
  }else{
   status.append(el('p',{},check.years?'No completed financial years with Bitaroo records.':'Update Wallaby Dashboard to see verification by financial year.'));
  }
  if(!state.annualZipSupported)status.append(el('p',{class:'subtle'},'Update Wallaby Dashboard to upload Bitaroo ZIP reports.'));
  const review=info.annual_review;
  if(review)status.append(discrepancyTable(paged?.id===review.id&&paged.pending===review.pending?paged:review));
 }
 const dialog=el('dialog',{class:'wallaby-dialog bitaroo-sync-dialog','aria-labelledby':'bitaroo-sync-heading'},
  el('h2',{id:'bitaroo-sync-heading'},title),el('p',{class:'bitaroo-key-label'},'Bitaroo API key'),keyRow,keyError,input,hint,status);
 let closed=false;
 const finish=()=>{
  if(closed)return;closed=true;
  if(keyInput)keyInput.value='';if(keyBox)keyBox.textContent='';input.value='';
  dialog.close();dialog.remove();bitarooDialog=null;
  const restored=card.isConnected?card:[...document.querySelectorAll('[data-bitaroo-connection]')]
    .find(node=>node.dataset.bitarooConnection===account&&node.dataset.owner===state.owner);
  (restored&&!restored.disabled?restored:$('#main'))?.focus({preventScroll:true});
 };
 dialog.addEventListener('cancel',event=>{event.preventDefault();finish();});
 let outsideDown=false;
 const outside=event=>{
  const rect=dialog.getBoundingClientRect();
  return event.target===dialog&&(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom);
 };
 dialog.addEventListener('pointerdown',event=>{outsideDown=outside(event);});
 dialog.addEventListener('click',event=>{if(outsideDown&&outside(event))finish();outsideDown=false;});
 document.body.append(dialog);bitarooDialog={dialog,discard:()=>finish(),refresh:()=>{paintKey();paintDetails();}};
 dialog.showModal();renderKey();paintDetails();
}
function accountUploadControl(user){
 if(settings.non_bitaroo_smsf===undefined)settings.non_bitaroo_smsf=family.users.map(u=>u.id);
 const box=el('section',{class:'family-upload account-upload','aria-label':'Records for '+user.name});
 const accounts=el('div',{class:'account-upload-body'},WallabyFamily.avatar(el,user));
 for(const [kind,setting,label] of [['personal','non_bitaroo','Non-Bitaroo User'],['smsf','non_bitaroo_smsf','Non-Bitaroo SMSF User']]){
  const title='Bitaroo '+(kind==='personal'?'Personal':'SMSF'),own=user.id===family.user?.id;
  const initial=!!(settings[setting]||[]).includes(user.id);
  const tick=el('input',{type:'checkbox',checked:initial,disabled:!own});
  const statusLine=el('span',{class:'upload-status',role:'status'});
  const arrow=el('span',{class:'upload-arrow','aria-hidden':'true'});
  const card=el('button',{type:'button',class:'upload bitaroo-sync-card','data-bitaroo-connection':kind,'data-owner':user.id,
   'aria-label':title,onclick:()=>openBitaroo(kind,title,card)},
   el('span',{class:'upload-text'},el('span',{class:'upload-title'},title),statusLine),arrow);
  const wrap=el('div',{class:'family-upload bitaroo-sync-wrap'},card);
  function paint(){
   const state=own?bitarooCurrent():null,info=state?.accounts?.[kind],busy=!!state?.saving.size;
   if(own&&info&&typeof info.enabled==='boolean'&&!busy){
    tick.checked=!info.enabled;
    const ids=new Set(settings[setting]||[]);
    if(info.enabled)ids.delete(user.id);else ids.add(user.id);
    settings[setting]=[...ids];
   }
   const colour=tick.checked?'disabled':!own?'pending':state?.error?'red':info?.verified?'green':info?'red':'pending';
   const message=tick.checked?'Not applicable':!own?'Sign in as '+user.name+' to manage this account.':busy&&state.saving.has(kind)?'Saving Bitaroo settings…':colour==='red'?'Error':colour==='green'?'':'Checking Bitaroo connection…';
   if(statusLine.textContent!==message)statusLine.textContent=message;
   tick.disabled=!own||busy;
   card.disabled=tick.checked||!own;
   card.setAttribute('aria-disabled',String(card.disabled||busy));
   wrap.classList.toggle('upload-inapplicable',tick.checked);
   wrap.classList.toggle('upload-missing',colour==='red');
   wrap.classList.toggle('upload-complete',colour==='green');
   const glyph=colour==='green'?'check':'arrow';
   if(arrow.dataset.icon!==glyph){arrow.dataset.icon=glyph;arrow.replaceChildren(icon(glyph));}
  }
  card.paintBitaroo=paint;paint();
  tick.addEventListener('change',()=>{
   const state=bitarooCurrent();if(!state||!own)return;
   const enabled=!tick.checked;
   void bitarooSave(state,kind,{enabled}).catch(e=>{tick.checked=state.accounts?.[kind]?.enabled===false||initial;toast(e.message);bitarooPaint();});
  });
  accounts.append(el('div',{class:'bitaroo-account','data-account':kind},wrap,el('label',{class:'checkbox-row'},tick,label)));
 }
 box.append(el('strong',{class:'account-user-name'},user.name),accounts);
 queueMicrotask(refreshBitarooSync);
 return box;
}

function uploadControl(slot){
 const info=slotInfo[slot],name='input-'+slot,required=slot==='exchanges';
 const files=selected[slot]||((family.loaded_slots?.[slot]||[]).map(name=>({name})));
 const input=el('input',{type:'file',id:name,accept:info.accept,hidden:true,'data-slot':slot});
 const statusLabel=el('span',{class:'upload-status'},files.length?files[0].name:'Choose file');
 const choose=el('button',{type:'button',class:'upload'+(files.length?' has-files':''),onclick:()=>input.click(),'aria-label':info.title},
   el('span',{class:'upload-icon'},icon(info.kind)),el('span',{class:'upload-text'},el('span',{class:'upload-title'},info.title),el('span',{class:'upload-description'},info.description),statusLabel),
   el('span',{class:'upload-arrow'},icon(files.length?'check':'arrow')));
 const wrap=el('div',{class:required?'family-upload':''},input,choose);
 function paint(){const loaded=!!(selected[slot]??family.loaded_slots?.[slot])?.length;wrap.classList.toggle('upload-complete',loaded);wrap.classList.toggle('upload-missing',required&&!loaded);updateOwnershipUploads();}
 input.addEventListener('change',()=>{
  const list=Array.from(input.files).filter(file=>file.name.toLowerCase().endsWith(info.accept));
  if(!list.length){toast('No '+info.accept+' files were found in that selection.');return;}
  selected[slot]=list;statusLabel.textContent=list[0].name;choose.classList.add('has-files');choose.querySelector('.upload-arrow').replaceChildren(icon('check'));paint();
 });
 if(!required)wrap.append(button('Clear selection','small ghost',()=>{selected[slot]=[];input.value='';statusLabel.textContent='Choose file';choose.classList.remove('has-files');paint();}));
 paint();return wrap;
}

function field(label,input){const id=input.id;return el('div',{class:'field'},el('label',{htmlFor:id},label),input);}
function setupView(){if(offline)return emptyView();
const windows=[['day','±1 day'],['week','±1 week'],['month','±1 month'],['quarter','±3 months'],['half_year','±6 months'],['year','±1 year']];
const windowLabel=el('output',{id:'matching-window-value','aria-live':'polite'});
const slider=el('input',{id:'matching-window',type:'range',min:0,max:5,step:1,value:Math.max(0,windows.findIndex(w=>w[0]===(settings.matching_window||'week'))),'aria-label':'Transaction matching tolerance',list:'matching-window-options'});
function updateWindow(){const [key,label]=windows[Number(slider.value)];settings.matching_window=key;windowLabel.value=label;slider.setAttribute('aria-valuetext',label);}
slider.addEventListener('input',updateWindow);updateWindow();
const matching=el('div',{class:'field matching-window-control'},el('label',{htmlFor:'matching-window'},'Transaction matching tolerance ',windowLabel),slider,el('datalist',{id:'matching-window-options'},...windows.map((w,i)=>el('option',{value:i,label:w[1]}))),el('div',{class:'matching-window-labels','aria-hidden':'true'},...windows.map(w=>el('span',{},w[1]))));
const form=el('form',{id:'setup-form'},matching,el('div',{class:'family-actions'},el('button',{type:'submit',class:'button primary',id:'run-calculation',disabled:!family.node_ready||family.ownership_assignment_required},'Build my report'),button('Review loaded records and ownership','outline',()=>go('ownership'),'wallet')));
form.addEventListener('submit',e=>{e.preventDefault();startJob('cgt');});
return el('section',{},hero('PERSONAL CAPITAL GAINS',family.user.name+' · CGT report','Your files, ownership and additional settings come from Ownership. All supplied financial years and family users are calculated. Choose the transaction matching tolerance here.'),el('section',{class:'card setup-card'},form));}
async function uploadInputs(){
 for(const [slot,files] of Object.entries(selected)){
  if(!Object.hasOwn(slotInfo,slot))continue;
  await post('/api/clear',{slot});
  for(const file of files||[]){appendLog('Reading '+file.name);await api('/api/upload/'+slot+'?name='+encodeURIComponent(file.name),{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file});}
 }
}

async function startJob(mode,assignments=null){if(mode==='inventory'&&!family.descriptors_ready){toast('Wait for automatic node wallet discovery to complete.');return;}settings.refresh_descriptor_history=false;if(['running','waiting','uploading'].includes(status)){toast('A job is already running.');return;}if(mode==='inventory'&&!familyUploadReady()){family.error='Complete every family upload card or mark the user as Non Bitaroo user first.';render();return;}
if(mode==='inventory'&&!family.ownership_available){family.balance_report=null;family.balances_ready=false;family.inventory_ready=false;family.ownership_ready=false;family.report_ready=false;family.address_book=null;report=null;}jobEpoch++;jobMode=mode;jobLoaded=false;followJob=mode==='cgt';logs.length=0;pending=null;lastSequence=0;family.error='';status='uploading';activityStarted=true;if(followJob)go('activity');render();
try{if(assignments){const saved=await post('/api/ownership/save',assignments);family={...saved,loaded:true,loading:false,error:''};}if(mode==='inventory')await uploadInputs();await post('/api/start',{...settings,browser_timezone:Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC',mode});status='running';stage='loading';stageLabel='';render();await poll();}catch(e){status='error';appendLog(e.message);if(['inventory','balances'].includes(mode)){family.error=e.message;followJob=false;jobLoaded=true;}render();toast(e.message);}}
function auxiliaryActivityView(){const waiting=status==='waiting',failed=['error','cancelled'].includes(status),complete=status==='complete';const title=waiting?'Your input is needed.':failed?'The job has stopped.':complete?'Your records are ready.':jobMode==='balances'?'Balance Trace · verifying acquisition history.':jobMode==='inventory'?'Loading records for Ownership.':jobMode==='descriptors'?'Discovering your descriptor wallets.':'Updating your wallet balances.';const view=el('section',{},hero(waiting?'WAITING FOR YOUR ANSWER':'RECORD WORKSPACE',title,waiting?'Answer the question below to continue this update. Saved views remain available.':failed?'Check the activity log below.':'Processing and blockchain lookups appear in the activity log below.'),el('div',{class:'card run-status'},el('span',{class:'status-orbit'+(jobActive()&&!waiting?' busy':'')},icon(waiting?'info':failed?'close':complete?'check':'refresh')),el('div',{},el('h2',{},waiting?'Waiting for your answer':failed?'Job stopped':complete?'Completed':'Processing your records'),el('p',{class:'subtle'},waiting?'No response is selected automatically.':complete?'You can now continue.':'Saved views remain available while this update runs.'))),jobActive()?button('Cancel job','outline',cancelRun):button('Return to Ownership','outline',()=>go(jobMode==='descriptors'?'descriptors':'ownership')),pending?promptView():null,consoleView());return view;}

async function refreshAddressList(){try{await WallabyAddressHistory.refresh({el,icon,root:$('#main'),request:()=>post('/api/addresses/refresh',{}),apply:value=>{family.address_book=value.address_book;},render,active:()=>route()==='addresses'});}catch(e){toast(e.message);}}
function addressBookView(){
const page=el('section',{},hero('YOUR RECEIVING DESTINATIONS','Address Book','Receiving addresses for your loaded wallets and the family’s saved Bitaroo accounts. Colours identify each owner.'));

const book=family.address_book;
const users=new Map(family.users.map(u=>[u.id,u])),saved=new Map(family.ownership.map(r=>[r.id,r]));
if(!['all',...users.keys()].includes(addressOwnerFilter))addressOwnerFilter='all';
const ownerFilter=el('select',{id:'address-owner-filter',onchange:e=>{addressOwnerFilter=e.target.value;render();}},el('option',{value:'all'},'All owners'),...family.users.map(u=>el('option',{value:u.id},u.name)) );
ownerFilter.value=addressOwnerFilter;
page.append(el('div',{class:'address-toolbar'},el('label',{htmlFor:'address-owner-filter'},'Filter by owner',ownerFilter),button('Refresh address list','outline',refreshAddressList,'refresh')));
if(!book){page.append(el('p',{class:'subtle'},'No receiving addresses have been discovered yet.'),button('Discover addresses in Ownership','primary',()=>go('ownership'),'book'));return page;}
let available=0,visible=0;const grid=el('div',{class:'address-grid'});
for(const entry of book.entries){if(!['descriptor','wallet','bitaroo'].includes(entry.kind))continue;
const stored=saved.get(entry.id),record=entry.builder_preview?{confirmed:true,external:true}:entry.kind==='bitaroo'?{owner_id:entry.owner_id||entry.source,confirmed:true,external:false,smsf:!!entry.smsf||!!stored?.smsf}:stored;
const owner=users.get(record?.owner_id),confirmed=record?.confirmed&&(record.external||owner);if(!confirmed)continue;const ownerKey=record.external?'external':owner.id;
if(addressOwnerFilter!=='all'&&addressOwnerFilter!==ownerKey)continue;visible++;
const name=entry.builder_preview?entry.name:entry.kind==='bitaroo'?(record.smsf?'Bitaroo SMSF Exchange':'Bitaroo Exchange'):record?.name||family.inventory.find(i=>i.id===entry.id)?.name||entry.source;
if([entry.source,entry.name,name].some(value=>['extinctwatch','wallabyextinctwatch','wallabyextinct'].includes(String(value||'').toLowerCase().replace(/[^a-z0-9]/g,'')))){visible--;continue;}
const content=el('div',{class:'address-content'});const card=el('article',{class:'card address-card colour-'+(owner?.colour||'neutral'),'data-owner':ownerKey,'data-kind':entry.kind},content);content.append(el('div',{class:'address-heading'},resourceIcons({...family.inventory.find(i=>i.id===entry.id),has_vault:!!entry.has_vault||!!family.inventory.find(i=>i.id===entry.id)?.has_vault,multisig:entry.multisig?['proposed']:family.inventory.find(i=>i.id===entry.id)?.multisig,kind:entry.kind,smsf:record.smsf,disc_only:!!family.wallet_disc_traits?.[entry.source]}),el('span',{class:'address-owner'},(entry.builder_preview?'Wallet Builder preview':owner?.name||'Someone else / external')+(record.smsf?' · SMSF':''))),el('h2',{},name));
const inventoryItem=family.inventory.find(i=>i.id===entry.id);
const descriptor=family.descriptors?.wallets?.find(w=>w.id===entry.source);
const hasVault=!!entry.has_vault||!!inventoryItem?.has_vault;
const watchOnly=!!(entry.watch_only||descriptor?.watch_only||inventoryItem?.watch_only);
const history=window.WallabyAddressHistory.view({el,button,icon,toast,humanDate,entry:{...entry,watch_only:watchOnly},scope:token,canGenerate:entry.kind==='descriptor'&&!hasVault&&entry.can_generate!==false&&family.node_ready,generate:()=>post('/api/addresses/generate',{resource:entry.id}),changed:()=>{if(route()==='addresses')render();}});content.append(history);const comparison=window.WallabyAddressHistory.verification?.({el,button,toast,entry});if(comparison)content.append(comparison);available+=history.addressCount;
if(entry.refresh_error)content.append(el('p',{class:'address-history-warning'},'Could not refresh. Showing previously verified data. '+entry.refresh_error));
if(entry.checked_utc)content.append(el('p',{class:'subtle'},'Last Ownership check '+humanDate(entry.checked_utc)));
grid.append(card);}
page.append(el('p',{class:'address-summary'},visible+' '+(visible===1?'wallet / account':'wallets / accounts')+' · '+available+' receiving '+(available===1?'address':'addresses')),grid);
if(!visible)page.append(el('div',{class:'info-banner'},'No wallets or accounts match this owner.'));

page.append(button('Reload records in Ownership','outline',()=>go('ownership'),'refresh'));return page;}

function ownershipNeededView(){return el('section',{},hero('OWNERSHIP SETUP REQUIRED','Complete Ownership first.','Run Ownership, assign every imported wallet and exchange to a user or someone else, and balances are verified automatically. Address Book and CGT are available only after all assignments are saved.'),button('Go to Ownership','primary',()=>go('ownership'),'wallet'));}
function cgtNeededView(){return el('section',{},hero('CGT RUN REQUIRED','Complete a CGT run first.','Build a CGT report to unlock financial year totals and transaction history. Wallets are verified separately in Ownership.'),button('Go to CGT setup','primary',()=>go('setup'),'route'));}

function renderLive(){
 if(syncMempoolScope()&&route()==='fees'){render();return;}
 updateHeader();if(route()==='addresses'&&window.WallabyAddressHistory?.busy())return;if(window.WallabyWalletHistory?.isOpen())return;if(['builder','walletbuilder','salary','admin'].includes(route()))return;
 const focused=document.activeElement;if(document.querySelector('dialog[open]')||focused?.closest?.('#main input,#main select,#main textarea,#main [contenteditable=true]'))return;
 if(route()==='fees'&&updateMempoolLive())return;
 if(route()==='clients'&&$('#clients-inventory')){paintClients($('#clients-inventory'));return;}
 const focusedBitaroo=focused?.matches('[data-bitaroo-connection]')?focused.dataset:null;
 const x=window.scrollX,y=window.scrollY,positions=Array.from(document.querySelectorAll('#main [id]')).filter(n=>n.scrollTop||n.scrollLeft).map(n=>[n.id,n.scrollTop,n.scrollLeft]);render();
 if(focusedBitaroo){
  const card=[...document.querySelectorAll('[data-bitaroo-connection]')].find(node=>
   node.dataset.owner===focusedBitaroo.owner&&node.dataset.bitarooConnection===focusedBitaroo.bitarooConnection);
  card?.focus({preventScroll:true});
 }
 for(const[id,top,left]of positions){const n=document.getElementById(id);if(n){n.scrollTop=top;n.scrollLeft=left;}}window.scrollTo(x,y);
}
async function loadFamily(live=false){if(family.loading)return;family.loading=true;const snapshot=family;try{await ensureSession();const session=token;const data=await(await api('/api/family')).json();if(family!==snapshot)return;if(session!==token){family.loading=false;return;}if(family.report_generation!==data.report_generation)report=null;family={...data,loaded:true,loading:false,error:data.last_job_error?.message||data.restore_error||''};if(!live)Object.assign(settings,data.settings||{});activityStarted=activityStarted||!!data.activity_started;if(!data.report_ready&&!(backgroundJob()&&family.ownership_available&&jobActive()))report=null;queueMicrotask(pollPresence);}catch(e){if(family!==snapshot)return;family.loading=false;family.loaded=true;family.error=e.message;}if(live)renderLive();else render();}
async function familyAction(path,data,target){if(path==='/api/ownership/save'&&family.descriptor_history_ready!==false)return startJob('balances',data);try{const previous=family.user?.id,previousScope=previous+':'+family.ownership_context;const result=path==='/api/logout'?await WallabyDesktop.logout():path==='/api/login'&&data.user_id?await WallabyAuth.login(family.users.find(u=>u.id===data.user_id),post,templateVault,{switching:!!previous&&previous!==data.user_id}):await post(path,data);if(path==='/api/logout'){bitarooDialog?.discard();bitarooSync=null;resetWalletOwner();resetMempoolTracking();privateDraftSession=null;token='';sessionReady=null;try{sessionStorage.removeItem('wallaby-session-v1-build1');}catch{}}if(family.report_generation!==result.report_generation)report=null;family={...result,loaded:true,loading:false,error:result.restore_error||''};if(!result.report_ready)report=null;if(path==='/api/ownership/save')toast('Ownership saved. Wallets can be viewed now; balance verification is waiting for complete node history.');if(previous!==family.user?.id){bitarooDialog?.discard();bitarooSync=null;privateDraftSession=null;resetWalletOwner();resetMempoolTracking();jobEpoch++;WallabyBuilder.leave?.(previousScope);resetNotices();presenceUsers=[];clientState=null;queueMicrotask(pollPresence);queueMicrotask(pollNotices);activityStarted=!!result.activity_started;report=null;logs.length=0;pending=null;status='idle';serverBusy=false;lastSequence=0;jobLoaded=false;followJob=false;addressOwnerFilter='all';for(const key of Object.keys(selected))delete selected[key];settings={taxpayer:family.user?.name||'',financial_year:'',timezone:'',carried_losses:'0',include_fiat_fees:false,matching_window:'week',refresh_descriptor_history:false,...(family.settings||{})};}if(path==='/api/login'&&target==='home'){target=family.login_page==='balances'?'balances':'ownership';}if(target)go(target);else render();if(route()===target)render();return true;}catch(e){if(!e.cancelled){family.error=e.message;render();}return false;}}
function scrollOwnership(id){navigationTarget={page:'ownership',id,until:performance.now()+2000};settleNavigation();}
function ownershipView(){
 return WallabyFamily.ownership({...familyContext(),descriptorReady:family.descriptors_ready});
}
function currentPrivateBuilder(){
 return privateDraftSession&&privateDraftSession.token===token&&privateDraftSession.account===family.user?.id
  ?privateDraftSession:null;
}

function transactionBuilderView(){
 const scope=Symbol('Desktop transaction draft'),session=token,account=family.user.id;
 const builder=currentPrivateBuilder()||
  (privateDraftSession={token:session,account,draft:null,root:null,reviewId:null});
 builder.refreshBalances=balance_report=>WallabyBuilder.refreshBalances(scope,WallabyPrivateDraft.catalog({...family,balance_report},null).wallets);
 builder.dirty=()=>!builder.reviewId&&WallabyBuilder.dirty(scope);
 const trackReview=id=>{if(currentPrivateBuilder()===builder)builder.reviewId=id;};
 async function transactionControl(path,action,body){
  if(token!==session||family.user?.id!==account)throw Error('The account changed. Reopen Transaction Builder.');
  const response=await fetch('/desktop/api/'+path+'.'+action,{
   method:'POST',headers:{'X-Session-Token':session,'Content-Type':'application/json'},body:JSON.stringify(body)
  });
  const result=await response.json();
  if(token!==session||family.user?.id!==account)throw Error('The account changed. Reopen Transaction Builder.');
  if(!response.ok)throw Object.assign(Error(result.error||'Desktop preparation is unavailable.'),{unconfirmed:result.unconfirmed===true,code:result.code,prepare_refused:result.prepare_refused===true});
  return result;
 }
 const templateApi=(path,options)=>{
  if(token!==session||family.user?.id!==account)return Promise.reject(Error('The account changed. Reopen Transaction Builder.'));
  if(!['/api/templates','/api/templates/save','/api/templates/delete'].includes(path.split('?')[0]))
   return Promise.reject(Error('This operation is unavailable while editing a private Desktop draft.'));
  return api(path,options);
 };
 let currentContext;
 const workflow=(action,body)=>transactionControl('transaction-workflow',action,body);
 const followBroadcast=result=>followVerifiedDesktopBroadcast(result,account,session);
 const pending=WallabyPendingTransactions.panel({el,button,workflow,followBroadcast,deleted:id=>{
  if(currentPrivateBuilder()!==builder)return;
  if(builder.reviewId===id)builder.reviewId=null;
  builder.root?.querySelector('#desktop-workflow-stage')?.dispatchEvent(new CustomEvent('wallaby-desktop-pending-deleted',{detail:id}));
 },emptyAfterDelete:()=>{if(currentPrivateBuilder()===builder){builder.reviewId=null;currentContext?.workspace.cancel();}},nodes:async()=>{
  const result=await(await api('/api/nodes')).json();
  return Array.isArray(result.nodes)?result.nodes:[];
 }},id=>{
  if(currentPrivateBuilder()!==builder)return;
  const root=builder.root;
  const active=root.querySelector('#desktop-workflow-stage');
  if(active){
   active.dispatchEvent(new CustomEvent('wallaby-desktop-open-review',{detail:id}));
   return;
  }
  const anchor=root.querySelector('#builder-plan')||root.querySelector('.desktop-builder-stage')?.firstElementChild;
  if(anchor&&currentContext)WallabyDesktopWorkflow.openStage(currentContext,anchor,{resumeId:id,returnToEditor:anchor.id==='builder-plan'});
 });
 const returningReview=builder.reviewId;
 builder.root=WallabyPrivateDraft.page({el,session:builder,pending,discard:()=>WallabyBuilder.discardDraft(scope),show:workspace=>{
  const context={el,button,icon,btc,cash,api:templateApi,toast,go,userId:account,scope,workspace,
   refresh:workspace.refresh,privateDraft:true,discardEditor:()=>confirmBuilderDiscard(workspace.cancel),
   workflow,pending,followBroadcast,trackReview,
   preview:async(action,body)=>{
    if(body!==undefined)return transactionControl('transaction-preview',action,body);
    if(token!==session||family.user?.id!==account)throw Error('The account changed. Reopen Transaction Builder.');
    const response=await fetch('/desktop/api/transaction-preview.refresh',{headers:{'X-Session-Token':session}});
    if(!response.ok||token!==session||family.user?.id!==account)throw Error('Funding data is unavailable.');
    return response.json();
   },catalog:async()=>{
    let quote=null;try{quote=await WallabyDesktop.local('fx');}catch{}
    return WallabyPrivateDraft.catalog(family,quote);
   }};
  currentContext=context;
  if(workspace.workspace)return WallabyBuilder.restoreView(context);
  const chooser=WallabyBuilder.templatesView(context);
  if(returningReview)queueMicrotask(()=>{
   if(chooser.isConnected&&currentPrivateBuilder()===builder&&builder.reviewId===returningReview)
    WallabyDesktopWorkflow.openStage(context,chooser,{resumeId:returningReview});
  });
  return chooser;
 }});
 return builder.root;
}

function walletBuilderView(){return WallabyWorkspace.page({kind:'wallet',userId:family.user.id,el,api,go,reloadFamily:loadFamily,renderContent:workspace=>WallabyWalletBuilder.view({el,icon,api,active:()=>route()==='walletbuilder',go,reloadFamily:loadFamily,workspace,connectionReady:()=>family.node_ready})});}
function familyContext(){return {accountUploadControl,el,button,icon,go,data:family,canManageUser,action:familyAction,refresh:render,uploadControl,settings,startJob,familyUploadReady};}
function appendLog(text){text=displayText(text);logs.push(String(text));const node=$('#console-log');if(node){const atBottom=node.scrollHeight-node.scrollTop-node.clientHeight<65;node.append(document.createTextNode(String(text)+'\n'));if(atBottom)node.scrollTop=node.scrollHeight;}}
function consoleView(){return el('section',{class:'console-card','aria-label':'Wallaby Dashboard activity log'},el('div',{class:'console-title'},el('span',{},el('span',{class:'console-lights'},el('i'),el('i'),el('i')),'Activity log'),el('span',{},'LIVE OUTPUT')),el('pre',{class:'console-content',id:'console-log',tabIndex:0},logs.length?displayText(logs.join('\n'))+'\n':'Your wallet server activity will appear here.\n'));}
const stageOrder=['loading','identity','tracing','calculating','reporting','balances','watching','explorer'];
function activityView(){const bitaroo=bitarooCurrent()?.activity;if(bitaroo?.active&&!jobActive())return el('section',{},hero('BITAROO','Updating Bitaroo records in the background.',bitaroo.phase),el('section',{class:'console-card'},el('div',{class:'console-title'},'Bitaroo sync · live activity'),el('pre',{class:'console-content',id:'console-log',tabIndex:0},bitaroo.lines.join('\n'))));if(discoveryActivity.active&&!jobActive()&&!feeActivity.active)return el('section',{},hero('WALLET DISCOVERY','Checking node wallets in the background.',discoveryActivity.phase),el('section',{class:'console-card'},el('pre',{class:'console-content',id:'console-log',tabIndex:0},discoveryActivity.lines.join(''))));if(feeActivity.active&&!jobActive())return el('section',{},hero('MEMPOOL','Collecting node fee information.',feeActivity.phase),el('section',{class:'console-card'},el('div',{class:'console-title'},'Mempool · live diagnostics'),el('pre',{class:'console-content',id:'console-log',tabIndex:0},feeActivity.lines.join(''))));if(status==='idle'&&activityStarted)return el('section',{},hero('DASHBOARD ACTIVITY','Terminal Activity','Activity from wallet server tools and report processing appears below.'),consoleView());if(jobMode!=='cgt')return auxiliaryActivityView();const stale=status==='complete'&&!report,complete=status==='complete'&&!!report,failure=['error','cancelled'].includes(status)||stale,waiting=status==='waiting';const title=stale?'Your report needs rebuilding.':complete?'Your financial year is ready.':waiting?'Your input is needed.':failure?'The calculation has stopped.':status==='uploading'?'Reading your selected records.':status==='idle'?'Start with your records.':'Following your Bitcoin’s history.';
const labels={loading:'Reading your statements and wallet records',identity:'Identifying wallets and exchanges',tracing:'Tracing ownership and transaction history',calculating:'Calculating your financial year',reporting:'Building your interactive report',balances:'Valuing your latest supplied balances',watching:'Checking live watched addresses',explorer:'Corroborating historical transaction links'};
const body=el('section',{},hero(complete?'CALCULATION COMPLETE':waiting?'YOUR INPUT IS NEEDED':'CALCULATION WORKSPACE',title,complete?'Explore your totals, or follow the path behind any CGT event.':waiting?'Answer the transaction question below to continue.':stale?'Your records or ownership changed. Complete Ownership and rebuild the CGT report.':failure?'Check the activity log below for the explanation. You can return to setup to correct your records.':'Statement parsing, tracing and historical price lookups appear in the activity log below.'));
const runStatus=el('div',{class:'card run-status'},el('span',{class:'status-orbit'+(!complete&&!failure&&!waiting?' busy':'')},icon(complete?'check':waiting?'info':failure?'close':'refresh')),el('div',{},el('h2',{},complete?report.events.length+' CGT components generated':waiting?'Waiting for your answer':failure?'No completed report generated':status==='idle'?'No active calculation':status==='uploading'?'Preparing your inputs':stageLabel||labels[stage]||'Processing your records'),el('p',{class:'subtle'},complete?report.taxpayer+' · FY '+report.financial_year:waiting?'The calculation will continue after your answer.':failure?'Existing records and completed reports are unchanged.':'Please keep this page open.')));
if(['running','waiting','uploading'].includes(status))runStatus.append(el('div',{class:'run-actions'},button('Cancel','small outline',cancelRun)));
if(failure||status==='idle')runStatus.append(el('div',{class:'run-actions'},button('Return to setup','small outline',()=>go('setup'),'arrow')));
body.append(runStatus);
if(!failure&&status!=='idle'&&status!=='uploading')body.append(el('div',{class:'stage-list'},...stageOrder.map((s,i)=>el('span',{class:'stage '+(complete||stageOrder.indexOf(stage)>i?'done':s===stage?'current':'')},['Read records','Identify wallets','Trace ownership','Calculate','Build report','Value balances','Watch addresses','Link transactions'][i]))));
if(pending)body.append(promptView());if(complete)body.append(reportLinks());body.append(consoleView());return body;}
function promptView(){const p=pending;const wrap=el('section',{class:'prompt-card','aria-label':'Question from the tax core'},el('div',{class:'prompt-eyebrow'},'TRANSACTION TRACE CHECK'),el('pre',{},displayText(p.context+(p.context?'\n\n':'')+p.prompt)));const actions=el('div',{class:'prompt-actions'});const error=el('div',{hidden:true});
async function send(answer){if(answering)return;answering=true;for(const b of actions.querySelectorAll('button'))b.disabled=true;try{await post('/api/answer',{sequence:p.sequence,answer});pending=null;status='running';render();}catch(err){error.replaceChildren(errorPanel(err.message));error.hidden=false;}finally{answering=false;for(const b of actions.querySelectorAll('button'))b.disabled=false;}}
if(p.kind==='asset_basis'){
 const lots=el('div',{class:'asset-basis-lots'});let count=0;
 function add(){if(count>=100)return;count++;const qty=el('input',{type:'text',inputmode:'decimal',value:count===1?p.quantity:'','aria-label':'Acquisition quantity'}),acquired=el('input',{type:'date','aria-label':'Acquisition date UTC'}),cost=el('input',{type:'number',min:'0',step:'any','aria-label':'Acquisition cost AUD'}),split=el('input',{type:'checkbox'}),transition=el('input',{type:'number',min:'0',step:'any','aria-label':'Transition AUD value per unit'});split.onchange=()=>{cost.disabled=split.checked;if(split.checked)cost.value='0';};const row=el('section',{class:'card asset-basis-parcel'},field('Quantity ('+p.asset_unit+')',qty),field('Acquired date (UTC)',acquired),field('Total acquisition cost',cost),el('label',{class:'checkbox-row'},split,'Investment received from a chain split (zero cost base)'),p.needs_transition?field('Transition AUD value per unit, if acquired before the reform',transition):null);row.read=()=>({quantity:qty.value,acquired:acquired.value+'T00:00:00Z',cost_aud:cost.value,chain_split:split.checked,...(p.needs_transition?{transition_aud_per_unit:transition.value}:{})});lots.append(row);}
 add();actions.append(lots,button('Add acquisition parcel','outline',add,'plus'),button('Done','primary',()=>{try{const values=[...lots.children].map(n=>n.read());if(values.some(v=>!v.quantity||!v.cost_aud||!/^\d{4}-\d\d-\d\dT/.test(v.acquired)))throw Error('Enter the quantity, acquisition date and AUD cost for each parcel.');const total=values.reduce((a,v)=>a+Number(v.quantity),0);if(Math.abs(total-Number(p.quantity))>1e-10)throw Error('Parcel quantities must equal '+p.quantity+' '+p.asset_unit+'.');send(JSON.stringify({lots:values}));}catch(e){error.replaceChildren(errorPanel(e.message));error.hidden=false;}},'check'));
}else if(p.kind==='ranking'){const order=p.choices.map(c=>({...c}));const list=el('div',{class:'ranking-list'});function draw(){list.replaceChildren(...order.map((item,i)=>el('div',{class:'ranking-row'},el('span',{},(i+1)+'. '+item.name),el('span',{},button('↑','small outline',()=>{[order[i-1],order[i]]=[order[i],order[i-1]];draw();},null,{disabled:i===0}),button('↓','small outline',()=>{[order[i+1],order[i]]=[order[i],order[i+1]];draw();},null,{disabled:i===order.length-1})))));for(const [i,row] of [...list.children].entries()){row.querySelectorAll('button')[0].disabled=i===0;row.querySelectorAll('button')[1].disabled=i===order.length-1;}}draw();actions.append(list,button('Done','primary',()=>send(JSON.stringify(order.map(c=>c.id))),'check'));}else if(p.kind==='yesno'){actions.append(button('Yes','primary',()=>send('y'),'check'),button('No','outline',()=>send('n'),'close'));}else{const suggestion=p.prompt.match(/suggested: ([^)]+)\)/)?.[1]||'';const input=el('input',{type:'text',id:'prompt-answer',placeholder:suggestion||'Enter your answer',maxLength:1000,'aria-label':'Answer to the current question'});input.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();send(input.value);}});actions.append(input,button('Continue','primary',()=>send(input.value),'arrow'));}
wrap.append(actions,error,el('div',{class:'prompt-help'},p.kind==='ranking'?'Order highest predicted income first and lowest last. This is an input to the disclosed accounting convention.':p.kind==='asset_basis'?'Enter the acquisition facts for the supplied quantity. Sale amounts are already taken from the exchange spreadsheet.':'Choose based on the taxpayer’s ownership. No answer is selected automatically.'));return wrap;}
async function cancelRun(){if(status==='uploading'){toast('Please wait for the selected files to finish reading.');return;}try{await post('/api/cancel',{});status='cancelled';pending=null;render();}catch(e){toast(e.message);}}
function reportLinks(){return el('div',{class:'overview-grid'},...[
 ['totals','chart','Financial Year Totals','The totals from your working paper, in their original order.','View totals'],
 ['history','route','Every event. Every step.','Follow acquisitions, wallet transfers and disposals.','Explore CGT history'],
 ['balances','wallet','Your latest balances.','Every supplied wallet and your Bitaroo exchange balance.','View wallet balances']
].map(([routeName,ic,title,description,cta])=>navigationControl(el('button',{type:'button',class:'link-card',onclick:()=>go(routeName)},el('span',{class:'card-icon'},icon(ic)),el('h2',{},title),el('p',{},description),el('span',{class:'link-card-foot'},cta,icon('arrow'))),routeName)));}
function totalLabel(label){return ({'Grand total without CGT Discount applied':'Net capital gain / loss before CGT discount','Grand total with CGT Discount applied':'Net capital gain / loss after CGT discount','Total sum held longer than 12 months with CGT 50% Discount':'Remaining long-term gains after losses and CGT discount'})[label]||label;}
function total(label){return report.totals.find(t=>t.label===label)?.value||'—';}
function reportYearToolbar(){
if(!report?.annual_reports)return null;
const years=report.annual_reports,year=Number(report.selected_year??Object.keys(years).find(y=>years[y].financial_year===report.financial_year)),maximum=Number(report.maximum_year),minimum=Number(report.minimum_year);
function select(fy){const entry=years[String(fy)];if(!entry||entry.owner_id!==report.owner_id)return;const common={annual_reports:years,minimum_year:minimum,maximum_year:maximum,selected_year:fy,calculation_scope:report.calculation_scope,balance_report:report.balance_report};report={...entry,...common};query='';auditOpen.clear();render();}
const previous=button('←','outline',()=>select(year-1));previous.disabled=year<=minimum;previous.setAttribute('aria-label','Previous financial year');
const next=button('→','outline',()=>select(year+1));next.disabled=year>=maximum;next.setAttribute('aria-label','Next financial year');
const group=el('div',{class:'year-report-toolbar'},previous,el('strong',{},year+' - '+(year+1)+' Financial Year'),next);
return group;
}
function allocationConventionView(){const entries=(report?.allocation_convention||[]).filter(a=>a.transactions?.length);if(!entries.length)return null;return el('details',{class:'card allocation-convention'},el('summary',{},'Joint-payment accounting convention and search details'),el('p',{},'Recipient attribution and equal sender fee shares are accounting assumptions; the blockchain does not identify which input funded each output. Each year is recomputed using only its historical prefix. No saved allocation ledger or template is used.'),el('p',{},'The search minimises calculated annual taxable capital gains, with income-ranking and proportional-allocation tie-breaks. A global minimum and personal income-tax saving are not certified.'),...entries.map(a=>el('details',{},el('summary',{},a.financial_year+' · '+a.transactions.length+' jointly funded transactions'),el('pre',{},JSON.stringify(a,null,2)))));}
function totalsView(){if(!report)return emptyView();const hasCapitalLoss=Number(report.annual_tax?.net_loss)>0;const content=el('section',{},hero('FINANCIAL YEAR '+report.financial_year,'Your year, accounted for.',report.taxpayer+' · The totals below follow the same order and calculations as your working paper.'));
content.append(reportYearToolbar());content.append(el('div',{class:'metrics'},el('div',{class:'metric featured'+(hasCapitalLoss?' capital-loss':'')},el('p',{class:'metric-label'},hasCapitalLoss?'Net capital loss carried forward':'Net capital gain after CGT discount'),el('div',{class:'metric-value'},total('Grand total with CGT Discount applied')),el('p',{class:'metric-caption'},hasCapitalLoss?'Loss remaining after gains; no CGT discount applies':'Net capital gain after losses and applicable discounts')),el('div',{class:'metric'},el('p',{class:'metric-label'},'Net capital gain / loss before CGT discount'),el('div',{class:'metric-value'},total('Grand total without CGT Discount applied')),el('p',{class:'metric-caption'},'After losses, before the CGT discount')),el('div',{class:'metric'},el('p',{class:'metric-label'},'CGT components'),el('div',{class:'metric-value'},String(report.events.length)),el('p',{class:'metric-caption'},'Includes fee events and separate holding buckets'))));
const annualNote=report.annual_tax?el('p',{class:'subtle'},'Capital losses are applied before CGT discounts. Taxable net capital gain: '+cash(report.annual_tax.net_gain)+'.'+(hasCapitalLoss?' Unapplied capital losses to carry forward: '+cash(report.annual_tax.net_loss)+'. The negative grand totals show this loss, not a deduction from other income. No CGT discount applies to the loss.':'')):null;
const table=el('table',{class:'totals-table'},el('caption',{class:'sr-only'},'Financial Year Totals in working-paper order'),el('tbody',{},...report.totals.map(t=>el('tr',{class:t.label.startsWith('Grand total')?'major'+(hasCapitalLoss?' capital-loss':''):''},el('td',{},totalLabel(t.label)),el('td',{},t.value)))));
if(report.validation_example)content.append(el('div',{class:'review-card'},'Validation example · '+report.validation_example));
const convention=allocationConventionView();if(convention)content.append(convention);
content.append(el('section',{class:'card totals-card'},el('div',{class:'totals-title'},el('h2',{},'Financial Year Totals'),el('span',{class:'unit-label'},'FY '+report.financial_year+' · AUD')),table,annualNote,report.matching_window?el('p',{class:'subtle'},'Transaction matching tolerance: '+report.matching_window.label):null),el('div',{class:'report-footer-links'},button('Save HTML report','outline',saveReport,'download'),button('Explore CGT history','primary',()=>go('history'),'arrow')));
if(offline)content.append(el('div',{class:'saved-banner'},icon('file'),'Saved on '+humanDate(report.created_utc)+' · Works offline in Firefox'));
return content;}
function emptyView(){return el('section',{class:'empty-state'},el('h2',{},'Your report will appear here.'),el('p',{},'Complete a calculation to explore your financial year.'),button('Set up a report','primary',()=>go('setup'),'arrow'));}
function historyView(){if(!report)return emptyView();const content=el('section',{},hero('FOLLOW THE BITCOIN','Every CGT event has a history.',report.taxpayer+' · FY '+report.financial_year+' · Follow each source parcel from left to right. Hover or focus a dot for transaction details; select it to keep them open.'));
content.append(reportYearToolbar());const search=el('input',{type:'text',placeholder:'Search events, wallets or exchanges…',value:query,'aria-label':'Search CGT events',id:'event-search'});
search.addEventListener('input',()=>{query=search.value;renderEventList();});const tabs=el('div',{class:'filter-tabs',role:'group','aria-label':'Filter CGT events'},...[['all','All events'],['sale','Sales'],['transfer','Transfers'],['fee','Fees']].map(([value,label])=>el('button',{type:'button',class:filter===value?'selected':'',onclick:()=>{filter=value;for(const b of tabs.children)b.classList.toggle('selected',b.textContent===label);renderEventList();}},label)));
if(report.validation_example)content.append(el('div',{class:'review-card'},'Validation example · '+report.validation_example));
content.append(el('div',{class:'toolbar'},el('div',{class:'search-field'},icon('search'),search),tabs),el('div',{class:'history-intro'},el('span',{id:'event-count',class:'subtle'}),el('div',{class:'legend'},el('span',{},el('i',{class:'exchange-dot'}),'Exchange'),el('span',{},el('i',{}),'Wallet'),el('span',{},el('i',{class:'fee-dot'}),'Fee'))),el('div',{id:'event-list'}));return content;}
function renderEventList(){const list=$('#event-list');if(!list||!report)return;hideTip();const q=query.trim().toLowerCase();const events=report.events.filter(e=>(filter==='all'||e.kind===filter)&&(!q||[String(e.id),e.description,displayText(e.description),e.wallet,e.utc,humanDate(e.utc),...e.paths.flatMap(p=>p.nodes.map(n=>n.label))].join(' ').toLowerCase().includes(q)));
$('#event-count').textContent=events.length?events.length+' CGT components · all source paths shown':'No matching CGT events';list.replaceChildren(...events.map(eventCard));if(!events.length)list.append(el('div',{class:'empty-state'},el('h2',{},'No events match this search.'),el('p',{},'Try another wallet, exchange, date or event number.')));scheduleScrollDock();}
function assetAmount(value,unit='BTC'){return unit==='BTC'?btc(value):String(value)+' '+unit;}
function eventCard(event){const card=el('article',{class:'event-card','data-event-id':event.id});const gain=Number(event.gain);
card.append(el('header',{class:'event-heading'},el('div',{},el('div',{class:'event-meta'},el('span',{class:'event-id'},'CGT EVENT '+event.id),el('span',{class:'badge '+event.kind},event.kind==='fee'?'Network fee':event.kind==='sale'?'Sale':'External transfer'),el('span',{class:'event-date'},humanDate(event.utc)+' · '+event.bucket)),el('h3',{},displayText(event.description))),el('div',{class:'event-money'},el('strong',{class:gain<0?'loss':''},event.gain_display),el('small',{},gain<0?'Capital loss':'Capital gain'))));
const paths=event.paths;
if(paths.length)card.append(convergedHistory(event,paths));
if(!event.paths.length)card.append(el('div',{class:'info-banner'},icon('info'),'No structured source path is available for this component. The recorded calculation details remain available below.'));
const bottom=el('div',{class:'event-bottom'},el('span',{},assetAmount(event.btc,event.asset_unit)+' · '+event.paths.length+' acquisition '+(event.paths.length===1?'path':'paths')));
bottom.append(el('button',{type:'button',onclick:()=>{if(auditOpen.has(event.id))auditOpen.delete(event.id);else auditOpen.add(event.id);renderEventList();},'aria-expanded':auditOpen.has(event.id)},auditOpen.has(event.id)?'Hide calculation':'Calculation details'));
card.append(bottom);if(auditOpen.has(event.id))card.append(el('section',{class:'event-audit'},el('div',{class:'audit-money'},el('span',{},'Proceeds: '+event.proceeds_display),el('span',{},'Cost base: '+event.cost_display),el('span',{},'Gain / loss: '+event.gain_display)),el('pre',{},displayText(event.notes.join('\n')))));return card;}

const walletFilter={owner:'all',active:true,extinct:false};
let walletOwnerScope=null,walletOwnerEdit=0;
async function walletOwnerRequest(action,data,session){
 const response=await fetch('/desktop/api/wallet-owner.'+action,{method:'POST',
  headers:{'Content-Type':'application/json','X-Session-Token':session},body:JSON.stringify(data)});
 if(!response.ok)throw Error('Could not save the wallet owner preference.');
 return response.json();
}
function restoreWalletOwner(owners,changed){
 const profile=WallabyDesktop.profileScope(),session=token;
 const scope=profile&&family.user?.id?JSON.stringify([profile,family.user.id,session]):null;
 if(walletOwnerScope!==scope){
  resetWalletOwner();
  walletOwnerScope=scope;
  if(scope){
   const edit=walletOwnerEdit;
   void walletOwnerRequest('read',{},session).then(({owner})=>{
    if(walletOwnerScope!==scope||token!==session||edit!==walletOwnerEdit)return;
    if(owners.includes(owner))walletFilter.owner=owner;
    changed();
   }).catch(()=>{});
  }
 }
 if(walletFilter.owner!=='all'&&!owners.includes(walletFilter.owner))walletFilter.owner='all';
}
function resetWalletOwner(){
 walletOwnerEdit++;walletOwnerScope=null;Object.assign(walletFilter,{owner:'all',active:true,extinct:false});
}
function setWalletKind(kind,value){walletFilter[kind]=value;if(!walletFilter.active&&!walletFilter.extinct)walletFilter[kind==='active'?'extinct':'active']=true;}
function walletVisible(wallet){return (walletFilter.owner==='all'||(wallet.owner_name||'Unknown')===walletFilter.owner)&&(wallet.extinct?walletFilter.extinct:walletFilter.active);}
function walletBalanceCardName(wallet){
 const owner=typeof wallet.owner_name==='string'&&wallet.owner_name.trim();
 const personalBitaroo=wallet.kind==='bitaroo'||wallet.kind==='exchange'&&/^Bitaroo(?:\b|_)/i.test(wallet.name||'');
 return personalBitaroo&&!wallet.smsf&&!/\bSMSF\b/i.test(wallet.name||'')&&owner
  ? 'Bitaroo Exchange - '+owner : wallet.name;
}
function activeWalletCard(wallet){
const title=walletBalanceCardName(wallet);
const exchange=['exchange','bitaroo'].includes(wallet.kind);
const card=el('article',{tabIndex:0,class:'balance-card '+wallet.state+(exchange?' exchange-balance-card':''),'data-descriptor-id':wallet.descriptor_id||'','aria-label':title+' · '+(wallet.value_aud!==null?walletCardCash(wallet.value_aud):'Valuation unavailable')},resourceIcons({multisig:wallet.multisig,has_vault:wallet.has_vault,watch_only:wallet.watch_only,disc_only:wallet.disc_only,has_disc:wallet.has_disc,smsf:wallet.smsf,extinct:wallet.extinct,kind:wallet.kind==='exchange'?'exchange':'descriptor'}),el('span',{class:'balance-btc'},wallet.btc!==null&&wallet.btc!==undefined?btc(wallet.btc):'Bitcoin balance unavailable'),el('strong',{},title),el('span',{class:'balance-aud'},wallet.value_aud!==null?walletCardCash(wallet.value_aud):'Value unavailable'),el('span',{class:'balance-state'},wallet.state==='unavailable'?'Profit/loss unavailable':wallet.state==='neutral'?'No unrealised gain or loss':wallet.state==='profit'?'Unrealised profit':'Unrealised loss'));
if(exchange)card.addEventListener('pointerleave',()=>{
 if(card.contains(document.activeElement))document.activeElement.blur();
});
const details={balance_summary:true,multisig:wallet.multisig||[],signers:wallet.signers||[],gain_aud:wallet.unrealised_gain_aud,Owner:wallet.owner_name||'Unknown',SMSF:wallet.smsf?'Yes':'No',purchase_aud:wallet.cost_basis_aud,average_purchase_aud:window.WallabyBuilderValues.averageCostAud(wallet.cost_basis_aud,wallet.btc),balance_btc:wallet.btc,Sources:wallet.balance_sources||[],balance_evidence_note:wallet.balance_evidence_note||'',retirement_wallet:wallet};
if(!window.WallabyDesktop){const show=pin=>showTip(title,'',{...details,multisig:wallet.multisig||[],signers:wallet.signers||[]},card,pin);card.addEventListener('pointermove',e=>{if(!tipPinned&&!e.target.closest('[data-resource-icon]')&&!e.target.closest('.desktop-card-actions'))show(false);});card.addEventListener('pointerenter',()=>{if(!tipPinned)show(false);});card.addEventListener('pointerleave',delayHideTip);card.addEventListener('focus',()=>{if(!tipPinned)show(false);});card.addEventListener('blur',delayHideTip);}card.addEventListener('click',e=>{if(!e.target.closest('.desktop-card-actions')&&!exchange)openWalletHistory(wallet,card);});card.addEventListener('keydown',e=>{if(!exchange&&e.target===card&&(e.key==='Enter'||e.key===' ')){e.preventDefault();openWalletHistory(wallet,card);}});if(window.WallabyDesktop)card.append(WallabyDesktop.cardActions(wallet,family));return card;}
function retirementReason(wallet){
 if(wallet.extinct)return 'Extinct wallets cannot be made extinct again.';
 if(wallet.kind==='exchange'||wallet.kind==='bitaroo')return 'Exchanges cannot be made extinct.';
 if(offline)return 'Open the live Wallaby Dashboard to request retirement.';
 if(wallet.owner_name!==family.user?.name)return 'Only the wallet owner can request retirement.';
 if(wallet.btc===null||wallet.btc===undefined||!Number.isFinite(Number(wallet.btc)))return 'Wallet balance is unavailable. Verify Balances before retirement.';
 if(Number(wallet.btc)!==0)return 'Only zero-balance wallets can become extinct. This wallet still contains Bitcoin.';
 if(!wallet.descriptor_id)return 'Retirement requires a current node descriptor wallet.';
 return '';
}
function restorationControl(wallet){const wrap=el('div',{class:'wallet-retirement'}),restore=button('Restore Wallet','small primary',()=>{const dialog=el('dialog',{class:'wallaby-dialog'},el('h2',{},'Restore this wallet?'),el('p',{},'Wallaby Dashboard will return this wallet to Active Wallets immediately. Agent restoration requires locally approved direct SSH from an Agent holding the original active wallet. Public Extinct history cannot recreate private keys. A warning stays visible until an active private-key copy is detected.'));const close=()=>{dialog.close();dialog.remove();};dialog.append(button('Cancel','outline',close),button('Restore Wallet','primary',async()=>{try{await post('/api/wallets/restore',{request_hash:wallet.retirement_hash,confirmed:true,...(wallet.restore_node_id?{node_id:wallet.restore_node_id}:{})});close();walletFilter.active=true;await loadFamily();renderLive();await pollNotices();}catch(e){toast(e.message);}}));document.body.append(dialog);dialog.showModal();},'refresh');restore.disabled=!wallet.retirement_hash||wallet.owner_id!==family.user?.id;restore.title=restore.disabled?'The original active wallet policy and its owner must be available in this Wallaby Dashboard profile.':'Return to Active Wallets and request direct SSH restoration';wrap.append(restore);return wrap;}
function retirementControl(wallet){
 if(wallet.extinct)return restorationControl(wallet);
 const reason=retirementReason(wallet);
 const wrap=el('div',{class:'wallet-retirement'}),request=button('Make Extinct','small danger',async()=>{
  try{if(retirementReason(wallet)){toast(retirementReason(wallet));return;}const options=await (await api('/api/wallets/retirement-options')).json(),entry=(family.ownership||[]).find(r=>r.kind==='descriptor'&&r.source===wallet.descriptor_id),nodes=options[entry?.id]||[];
   if(!entry){toast('This card has no current descriptor ownership assignment. Refresh Ownership and Verify Balances.');return;}
   if(!nodes.length){const info=await(await api('/api/wallets/retirement-readiness?wallet_id='+encodeURIComponent(entry.id))).json();const dialog=el('dialog',{class:'wallaby-dialog retirement-readiness'},el('h2',{},'Retirement Agent readiness'),...info.nodes.map(n=>el('section',{},el('h3',{},n.hostname+(n.agent_version?' · Agent '+n.agent_version:'')),...(n.reasons.length?n.reasons:['Ready']).map(t=>el('p',{},t)))),!info.nodes.length?note('No remembered nodes. Connect an Agent first.'):null);const close=()=>{dialog.close();dialog.remove();};dialog.append(button('Refresh Agent wallets','outline',async()=>{await post('/api/nodes/inventory-refresh',{});close();toast('Agent wallet discovery requested. Retry after it completes.');}),button('Close','outline',close));document.body.append(dialog);dialog.showModal();return;}
   const dialog=el('dialog',{class:'retirement-dialog'},el('h2',{},'Make wallet extinct'),note('The Agent will verify that the wallet is empty and reconstruct its labelled historical addresses. First, Agents with an existing Extinct wallet receive a preservation request. Wallaby Dashboard verifies at least one completed archive before requesting deletion on any holder. Every deletion requires local Agent approval. Cold laptops without an Extinct wallet receive deletion only. Offline holders stay pending. Physical archive handling remains on the Agent.'));
   const select=el('p',{class:'subtle'},'Requests go to every known holder. Ready now: '+nodes.map(n=>n.hostname).join(', '));
   const close=()=>{dialog.close();dialog.remove();};dialog.append(select,button('Cancel','outline',close),button('Request local review','primary',async()=>{try{await post('/api/wallets/retire',{wallet_id:entry.id,node_id:nodes[0].id,confirmed:true});close();await loadFamily();renderLive();toast('Preservation requested on existing Extinct wallets. No deletion is requested until archived history is verified.');}catch(e){toast(e.message);}}));document.body.append(dialog);dialog.showModal();
  }catch(e){toast(e.message);}
 });request.disabled=!!reason;request.title=reason||'Preserve history first, then request locally approved deletion.';wrap.append(request,WallabyArchives.control({el,button,wallet,api,family,toast}),WallabyRenames.control({el,button,wallet,api,family,toast,refresh:pollRetirements}));if(reason)wrap.append(el('p',{class:'subtle retirement-reason'},reason));return wrap;
}
let retirementRows=[],retirementUser=null,retirementBusy=false;
async function pollRetirements(){if(offline||route()!=='balances'||!family.user||retirementBusy)return;const user=family.user.id;retirementBusy=true;try{const pending=await(await api('/api/wallets/processes')).json();if(user!==family.user?.id)return;const rows=pending.retirements||[],archives=pending.archives||{},renames=pending.renames||{},walletBuild=pending.builders?.wallet||{},transactionBuild=pending.builders?.transaction||{};const nodesChanged=JSON.stringify(family.process_nodes)!==JSON.stringify(pending.nodes);family.process_nodes=pending.nodes||[];const builderChanged=JSON.stringify(family.builders)!==JSON.stringify({wallet:walletBuild,transaction:transactionBuild});family.builders={wallet:walletBuild,transaction:transactionBuild};const restorationChanged=JSON.stringify(family.wallet_restorations||[])!==JSON.stringify(pending.restorations||[]);family.wallet_restorations=pending.restorations||[];const archiveChanged=restorationChanged||nodesChanged||builderChanged||JSON.stringify(family.archive_queue)!==JSON.stringify(archives)||JSON.stringify(family.rename_queue)!==JSON.stringify(renames);family.archive_queue=archives;family.rename_queue=renames;if(user!==family.user?.id)return;const changed=archiveChanged||retirementUser!==user||JSON.stringify(rows)!==JSON.stringify(retirementRows);retirementRows=rows;retirementUser=user;if(changed&&route()==='balances')renderLive();}catch(e){toast(e.message);}finally{retirementBusy=false;}}
setInterval(pollRetirements,3000);
function cancelRetirement(row){if(row.can_restore)return restorationControl({extinct:true,retirement_hash:row.request_hash,owner_id:family.user.id,restore_node_id:row.restore_node_id}).querySelector('button').click();const feedback=el('p',{role:'alert'}),dialog=el('dialog',{class:'wallaby-dialog'},el('h2',{},'Cancel this extinction process?'),el('p',{},'Unsent requests will stop. Requests already delivered need local Agent cancellation or denial; deletion that has already completed cannot be undone.'),feedback),close=()=>{dialog.close();dialog.remove();};dialog.append(button('No','outline',close),button('Yes, request cancellation','danger',async()=>{try{await post('/api/wallets/retirement-cancel',{request_hash:row.request_hash,confirmed:true});close();await pollRetirements();}catch(e){feedback.textContent=e.message;}}));document.body.append(dialog);dialog.showModal();}

function archiveNoticeRows(includeArchive=true){return (noticeData.notifications||[]).filter(n=>n.kind==='bitaroo_warning'||includeArchive&&n.kind==='archive_outcome').map(n=>el('article',{class:'card notification-card notification-warning '+(n.severity==='green'?'notification-success':n.severity==='red'?'overdue':''),'data-notice-id':n.id},n.kind==='bitaroo_warning'?button(humanDate(n.created_utc).replace(/z$/,' UTC')+' - '+n.text,'notification-open',()=>go('ownership'),'bell'):el('p',{},humanDate(n.created_utc).replace(/z$/,' UTC')+' - '+n.text)));}

function walletArchiveNotices(includeArchive=true){return el('section',{id:'wallet-archive-notices','aria-label':'Wallet notices'},...archiveNoticeRows(includeArchive));}
function refreshArchiveNotices(){const area=document.getElementById('wallet-archive-notices');if(area)area.replaceChildren(...archiveNoticeRows(route()!=='vaults'));}
function balancesView(){
 const balanceReport=offline?(report?.balance_report||report):family.balance_report;
 if(!balanceReport?.balances)return offline?emptyView():!family.ownership_assignment_required?el('section',{},hero('YOUR BITCOIN, AT A GLANCE','Wallets','Current holdings and the history of your extinct wallets.'),walletArchiveNotices(),note('No saved wallet balances are available yet.')):el('section',{},walletArchiveNotices(),ownershipNeededView());
 const data=balanceReport.balances,all=[...data.wallets.filter(w=>!w.extinct),...(data.extinct_wallets||[])];
 const content=el('section',{},hero('YOUR BITCOIN, AT A GLANCE','Wallets','Current holdings and the history of your extinct wallets.'),walletArchiveNotices(),...(family.wallet_restorations||[]).filter(r=>r.warning).map(r=>el('p',{class:'card notification-card notification-warning overdue',role:'alert'},humanDate(r.created_utc).replace(/z$/,' UTC')+' - '+r.name+': '+r.warning)));queueMicrotask(pollRetirements);
 if(!offline&&family.saved_data)content.append(note('Showing the last verified wallet data. Node updates are checked in the background.'));
 if(!offline)content.append(el('div',{class:'family-actions'},button('Verify Balances in Ownership','outline',()=>{go('ownership');scrollOwnership('ownership-confirm');},'refresh')));
 content.append(el('div',{class:'balance-valuation'},data.price_aud_per_btc?cash(data.price_aud_per_btc)+' per Bitcoin · '+humanDate(data.valuation_utc):'Current valuation unavailable. '+displayText(data.valuation_error||'')));
 if(data.basis_replay_error)content.append(el('div',{class:'info-banner'},displayText(data.basis_replay_error)));
 const owners=[...new Set(all.map(w=>w.owner_name||'Unknown'))].sort((a,b)=>a.localeCompare(b));restoreWalletOwner(owners,()=>{if(owner.isConnected){owner.value=walletFilter.owner;draw();}else if(route()==='balances')renderLive();});
 const owner=el('select',{'aria-label':'Filter wallets by owner',onchange:()=>{walletFilter.owner=owner.value;walletOwnerEdit++;if(walletOwnerScope)void walletOwnerRequest('save',{owner:owner.value},token).catch(e=>toast(e.message));draw();}},el('option',{value:'all'},'All Owners'),...owners.map(name=>el('option',{value:name},name)));owner.value=walletFilter.owner;
 const active=el('input',{type:'checkbox',checked:walletFilter.active}),extinct=el('input',{type:'checkbox',checked:walletFilter.extinct});
 const change=(kind,control)=>{setWalletKind(kind,control.checked);active.checked=walletFilter.active;extinct.checked=walletFilter.extinct;draw();};active.addEventListener('change',()=>change('active',active));extinct.addEventListener('change',()=>change('extinct',extinct));
 content.append(el('div',{class:'wallet-filters'},owner,el('label',{},active,'Active Wallets'),el('label',{},extinct,'Extinct Wallets')));
 const grid=el('div',{class:'balance-grid'});function draw(){grid.replaceChildren();const visible=all.filter(walletVisible).sort((a,b)=>a.name.localeCompare(b.name));
  for(const wallet of visible){if(wallet.extinct){const card=el('button',{type:'button',class:'balance-card extinct',title:window.WallabyDesktop?null:'Owner: '+wallet.owner_name,'aria-label':wallet.name+' · Extinct Wallet'},el('span',{class:'card-icon'},icon('extinct')),el('strong',{},wallet.name),el('span',{class:'wallet-years'},wallet.activity_years));if(!window.WallabyDesktop){const show=pin=>showTip(wallet.name,'Extinct Wallet',{Owner:wallet.owner_name,Years:wallet.activity_years,retirement_wallet:wallet},card,pin);card.addEventListener('pointerenter',()=>{if(!tipPinned)show(false);});card.addEventListener('pointerleave',delayHideTip);card.addEventListener('focus',()=>show(false));card.addEventListener('blur',delayHideTip);}card.addEventListener('click',()=>openWalletHistory(wallet,card));grid.append(card);}
   else grid.append(el('div',{class:'wallet-card-wrap'},activeWalletCard(wallet)));}
  if(!visible.length)grid.append(note('No wallets match these filters.'));
 }draw();content.append(grid,WallabyProcesses.view({el,button,retirements:retirementRows,restorations:family.wallet_restorations||[],archives:family.archive_queue,renames:family.rename_queue,builders:family.builders,nodes:family.process_nodes||[],cancelExtinction:cancelRetirement,api,refresh:pollRetirements,toast}));return content;
}

let dockFrame=0,dockTarget=null,dockSync=false;
function scheduleScrollDock(){if(!dockFrame)dockFrame=requestAnimationFrame(()=>{dockFrame=0;updateScrollDock();});}
function updateScrollDock(){const dock=$('#event-scroll-dock'),control=$('#event-scroll-control');if(!dock)return;let active=null;
if(route()==='history')for(const scroller of document.querySelectorAll('.converged-scroll')){const r=scroller.getBoundingClientRect();if(scroller.scrollWidth>scroller.clientWidth+2&&r.top<innerHeight-130&&r.bottom>innerHeight+20){active=scroller;break;}}
if(!active){dock.hidden=true;dockTarget=null;return;}dockTarget=active;const rect=active.getBoundingClientRect();dock.style.left=Math.max(10,rect.left)+'px';dock.style.width=Math.min(rect.width,innerWidth-Math.max(10,rect.left)-10)+'px';dock.hidden=false;$('#event-scroll-label').textContent='CGT event '+active.closest('.event-card').dataset.eventId+' · Scroll transaction history';$('#event-scroll-space').style.width=(control.clientWidth+active.scrollWidth-active.clientWidth)+'px';dockSync=true;control.scrollLeft=active.scrollLeft;dockSync=false;}
$('#event-scroll-control').addEventListener('scroll',()=>{if(!dockSync&&dockTarget)dockTarget.scrollLeft=$('#event-scroll-control').scrollLeft;},{passive:true});
document.addEventListener('scroll',event=>{if(event.target?.classList?.contains('converged-scroll')&&event.target===dockTarget){dockSync=true;$('#event-scroll-control').scrollLeft=dockTarget.scrollLeft;dockSync=false;}scheduleScrollDock();}, {capture:true,passive:true});window.addEventListener('resize',scheduleScrollDock);

function openExplorer(url){if(url)window.open(url,'_blank','noopener,noreferrer');}
function explorerLink(url,label){return el('a',{href:url,target:'_blank',rel:'noopener noreferrer'},label);}
function convergedHistory(event,paths){
const scroller=el('div',{class:'path-scroll converged-scroll',tabIndex:0,'aria-label':'Complete transaction history for CGT event '+event.id});
scroller.append(el('div',{class:'convergence-caption'},event.paths.length+' acquisition '+(event.paths.length===1?'path':'paths')+' · One box per wallet. Each transaction has its own dot. Hover a dot to highlight its paths.'));
const graph=WallabyHistory.build(event),canvas=el('div',{class:'history-graph',style:'width:'+graph.width+'px;height:'+graph.height+'px'}),ns='http://www.w3.org/2000/svg';
const edgeElements=new Map(),boxElements=new Map();let highlightedMembers=null;
const highlight=members=>{if(highlightedMembers===members&&canvas.classList.contains('has-active-flow'))return;highlightedMembers=members;for(const other of document.querySelectorAll('.has-active-flow'))if(other!==canvas){other.classList.remove('has-active-flow');for(const item of other.querySelectorAll('.flow-active'))item.classList.remove('flow-active');}const selected=new Set(members);canvas.classList.add('has-active-flow');for(const edge of graph.edges)edgeElements.get(edge)?.classList.toggle('flow-active',edge.members.some(i=>selected.has(i)));for(const n of graph.nodes){const box=boxElements.get(n);box?.classList.toggle('flow-active',n.members.some(i=>selected.has(i)));for(const port of [...n.incoming,...n.outgoing])box?.querySelector('[data-port-id="'+port.id+'"]')?.classList.toggle('flow-active',port.members.some(i=>selected.has(i)));}};
const clearHighlight=()=>{highlightedMembers=null;canvas.classList.remove('has-active-flow');for(const n of canvas.querySelectorAll('.flow-active'))n.classList.remove('flow-active');};
canvas.addEventListener('pointerleave',clearHighlight);
const wires=document.createElementNS(ns,'svg');wires.setAttribute('class','history-wires');wires.setAttribute('width',graph.width);wires.setAttribute('height',graph.height);wires.setAttribute('aria-hidden','true');
for(const edge of graph.edges){const line=document.createElementNS(ns,'path');for(const [key,value]of Object.entries({d:edge.d,'data-from':edge.from,'data-to':edge.to,'data-from-port':edge.fromPort,'data-to-port':edge.toPort,'data-parcels':edge.members.length,class:'history-edge'}))line.setAttribute(key,value);edgeElements.set(edge,line);wires.append(line);}canvas.append(wires);
for(const n of graph.nodes){
 const terminal=n.id===graph.sink,original=n.node;let detail={...original.details};delete detail.source_lot_btc;delete detail.wallet_addresses;
 if((original.kind==='wallet'||original.kind==='exchange'&&original.stage==='receipt')&&!terminal)detail={record_type:original.kind==='wallet'?'Wallet history for this CGT event':'Exchange holding history for this CGT event',location:original.label,ownership:original.details?.ownership||(report.ownership||[]).find(w=>w.wallet===original.label)?.status||'Not established',first_incoming_utc:n.first_utc,last_outgoing_utc:n.last_utc,incoming_transactions:n.incoming.length,outgoing_transactions:n.outgoing.length};
 Object.assign(detail,{asset_unit:event.asset_unit||'BTC',allocated_btc:n.parcel_btc,allocated_cost_base_aud:n.parcel_cost,acquisition_path_count:n.members.length});
 if(terminal)Object.assign(detail,{[event.asset_unit&&event.asset_unit!=='BTC'?'disposed_asset_quantity':'disposed_btc']:event.btc,proceeds_aud:event.proceeds,cost_base_aud:event.cost,gain_loss_aud:event.gain,holding_bucket:event.bucket});
 if(n.addresses.length)detail.wallet_addresses=n.addresses;
 if(original.kind==='wallet'&&!n.default_address)detail.explorer_status='No verified receiving address is available in these report records.';
 const box=flowNode({...original,details:detail},n,{highlight,clear:clearHighlight});boxElements.set(n,box);box.dataset.graphNode=n.id;box.dataset.parcels=n.members.length;box.style.left=n.x+'px';box.style.top=n.y+'px';box.style.width=n.width+'px';box.style.height=n.height+'px';canvas.append(box);
 if(!n.incoming.length&&!terminal)canvas.append(el('div',{class:'graph-parcel-label',style:'left:'+n.x+'px;top:'+(n.y-22)+'px'},assetAmount(n.parcel_btc,event.asset_unit)+' allocated'));
 if(terminal)canvas.append(el('div',{class:'disposal-caption graph-disposal-caption',style:'left:'+n.x+'px;top:'+(n.y+n.height+12)+'px'},el('strong',{},assetAmount(event.btc,event.asset_unit)),el('span',{},event.proceeds_display+' proceeds'),el('span',{},event.paths.length+' source '+(event.paths.length===1?'parcel':'parcels')+' combined')));
}
scroller.append(canvas);return scroller;
}
function flowNode(node,graphNode,flow){
const kindIcon=node.kind==='exchange'?'exchange':node.kind==='fee'?'fee':node.kind==='external'?'external':'wallet',stage=node.stage==='acquisition'?'ACQUIRED':node.stage==='fee'?'FEE':node.stage==='disposal'?'DISPOSED':node.kind==='wallet'?'WALLET':'RECEIVED',url=(node.kind==='wallet'||node.wallet_identity||node.kind==='exchange'&&node.stage==='receipt')?WallabyHistory.addressURL(graphNode.default_address):null;
const box=el('div',{class:'flow-box '+node.kind+(url?' explorer-box':''),'data-stage':node.stage,tabIndex:0,'aria-label':node.label+' · '+(url?'open first receiving address on Blockstream':'show details')},el('span',{class:'node-kicker'},icon(kindIcon),stage),el('strong',{},node.label),el('span',{class:'node-date'},graphNode.date_label));
const show=(data,side,target,pin=false)=>showTip(node.label,side,data,target,pin);
box.addEventListener('pointerenter',()=>{flow.highlight(graphNode.members);if(!tipPinned)show(node.details,stage,box);});box.addEventListener('pointerleave',delayHideTip);box.addEventListener('pointermove',e=>{if(!e.target.closest('.transaction-dot'))flow.highlight(graphNode.members);if(!tipPinned&&!e.target.closest('.transaction-dot')&&showTip.owner!==box)show(node.details,stage,box);});box.addEventListener('focus',()=>{flow.highlight(graphNode.members);if(!tipPinned)show(node.details,stage,box);});box.addEventListener('blur',delayHideTip);
const activate=()=>url?openExplorer(url):show(node.details,stage,box,true);
box.addEventListener('click',e=>{if(!e.target.closest('.transaction-dot'))activate();});box.addEventListener('keydown',e=>{if(e.target===box&&(e.key==='Enter'||e.key===' ')){e.preventDefault();activate();}});
for(const side of ['incoming','outgoing'])for(const port of graphNode[side]){
 const data={...port.data,asset_unit:node.details?.asset_unit||'BTC'};if(port.records.length>1)data.transaction_records=port.records;
 const txURL=WallabyHistory.txURL(data),dot=el(txURL?'a':'button',{...(txURL?{href:txURL,target:'_blank',rel:'noopener noreferrer'}:{type:'button'}),class:'transaction-dot '+side,style:'top:'+port.offset+'%','data-port-id':port.id,'data-record-id':data.blockchain_txid||data.transaction_id||'','aria-label':node.label+' · '+side+' transaction'+(txURL?' · open on Blockstream':' · show details')});
 const subtitle=side==='incoming'?'INCOMING TRANSACTION':'OUTGOING TRANSACTION';dot.addEventListener('pointerenter',e=>{e.stopPropagation();flow.highlight(port.members);if(!tipPinned)show(data,subtitle,dot);});dot.addEventListener('pointerleave',delayHideTip);dot.addEventListener('focus',()=>{flow.highlight(port.members);if(!tipPinned)show(data,subtitle,dot);});dot.addEventListener('blur',delayHideTip);dot.addEventListener('click',e=>{e.stopPropagation();if(!txURL)show({...data,explorer_status:'No verified blockchain TXID is available. Spreadsheet and statement references are not blockchain TXIDs.'},subtitle,dot,true);});box.append(dot);
}
return box;
}
const fieldLabels={blockchain_txid:'Verified blockchain TXID',blockchain_source:'Blockchain evidence',first_incoming_utc:'First relevant receipt UTC',last_outgoing_utc:'Last relevant outgoing UTC',incoming_transactions:'Incoming transactions',outgoing_transactions:'Outgoing transactions',explorer_status:'Explorer link status',allocated_btc:'BTC allocated to this disposal',balance_mode:'Balance source',watch_checked_utc:'Blockchain checked UTC',recorded_btc:'Last supplied ODS balance',watched_addresses:'Watched addresses',watch_error:'Live lookup issue',confirmed_btc:'Confirmed Bitcoin',unconfirmed_btc:'Unconfirmed Bitcoin',watch_sources:'Blockchain source',quote_available_utc:'Minute quote available by UTC',quote_age_seconds:'Quote age seconds (minimum for minute bars)',btc_value_aud:'Bitcoin value AUD',cash_aud:'Exchange cash AUD',total_value_aud:'Total value AUD',unrealised_gain_aud:'Unrealised profit / loss AUD',last_update_utc:'Last supplied entry UTC',valuation_utc:'Valuation requested UTC',quote_observed_utc:'Price observed UTC',cost_basis_note:'Cost basis coverage',ownership:'Ownership',record_count:'Supplied entries',last_record:'Last transaction / record',acquisition_path_count:'Source parcels combined',record_type:'Transaction',location:'Location',utc:'Date / time UTC',acquired_utc:'Acquired UTC',acquisition_utc:'Acquisition UTC',disposal_utc:'Disposal UTC',acquisition_source:'Acquisition source',acquisition_btc:'Acquired amount',btc:'Recorded BTC amount',principal_btc:'Principal BTC',source_lot_btc:'Allocated parcel BTC',disposed_btc:'Component disposed BTC',cost_base_aud:'Cost base AUD',allocated_cost_base_aud:'Allocated cost AUD',price_aud_per_btc:'AUD per Bitcoin',price_status:'Price basis',proceeds_aud:'Component proceeds AUD',gain_loss_aud:'Component gain / loss',network_fee_btc:'Network fee BTC',network_fee:'Network fee',network_fee_unit:'Fee unit',fee_known:'Fee established',transaction_id:'Transaction / record ID',address:'Address',balance_btc:'Wallet balance BTC',source_file:'Source file',source_page:'PDF page',source_row:'Source record / spreadsheet row',source_type:'Source type',other_asset:'Other unit',other_asset_amount:'Other unit amount',transfer_from:'From',transfer_to:'To',holding_bucket:'Holding period',description:'Description',amount:'Recorded amount',unit:'Unit',balance:'Balance',basis_known:'Cost base established',exchange:'Exchange',onchain_fee_source:'Fee source',valuation_source:'Valuation source',fx_aud_per_unit:'FX AUD per unit',fx_source:'FX source'};
function showTip(title,subtitle,data,target,pin=false){clearTimeout(tipTimer);tipPinned=pin;showTip.owner=target;const tip=$('#tooltip');const close=el('button',{type:'button',class:'close-tooltip','aria-label':'Close transaction details',onclick:()=>hideTip()},'×');const dl=el('dl');
function fields(data,target){const keys=Object.keys(data||{}).filter(k=>!['wallet_addresses','transaction_records','retirement_wallet','vault_summary'].includes(k)&&data[k]!==null&&data[k]!==undefined&&data[k]!=='');keys.sort((a,b)=>(a==='price_aud_per_btc'?-1:b==='price_aud_per_btc'?1:0));for(const key of keys){let value=data[key],content=null;if((key==='transaction_id'||key==='blockchain_txid')&&WallabyHistory.txURL({transaction_id:value}))content=explorerLink(WallabyHistory.txURL({transaction_id:value}),value);else if(key==='address'&&WallabyHistory.addressURL(value))content=explorerLink(WallabyHistory.addressURL(value),value);if(!content){if(typeof value==='boolean')value=value?'Yes':'No';else if(data.asset_unit&&data.asset_unit!=='BTC'&&['allocated_btc','disposed_btc','parcel_btc','source_lot_btc'].includes(key))value=assetAmount(value,data.asset_unit);else if(key==='price_aud_per_btc'||key.endsWith('_aud'))value=cash(value);else if(value!==null&&value!==undefined&&(key.endsWith('_btc')||['btc','disposed_btc'].includes(key)||(['amount','balance'].includes(key)&&data.unit==='BTC')||(key==='network_fee'&&data.network_fee_unit==='BTC')||(key==='other_asset_amount'&&data.other_asset==='BTC')))value=btc(value);else if(key.endsWith('_utc')||key==='utc')value=humanDate(value);else value=displayText(value);content=value;}target.append(el('dt',{},key==='btc'&&data.record_type==='Balance snapshot'?'Current Bitcoin balance':(data.asset_unit&&data.asset_unit!=='BTC'&&['allocated_btc','disposed_btc','parcel_btc','source_lot_btc'].includes(key)?key.replace('_btc',' '+data.asset_unit).replaceAll('_',' '):fieldLabels[key]||key.replaceAll('_',' '))),el('dd',{class:key==='price_aud_per_btc'?'price-emphasis':''},content));}}
if(data.balance_summary){
 const gain=data.gain_aud,known=gain!==null&&gain!==undefined;
 dl.append(el('dt',{},'Total unrealised profit / loss (AUD)'),el('dd',{class:'price-emphasis '+(known?(Number(gain)<0?'balance-loss':'balance-profit'):'')},known?cash(gain):'Unavailable'));
 if(data.multisig?.length){dl.append(el('dt',{},'Multi-signature'),el('dd',{},data.multisig.map(p=>el('div',{},p.required+' of '+p.total+' signatures required',p.visible!==undefined?el('div',{},p.visible+' of '+p.total+' signing keys visible'):null))));dl.append(el('dt',{},'Signing availability'),el('dd',{},'Distinct matching private-key-enabled accounts reported by connected Agents. Local unlocking and authorisation may still be required.'));}
 if(data.signers?.length)dl.append(el('dt',{},'Signers'),el('dd',{},...data.signers.map(r=>el('div',{},r.name+' · '+(r.storage==='disc'?'Disc backup':'Node wallet')+' · '+(r.visible?'Visible':'Not currently visible')))));
 for(const key of ['Owner','SMSF'])dl.append(el('dt',{},key),el('dd',{},data[key]));
 dl.append(el('dt',{},'Bitcoin held'),el('dd',{},data.balance_btc!==null&&data.balance_btc!==undefined?btc(data.balance_btc):'Unavailable'),el('dt',{},'Total acquisition cost'),el('dd',{},data.purchase_aud!==null&&data.purchase_aud!==undefined?cash(data.purchase_aud):'Unavailable'),el('dt',{},'Average acquisition cost (AUD/BTC)'),el('dd',{},data.average_purchase_aud!==null&&data.average_purchase_aud!==undefined?cash(data.average_purchase_aud):'Unavailable'),el('dt',{},'Sources'),el('dd',{class:'balance-sources'},data.Sources.length?data.Sources.map(source=>el('div',{},source)).concat(data.balance_evidence_note?[el('small',{},data.balance_evidence_note)]:[]):'Not established'));
}else fields(data,dl);
if(data.transaction_records?.length){const records=el('div',{class:'transaction-records'});data.transaction_records.forEach((r,i)=>{const values=el('dl');fields(r,values);records.append(el('h4',{},'Transaction record '+(i+1)),values);});dl.append(el('dt',{},'Original records'),el('dd',{},records));}
if(data.wallet_addresses?.length)dl.append(el('dt',{},'Identified wallet addresses'),el('dd',{class:'wallet-address-links'},data.wallet_addresses.filter(a=>WallabyHistory.addressURL(a)).map(a=>explorerLink(WallabyHistory.addressURL(a),a))));
const heading=el('div',{class:'tooltip-head'},el('div',{},el('h3',{},title),subtitle?el('p',{class:'tooltip-subtitle'},subtitle):null),data.balance_summary||data.vault_summary?null:close);
const foot=el('p',{class:'tooltip-foot'},(data.record_type==='Balance snapshot'?'This saved snapshot combines supplied descriptor blockchain balances and live checks of corroborated ODS addresses. An unavailable cost basis is not a zero gain or loss. ':'Original transaction figures may exceed the parcel allocated to this CGT component. ')+(pin?'Select × or press Escape to close.':'Click a linked dot to open its transaction in a new tab. Hover for details; Escape closes this panel.'));
tip.replaceChildren(...((data.balance_summary||data.vault_summary)?[heading,dl]:[heading,dl,foot]));if(data.retirement_wallet&&!window.WallabyDesktop)tip.append(retirementControl(data.retirement_wallet));tip.hidden=false;const rect=target.getBoundingClientRect();const width=tip.offsetWidth,height=tip.offsetHeight;let left=Math.min(Math.max(12,rect.left+rect.width/2-width/2),innerWidth-width-12),top=rect.bottom+12;if(top+height>innerHeight-12){if(rect.top-height-12>=12)top=rect.top-height-12;else if(rect.right+width+24<innerWidth){left=rect.right+12;top=Math.max(12,Math.min(rect.top,innerHeight-height-12));}else if(rect.left-width-12>=12){left=rect.left-width-12;top=Math.max(12,Math.min(rect.top,innerHeight-height-12));}else top=12;}tip.style.left=left+'px';tip.style.top=top+'px';}
function hideTip(){clearTimeout(tipTimer);tipPinned=false;showTip.owner=null;for(const canvas of document.querySelectorAll('.has-active-flow')){canvas.classList.remove('has-active-flow');for(const n of canvas.querySelectorAll('.flow-active'))n.classList.remove('flow-active');}$('#tooltip').hidden=true;}
if(window.WallabyIconHelp)window.WallabyIconHelp.onShow=hideTip;
function delayHideTip(){if(!tipPinned){clearTimeout(tipTimer);tipTimer=setTimeout(()=>{if(!tipPinned)$('#tooltip').hidden=true;},160);}}
$('#tooltip').addEventListener('pointerenter',()=>clearTimeout(tipTimer));$('#tooltip').addEventListener('pointerleave',delayHideTip);document.addEventListener('keydown',e=>{if(e.key==='Escape')hideTip();});document.addEventListener('pointerdown',e=>{if(tipPinned&&!e.target.closest('#tooltip,.flow-box,.balance-card'))hideTip();});window.addEventListener('resize',()=>hideTip());
async function saveReport(){if(!report)return;if(window.WallabyDesktop){await WallabyDesktop.saveReport(report);return;}try{let blob;if(offline){initial.textContent=JSON.stringify(report).replace(/</g,'\u003c').replace(/>/g,'\u003e').replace(/&/g,'\u0026');blob=new Blob(['<!doctype html>\n'+document.documentElement.outerHTML],{type:'text/html'});}else blob=await(await api('/api/export'+(report.selected_year!==undefined?'?year='+encodeURIComponent(report.selected_year):''))).blob();const link=el('a',{href:URL.createObjectURL(blob),download:'Wallaby_Wallet_'+report.financial_year+'.html'});link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);toast('Your HTML report is ready to save.');}catch(e){toast(e.message);}}
async function poll(){if(applicationClosed||pollBusy||offline||!token||!family.user||status==='uploading')return;void refreshBitarooSync();pollBusy=true;const epoch=jobEpoch;try{const data=await(await api('/api/state?after='+lastSequence)).json();if(epoch!==jobEpoch)return;const oldStatus=status,oldPending=pending?.sequence,oldStage=stage,oldStageLabel=stageLabel,hadReport=!!report;const namesChanged=family.ownership_context&&data.ownership_context&&family.ownership_context!==data.ownership_context;const nextDiscovery=data.discovery_activity||{active:false,phase:'',lines:[]},nextFee=data.fee_activity||{active:false,phase:'',lines:[]};const discoveryChanged=JSON.stringify(discoveryActivity)!==JSON.stringify(nextDiscovery);const feeChanged=JSON.stringify(feeActivity)!==JSON.stringify(nextFee),previousFeeActive=!!feeActivity.active;discoveryActivity=nextDiscovery;if((data.discovery_revision!==family.discovery_revision||route()==='addresses'&&data.address_revision!==family.address_revision)&&!family.loading)queueMicrotask(()=>loadFamily(true));feeActivity=nextFee;const previousActivity=activityStarted,previousBusy=serverBusy;serverBusy=!!data.process_active;activityStarted=activityStarted||!!data.activity_started;const reportChanged=family.report_generation!==data.report_generation;if(reportChanged)report=null;family.report_generation=data.report_generation;const nodeReadyChanged=family.node_ready!==!!data.node_ready;family.node_ready=!!data.node_ready;if(!family.node_ready&&['builder','walletbuilder'].includes(route())&&!(route()==='walletbuilder'&&walletCreationActive()||route()==='builder'&&family.builders?.wallet?.workspace?.renewal)){await WallabyWorkspace.active?.flush?.().catch(e=>toast(e.message));go('clients');toast('The node is unavailable. Your build is saved; reconnect a synchronised node to continue.');}const accessChanged=bitarooObserve(data.bitaroo_activity)||!!family.ownership_available!==!!data.ownership_available||!!family.saved_data!==!!data.saved_data||discoveryChanged||nodeReadyChanged||previousFeeActive!==!!feeActivity.active||route()==='activity'&&feeChanged||previousBusy!==serverBusy||oldStatus!==data.status||reportChanged||previousActivity!==activityStarted||!!family.ownership_ready!==!!data.ownership_ready||!!family.report_ready!==!!data.report_ready||!!family.templates_ready!==!!data.templates_ready||family.ownership_context!==data.ownership_context;family.ownership_available=!!data.ownership_available;family.balances_available=!!data.balances_available;family.saved_data=!!data.saved_data;family.templates_ready=!!data.templates_ready;family.ownership_ready=!!data.ownership_ready;family.ownership_assignments_ready=!!data.ownership_assignments_ready;family.builder_history_refreshing=!!data.builder_history_refreshing;family.report_ready=!!data.report_ready;family.ownership_context=data.ownership_context;family.ownership_completed_utc=data.ownership_completed_utc;family.bitaroo_as_of_date=data.bitaroo_as_of_date;if(family.balances_ready!==!!data.balances_ready){family.balances_ready=!!data.balances_ready;queueMicrotask(()=>loadFamily(true));}if(family.descriptor_history_ready!==data.descriptor_history_ready&&!family.loading)queueMicrotask(()=>loadFamily(true));family.descriptors_ready=!!data.descriptors_ready;if(!data.report_ready&&!(backgroundJob()&&family.ownership_available&&jobActive()))report=null;
if(family.loaded&&family.user&&(!data.user||data.user.id!==family.user.id)){family.user=null;report=null;await loadFamily();return;}
if(data.user&&family.user){family.user=data.user;settings.taxpayer=data.user.name;}
for(const event of data.events){lastSequence=Math.max(lastSequence,event.sequence);if(event.type==='log')appendLog(event.text);else if(event.type==='stage'){stage=event.stage;stageLabel=event.label||'';}else if(event.type==='error')appendLog(event.message);}
status=data.status;pending=data.pending;jobMode=data.mode||'cgt';if(followJob&&route()==='activity'&&((pending&&oldPending!==pending.sequence)||(jobActive()&&oldStatus==='idle'))){if(pending){toast('Your input is needed. Answer the question on Terminal Activity.');requestAnimationFrame(()=>{$('.prompt-card')?.scrollIntoView({block:'center'});$('.prompt-card button,.prompt-card input')?.focus({preventScroll:true});});}}if(data.report_ready&&!report)report=await(await api('/api/report')).json();if(namesChanged)await loadFamily(true);
if(['error','cancelled'].includes(status)&&!jobLoaded){family.error=data.last_job_error?.message||(status==='cancelled'?'Loading cancelled.':logs.at(-1)||'Loading stopped. Review Administration → Logs.');followJob=false;jobLoaded=true;renderLive();}
if(data.job_ready&&!jobLoaded&&['descriptors','inventory','balances'].includes(jobMode)){jobLoaded=true;await loadFamily(true);followJob=false;renderLive();}
else if(data.job_ready&&!jobLoaded&&jobMode==='cgt'){jobLoaded=true;if(followJob&&route()==='activity'){go('totals');toast('All family financial years are ready. Use the arrows to explore your financial years.');}followJob=false;render();}
else if(accessChanged||(hadReport&&!report)||(!hadReport&&report&&route()!=='setup')||(route()==='activity'&&(oldStatus!==status||oldPending!==pending?.sequence||oldStage!==stage||oldStageLabel!==stageLabel)))renderLive();else updateHeader();
}catch(e){if(status!=='idle')toast('Connection to the wallet server was interrupted. Keep the server running.');}finally{pollBusy=false;}}
let valuationBusy=false;async function refreshWalletValuation(){if(offline||route()!=='balances'||!family.user||valuationBusy)return;const user=family.user.id;valuationBusy=true;try{const data=await(await api('/api/wallets/valuation')).json();if(user===family.user?.id&&data.balance_report){const changed=JSON.stringify(family.balance_report)!==JSON.stringify(data.balance_report);family.balance_report=data.balance_report;if(changed&&route()==='balances')renderLive();}}catch{}finally{valuationBusy=false;}}
setInterval(refreshWalletValuation,120000);
let walletSignersBusy=false;
async function pollWalletSigners(){if(offline||!['balances','ownership','builder','walletbuilder','salary'].includes(route())||!family.user||walletSignersBusy)return;const user=family.user.id,session=token;walletSignersBusy=true;try{const current=await(await api('/api/family')).json();if(family.user?.id!==user||token!==session)return;if(route()==='builder'&&current.balance_report?.balances?.wallets)currentPrivateBuilder()?.refreshBalances(current.balance_report);for(const item of family.inventory||[]){if(current.wallet_traits?.[item.source]!==undefined&&(item.watch_only!==current.wallet_traits[item.source]||!!item.disc_only!==!!current.wallet_disc_traits?.[item.source])){item.watch_only=current.wallet_traits[item.source];item.disc_only=!!current.wallet_disc_traits?.[item.source];const row=document.querySelector('.ownership-table tr[data-descriptor-id="'+item.source+'"]'),markers=row?.querySelector('.ownership-icons');if(markers)markers.replaceChildren(...resourceIcons({...item,smsf:row.querySelector('input[type=checkbox]')?.checked}).children);}}for(const w of family.descriptors?.wallets||[]){if(current.wallet_traits?.[w.id]!==undefined)w.watch_only=current.wallet_traits[w.id];}for(const wallet of family.balance_report?.balances?.wallets||[]){if(!wallet.descriptor_id)continue;const fresh=current.balance_report?.balances?.wallets?.find(w=>w.descriptor_id===wallet.descriptor_id);if(fresh&&['has_vault','watch_only','disc_only','has_disc','multisig','signers','archive_sources'].some(key=>JSON.stringify(fresh[key]??null)!==JSON.stringify(wallet[key]??null))){wallet.has_vault=!!fresh.has_vault;wallet.watch_only=fresh.watch_only;wallet.disc_only=!!fresh.disc_only;wallet.has_disc=!!fresh.has_disc;wallet.multisig=fresh.multisig||[];wallet.signers=fresh.signers||[];wallet.archive_sources=fresh.archive_sources||[];const n=document.querySelector('.balance-card[data-descriptor-id="'+wallet.descriptor_id+'"] .ownership-icons');if(n)n.replaceWith(resourceIcons({...wallet,kind:wallet.kind==='exchange'?'exchange':'descriptor'}));}}WallabyArchives.refresh?.();}catch{}finally{walletSignersBusy=false;}}
setInterval(pollWalletSigners,15000);
function enterView(name){if(name===lastView)return;clearTimeout(feeRefreshTimer);lastView=name;if(name==='addresses'){window.WallabyAddressHistory?.begin?.();if(!offline)queueMicrotask(()=>loadFamily(true));}if(name==='fees'&&!offline&&feeState.tried)queueMicrotask(refreshFees);if(name==='clients'&&!offline)queueMicrotask(pollClients);if(name==='balances'&&!offline){queueMicrotask(pollWalletSigners);queueMicrotask(refreshWalletValuation);}if(name==='vaults'&&!offline)WallabyVaults.enter({known:family.known_vaults,api,refresh:renderLive,active:()=>route()==='vaults'});}

function workspaceConnectionView(){return el('section',{},hero('BROWSER WORKSPACE',authError?'Unable to open your workspace.':'Opening your workspace…',authError||'Your browser is connecting through SSH. You can then log in to your saved user.'),authError?el('div',{class:'card access-card'},button('Retry connection','primary',()=>{authError='';ensureSession().catch(()=>{});render();},'refresh')):null);}
function render(){
 syncMempoolScope();
 if(route()==='fees'&&mempoolGuest()){
  if(applicationClosed)return;
  updateHeader();hideTip();
  document.body.classList.remove('profile-gate');
  if(!updateMempoolLive())$('#main').replaceChildren(feesView());
  enterView('fees');
  if(!feeState.tried&&mempoolGuest()!=='unavailable')queueMicrotask(refreshFees);
  scheduleScrollDock();return;
 }
 if(window.WallabyDesktop?.render(route(),family))return;queueMicrotask(repositionNavigationHint);hideTip();if(applicationClosed)return;updateHeader();let name=route();if(!offline&&jobBlocks(name)){history.replaceState(null,'','#/activity');name='activity';updateHeader();}document.body.classList.remove('profile-gate');
if(!offline&&!family.loaded){if(!family.loading)queueMicrotask(loadFamily);$('#main').replaceChildren(el('div',{class:'family-loading'},'Opening your family wallet server…'));return;}
if(!offline&&!family.user){lastView='admin';if(name!=='admin'){history.replaceState(null,'','#/admin');updateHeader();}$('#main').replaceChildren(administrationView());scheduleScrollDock();return;}
if(offline&&['builder','templates','notifications','admin','vaults','clients'].includes(name)){$('#main').replaceChildren(note('Open the live wallet server to use this feature.'));return;}
if(!offline&&name==='ownership'&&!family.descriptors_ready&&!family.ownership_available){$('#main').replaceChildren(el('section',{},hero('AUTOMATIC WALLET DISCOVERY','Waiting for node wallets.','Connect a synchronised node. Wallaby checks its public wallets automatically while other work is idle.'),button('Open Clients','primary',()=>go('clients'))));scheduleScrollDock();return;}
if(!offline&&family.builders?.wallet?.workspace?.renewal&&!['walletbuilder','builder','balances','addresses','admin','clients','notifications','activity'].includes(name)){history.replaceState(null,'','#/walletbuilder');render();return;}
if(!offline&&name==='activity'&&!terminalActive()){history.replaceState(null,'',family.ownership_available?'#/balances':'#/ownership');render();return;}
if(name==='builder'&&currentPrivateBuilder()?.reviewId){
 const builder=currentPrivateBuilder();
 if(!builder.root?.isConnected){
  enterView(name);
  $('#main').replaceChildren(transactionBuilderView());
  scheduleScrollDock();
 }
 return;
}
if(!offline&&['addresses','templates','builder','setup','totals','history','balances','vaults','salary'].includes(name)&&!family.ownership_available&&!(['balances','salary','builder','templates','setup'].includes(name)&&!family.ownership_assignment_required)&&!(name==='builder'&&family.ownership_assignments_ready)){$('#main').replaceChildren(ownershipNeededView());scheduleScrollDock();return;}
if(!offline&&['totals','history'].includes(name)&&!report){$('#main').replaceChildren(cgtNeededView());scheduleScrollDock();return;}
if(!offline&&name==='builder'&&!family.templates_ready){$('#main').replaceChildren(ownershipNeededView());return;}
if(name==='fees'){
 const updated=updateMempoolLive();
 enterView(name);
 if(!updated)$('#main').replaceChildren(feesView());
 if(blockState.broadcast?.lookupPending)queueMicrotask(runBroadcastLookup);
 if(!offline&&!feeState.tried){
  queueMicrotask(refreshFees);
  queueMicrotask(restoreMempoolTracking);
 }
 scheduleScrollDock();return;
}
if(!offline&&name==='templates'&&!family.templates_ready){$('#main').replaceChildren(ownershipNeededView());return;}
if(!offline&&['walletbuilder','builder','templates'].includes(name)&&!family.node_ready&&!(name==='walletbuilder'&&walletCreationActive()||name==='builder'&&family.builders?.wallet?.workspace?.renewal)){$('#main').replaceChildren(el('section',{},hero('BITCOIN NODE REQUIRED','Connect a synchronised node.',lockReason(name)),button('Open Clients','primary',()=>go('clients'))));scheduleScrollDock();return;}
if(name==='builder'&&currentPrivateBuilder()?.root?.isConnected)return;
enterView(name);
if(name==='clients'&&$('#clients-inventory')){paintClients($('#clients-inventory'));return;}
$('#main').replaceChildren(name==='admin'?administrationView():name==='salary'?WallabySalary.view({el,button,icon,btc,cash,api,toast,user:family.user,session:()=>token,addressBook:()=>family.address_book?.entries||[]}):name==='walletbuilder'?walletBuilderView():name==='clients'?clientsView():name==='vaults'?vaultsView():name==='notifications'?WallabyBuilder.notificationsView({el,button,notifications:noticeData.notifications,ownership:()=>go('ownership'),navigate:go,remove:deleteNotice}):name==='builder'?transactionBuilderView():name==='ownership'?ownershipView():name==='addresses'?addressBookView():name==='fees'?feesView():name==='setup'?setupView():name==='activity'?activityView():name==='totals'?totalsView():name==='balances'?balancesView():historyView());if(!offline&&family.saved_data&&['addresses','totals','history','setup','salary'].includes(name))$('#main').prepend(note('Showing saved verified data. Live node information is checked in the background.'));if(name==='history')renderEventList();else scheduleScrollDock();settleNavigation();if(name==='activity'){const log=$('#console-log');if(log)log.scrollTop=log.scrollHeight;}}
$('#run-banner').addEventListener('click',()=>go('activity'));$('#current-profile').addEventListener('click',()=>go('admin'));for(const placeholder of document.querySelectorAll('[data-icon]'))placeholder.append(icon(placeholder.dataset.icon));for(const item of document.querySelectorAll('[data-route]')){navigationControl(item,item.dataset.route);item.addEventListener('click',()=>go(item.dataset.route));}$('#download-report').addEventListener('click',saveReport);window.addEventListener('scroll',repositionNavigationHint,true);window.addEventListener('resize',()=>{repositionNavigationHint();sidebarPage=null;revealActiveNavigation();});if(typeof ResizeObserver!=='undefined')new ResizeObserver(()=>{sidebarPage=null;revealActiveNavigation();}).observe($('#navigation'));document.addEventListener('keydown',e=>{if(e.key==='Escape')hideNavigationHint();});window.addEventListener('hashchange',event=>{if(event.oldURL?.endsWith('#/builder')&&route()!=='builder'&&currentPrivateBuilder()?.dirty?.()&&!builderNavigationConfirmed){
 const target=route();history.replaceState(null,'','#/builder');confirmBuilderDiscard(()=>go(target,true));return;
 }builderNavigationConfirmed=false;render();queueMicrotask(pollNotices);if(navigationTarget?.page===route()&&performance.now()<navigationTarget.until)settleNavigation();else window.scrollTo(0,0);});
queueMicrotask(pollNotices);setInterval(updateOwnershipWarning,60000);document.addEventListener('visibilitychange',updateOwnershipWarning);
document.addEventListener('visibilitychange',()=>{if(route()==='fees'&&!document.hidden)refreshFees();});
if(window.WallabyDesktop)WallabyDesktop.init({el,button,icon,btc,cash,api,post,toast,go,render,updateHeader,loadFamily,login:id=>familyAction('/api/login',{user_id:id},'home'),signOut:()=>familyAction('/api/logout',{},'admin'),getFamily:()=>family,sessionIdentity:()=>token,resetServerWorkspace,invalidateTransactionReview:()=>{privateDraftSession=null;resetMempoolTracking();},setNodeReadiness:ready=>{family.node_ready=ready;},getReport:()=>report,hideTip,getNotices:()=>noticeData,getNoticeStatus:()=>({loaded:noticeUser!==null&&noticeUser===family.user?.id,error:noticeError}),retirementControl,templateVault,logout:()=>familyAction('/api/logout',{},'admin'),refresh:renderLive,resourceIcons,humanDate,setReport:value=>{report=value;},cachedView:name=>{updateHeader();$('#main').replaceChildren(name==='totals'?totalsView():historyView());if(name==='history')renderEventList();}});
if(offline&&!location.hash.startsWith('#/'))history.replaceState(null,'','#/totals');render();
})();
