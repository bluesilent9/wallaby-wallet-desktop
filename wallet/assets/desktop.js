/* Desktop orchestration. Remote values are rendered as text, never HTML/code. */
window.WallabyDesktop=(()=>{'use strict';
const addressHues=new Map();
let pollAgain=false,serverTogglePending=null;
let c,state={core:false,server:false,logged_in:false},cache=null,localWallets=[],operationCounts={},operationNotices=[],seen=new Set(),polling=false,frame=null,signature='',nextConnectionAttempt=0,nextCapabilityCheck=0;
const operationPages={authorise:'Authorise',burn:'Disc Operations',message:'Sign Message',synchronisation:'Synchronisation'};
const $=s=>document.querySelector(s);
async function local(path,body){const response=await fetch('/desktop/api/'+path,{method:body===undefined?'GET':'POST',headers:body===undefined?{}:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)}),value=await response.json();if(!response.ok)throw Error(value.error||'Local operation failed.');return value;}
async function action(name,data={}){return local('local',{action:name,data});}
function lock(name,family,report){
 if(name==='connectivity'||name==='admin')return '';
 const server=state.server&&!!family.user,serverNode=state.serverNode??family.node_ready;
 const builderReady=state.serverNodeReady??family.node_ready;
 if(!state.core&&!state.server&&!(name==='fees'&&!family.user&&state.settings?.server_enabled)&&!(['history','totals'].includes(name)&&cache))return 'Connect Bitcoin Core or the Wallaby Dashboard in Connections.';
 if(operationPages[name])return state.core?'':'Connect Bitcoin Core directly in Connections.';
 if(['history','totals'].includes(name))return report||cache?'':'Run a CGT report first; the latest completed report is stored on this client.';
 if(['balances','addresses'].includes(name))return state.core||server?'':'Log in to the Wallaby Dashboard, or connect Bitcoin Core directly.';
 if(name==='fees')return state.core||server&&serverNode||!family.user&&state.settings?.server_enabled?'':'Connect Bitcoin Core directly, or log in to a server with a connected node.';
 if(['ownership','builder','walletbuilder','setup','salary','vaults'].includes(name)&&(!server||!serverNode))return 'Log in to a Wallaby Dashboard with a connected node.';
 if(['builder','walletbuilder','setup','salary','vaults'].includes(name)&&!builderReady)return 'Wait for Wallaby Dashboard to verify a synchronised Bitcoin Core node.';
 if(name==='notifications'&&(state.core||server))return '';
 if(!server)return 'Log in to the Wallaby Dashboard first.';
 if(['ownership','builder','walletbuilder','setup'].includes(name)&&serverNode)return '';
 if(name==='notifications')return '';
 return null;
}
function error(e){c.toast(e.message||String(e));}
function guarded(fn){return async()=>{try{await fn();}catch(e){error(e);}};}
function page(title,...children){return c.el('section',{class:'desktop-page'},c.el('p',{class:'eyebrow'},'WALLABY WALLET DESKTOP'),c.el('h1',{},title),...children);}
function field(label,value,type='text'){const input=c.el('input',{type,value:value??'',autocomplete:'off'});return {input,node:c.el('label',{},label,input)};}
function replace(content,name){c.updateHeader();$('#page-name').textContent=name;$('#main').replaceChildren(content);}
function connectionCard(id,title,detail,colour,open,toggle){
 const card=c.el('article',{class:'connection-card connection-'+colour,'data-connection':id,tabindex:open?0:null,role:'group','aria-label':title},c.el('div',{class:'connection-card-symbol','aria-hidden':'true'},c.icon(id==='core'?'node':id==='server'?'server':'laptop')),c.el('h2',{},title),c.el('p',{class:'connection-state',role:'status'},detail));
 if(toggle){const button=c.el('button',{class:'connection-toggle',type:'button',role:'switch','aria-checked':String(toggle.on),'aria-label':title+' connection'},c.el('span',{'aria-hidden':'true'}));button.disabled=!!toggle.pending;button.onclick=e=>{e.stopPropagation();void guarded(async()=>{button.disabled=true;try{await toggle.change(!toggle.on);}finally{button.disabled=false;}})();};card.append(button);}
 card.onclick=e=>{if(!e.target.closest('button'))open?.(card);};card.onkeydown=e=>{if(e.target===card&&['Enter',' '].includes(e.key)){e.preventDefault();open?.(card);}};return card;
}
function connectionDialog(title,...children){
 const dialog=c.el('dialog',{class:'wallaby-dialog connection-dialog','aria-label':title},c.el('h2',{},title),...children);
 let saving=false,save=null,closed=false;
 const close=()=>{if(closed)return;closed=true;dialog.close();dialog.remove();};
 const dismiss=async()=>{
  if(saving||closed)return;
  saving=true;
  try{if(save)await save();close();}
  catch(e){feedback.textContent=e.message;feedback.hidden=false;}
  finally{saving=false;}
 };
 const feedback=c.el('p',{class:'error-banner',role:'alert',hidden:true});dialog.append(feedback);
 dialog.addEventListener('cancel',e=>{e.preventDefault();if(!saving)close();});
 dialog.addEventListener('click',e=>{
  if(e.target!==dialog)return;
  const rect=dialog.getBoundingClientRect();
  if(e.clientX<rect.left||e.clientX>=rect.right||e.clientY<rect.top||e.clientY>=rect.bottom)void dismiss();
 });
 document.body.append(dialog);dialog.showModal();
 return {dialog,close,saveOnDismiss:fn=>{save=fn;}};
}
function coreOptions(){
 const settings=state.settings||{},core=settings.core_settings||{},config=settings.config||{};
 const executable=field('Bitcoin Core executable',core.executable),datadir=field('Existing Bitcoin Core data directory',core.datadir),cookie=field('RPC cookie file (blank for automatic discovery)',config.cookie),port=field('RPC port',config.rpc_port||8332,'number');
 const entries=()=>({executable:executable.input.value,datadir:datadir.input.value,cookie:cookie.input.value,rpc_port:Number(port.input.value)});
 const original=JSON.stringify(entries());
 const box=connectionDialog('Bitcoin Core settings',c.el('div',{class:'form-grid'},executable.node,datadir.node,cookie.node,port.node));
 box.saveOnDismiss(async()=>{const values=entries();if(JSON.stringify(values)!==original||!settings.core_service?.installed){await local('core.settings',values);void poll(true);}});
}
function nodeRegistrationStatus(){
 const settings=state.settings;
 if(!settings?.server_enabled)return 'Connect to Wallaby Dashboard to register this laptop’s node.';
 if(!settings.core_enabled)return 'Start Bitcoin Core to register this laptop’s node automatically.';
 if(!settings.config?.enabled?.node)return 'Local node registration is waiting to start.';
 const node=settings.status?.node;
 if(node?.color==='green')return 'This laptop’s node is registered with Wallaby Dashboard.';
 return node?.message&&node.message!=='Off'?node.message:'Registering this laptop’s node with Wallaby Dashboard…';
}
function serverOptions(){
 const config=state.settings?.config||{},host=field('Wallaby Dashboard hostname',config.hostname),user=field('Server SSH username',config.ssh_user),port=field('SSH port',config.ssh_port||22,'number'),key=field('SSH private-key path (optional)',config.identity_file);
 const entries=()=>({hostname:host.input.value,ssh_user:user.input.value,ssh_port:Number(port.input.value),identity_file:key.input.value});
 let original=JSON.stringify(entries());
 const dashboard=state.settings?.status?.dashboard;
 const problem=dashboard?.color==='red'&&dashboard.code?dashboard.message:null;
 const box=connectionDialog('Wallaby Dashboard',c.el('div',{class:'form-grid'},host.node,user.node,port.node,key.node),c.el('p',{role:'status'},problem||nodeRegistrationStatus()));
 box.saveOnDismiss(async()=>{
  const values=entries(),encoded=JSON.stringify(values);
  if(encoded!==original){await local('settings.save',values);original=encoded;autoAttempted=null;}
  void poll(true);
 });
}
let chainDetails=null;
function paintChainDetails(){
 if(!chainDetails?.isConnected)return;
 const chain=state.chain;
 if(!chain){chainDetails.replaceChildren(c.el('p',{},state.core_error||'Bitcoin Core RPC is unavailable.'));return;}
 const remaining=chain.remaining??Math.max(0,chain.headers-chain.blocks);
 const tip=chain.time?new Date(chain.time*1000).toLocaleString():'Unavailable';
 const stage=!chain.updating?'Up to date':remaining>0?'Downloading and verifying blocks':'Synchronising headers · waiting for newer blocks';
 const eta=chain.eta_seconds==null?'Estimating…':new Intl.RelativeTimeFormat(undefined,{numeric:'always'}).format(Math.max(1,Math.ceil(chain.eta_seconds/60)),'minute');
 chainDetails.replaceChildren(c.el('p',{role:'status'},stage),
  c.el('dl',{class:'chain-details'},c.el('dt',{},'Latest block date'),c.el('dd',{},tip),
   c.el('dt',{},'Block height'),c.el('dd',{},Number(chain.blocks).toLocaleString()),
   c.el('dt',{},'Blocks remaining'),c.el('dd',{},chain.updating&&!remaining?'Waiting for headers':Number(remaining).toLocaleString()),
   c.el('dt',{},'Estimated completion'),c.el('dd',{},chain.updating?eta:'Complete')));
}
let corePanel=null,historyData=null;
function observeCorePanel(){
 if(!corePanel)return;
 const chain=state.chain;
 if(!state.core||state.core_error||!chain||!Number.isInteger(chain.remaining)){
  corePanel.catchupHeight=null;
  return;
 }
 if(chain.updating&&chain.remaining>=2){
  corePanel.catchupHeight??=chain.blocks;
 }else if(!chain.updating&&chain.remaining===0&&corePanel.catchupHeight!==null&&chain.blocks>corePanel.catchupHeight){
  closeCorePanel(true);
 }
}
function paintHistory(){
 if(!corePanel?.history.isConnected)return;
 const {history}=corePanel, recovery=historyData?.recovery;
 const stamp=JSON.stringify([recovery,historyData?.clone_running]);
 if(stamp===corePanel.historyStamp)return;
 corePanel.historyStamp=stamp;
 const title=c.el('h3',{},'Local History');
 if(!recovery){history.replaceChildren(title,c.el('p',{role:'status'},'Checking local history…'));return;}
 const statuses=['Synchronised','Requires Rescan','Requires Blockchain Download','Paused for trusted clone'];
 if(recovery.status&&!statuses.includes(recovery.status))statuses.push(recovery.status);
 const badges=c.el('ul',{class:'history-statuses'},...statuses.map(name=>c.el('li',{
  class:name===recovery.status?'history-active':'',
  'aria-current':name===recovery.status?'true':null,
 },name)));
 const recover=c.button('Recover node history','small outline',guarded(async()=>{
  recover.disabled=true;
  try{
   const plan=await local('history.plan',{});
   closeCorePanel();
   const review=connectionDialog('Recover this node’s history',c.el('p',{},plan.message),
    c.el('p',{},plan.pruning?.pruned?'Pruning stays enabled at your existing setting and storage limit.':'This node’s existing pruning setting remains unchanged.'),
    c.el('p',{},'Only your local approval can start this recovery.'));
   review.dialog.append(c.el('div',{class:'family-actions'},c.button('Cancel','outline',review.close),
    c.button('Authorise','primary',guarded(async()=>{await local('history.start',{id:plan.id});review.close();void poll(true);}))));
  }finally{recover.disabled=false;}
 }),'refresh');
 recover.disabled=!!(historyData.clone_running||!recovery.can_refresh||recovery.running||recovery.status==='Synchronised');
 history.replaceChildren(...[title,badges,c.el('p',{role:'status'},recovery.message),
  recovery.blocks===undefined?null:c.el('p',{},'Blocks: '+Number(recovery.blocks).toLocaleString()+' / '+Number(recovery.headers).toLocaleString()),
  recovery.job?.message?c.el('p',{},recovery.job.message):null,
  c.el('p',{class:'subtle'},'To switch pending or running Extinct recovery to a trusted clone, use Blockchain in Synchronisation. Pending jobs stay in place until the source history is verified.'),
  recover].filter(Boolean));
}
function closeCorePanel(restoreFocus=false){
 if(!corePanel)return;
 const {close,trigger}=corePanel;
 corePanel=null;chainDetails=null;
 trigger.setAttribute('aria-expanded','false');
 $('[data-connection=core]')?.setAttribute('aria-expanded','false');
 close();
 if(restoreFocus)(trigger.isConnected?trigger:$('[data-connection=core]'))?.focus();
}
function coreProgress(trigger){
 if(corePanel)return;
 chainDetails=c.el('div',{class:'chain-detail-block'});
 const history=c.el('section',{class:'core-local-history','aria-label':'Local History'});
 const {dialog,close}=connectionDialog('Bitcoin Core',chainDetails,history);
 dialog.id='core-history-panel';
 dialog.classList.add('core-history-panel');
 corePanel={panel:dialog,trigger,history,close,catchupHeight:null};
 trigger.setAttribute('aria-expanded','true');
 dialog.addEventListener('close',()=>{if(corePanel?.panel===dialog)closeCorePanel(true);},{once:true});
 observeCorePanel();paintChainDetails();paintHistory();
}
function labelCorePanel(card){
 card.setAttribute('aria-haspopup','dialog');
 card.setAttribute('aria-controls','core-history-panel');
 card.setAttribute('aria-expanded',corePanel?'true':'false');
}
async function setConnection(kind,on){
 if(kind==='server'){
  serverTogglePending=on;
  if(location.hash==='#/connectivity')c.render();
 }
 try{
  await local(kind==='core'?'core.connect':'server.tunnel',on);
  if(kind==='server'&&!on)c.resetServerWorkspace();
 }
 catch(e){if(on&&kind==='server')serverOptions();throw e;}
 finally{
  if(kind==='server')autoAttempted=null;
  nextConnectionAttempt=0;
  await poll(true);
  if(kind==='server'){
   serverTogglePending=null;
   if(location.hash==='#/connectivity')c.render();
  }
 }
}
let shutdownView=null;
function beginShutdownView(){
 if(shutdownView)return;
 shutdownView={};
 history.replaceState(null,'','#/connectivity');
 c.render();
}
function shutdownProgress(update){
 if(!shutdownView)return;
 Object.assign(shutdownView,update);
 for(const kind of ['server','core']){
  const phase=shutdownView[kind],card=$('[data-connection='+kind+']');
  if(!phase||!card)continue;
  card.querySelector('[role=switch]')?.setAttribute('aria-checked','false');
  if(phase==='off')card.className='connection-card connection-off';
  if(phase==='error')card.className='connection-card connection-red';
  card.querySelector('[role=status]').textContent={off:'Off',stopping:'Disconnecting…',error:'Shutdown could not be confirmed'}[phase];
 }
}
function finishShutdownView(){shutdownView=null;void poll(true);}
function connectivity(){
 const settings=state.settings||{},coreOn=!!settings.core_enabled,serverOn=serverTogglePending??!!settings.server_enabled;
 const dashboard=settings.status?.dashboard;
 const serverProblem=serverTogglePending===null&&dashboard?.color==='red'&&dashboard.code?dashboard.message:null;
 const catchingUp=state.chain?.catching_up,coreColour=!coreOn?'off':state.core?(state.chain?.updating&&!catchingUp?'amber':'green'):state.core_starting?'amber':'red',serverConnected=serverTogglePending!==true&&state.server,serverColour=!serverOn?'off':serverConnected?'green':serverProblem?'red':'amber';
 const coreCard=connectionCard('core','Bitcoin Core',!coreOn?'Off':state.core?(catchingUp?'Connected · Catching up 1 block':state.chain?.updating?'Updating':'Connected'):state.core_starting?'Starting up':state.core_error||'Starting up',coreColour,!coreOn?coreOptions:state.core?coreProgress:null,{on:coreOn,change:on=>setConnection('core',on)});
 if(state.core){labelCorePanel(coreCard);if(corePanel){corePanel.trigger=coreCard;coreCard.setAttribute('aria-expanded','true');}}
 const grid=c.el('div',{class:'connection-grid'},coreCard,connectionCard('server','Wallaby Dashboard',!serverOn?'Off':serverConnected?'Connected':serverProblem||'Connecting...',serverColour,serverOptions,{on:serverOn,pending:serverTogglePending!==null,change:on=>setConnection('server',on)}));

 const peers=c.el('div',{class:'connection-grid',id:'desktop-peer-cards'}),add=c.button('+','connection-add',guarded(async()=>{
  const chooser=connectionDialog('Add peer connection',c.el('p',{},'Choose how this computer will pair with the other device.'));
  chooser.dialog.append(c.button('Generate a QR code','primary',guarded(async()=>{chooser.close();await generatePeerQR();})),c.button('Receive a QR code','outline',()=>{chooser.close();void readPeerQR();}));
 }));add.setAttribute('aria-label','Add peer connection');
 const view=page('Connections',c.el('section',{class:'card connection-section','aria-labelledby':'connections-heading'},c.el('div',{class:'section-title connection-section-heading'},c.el('h2',{id:'connections-heading'},'Connections')),grid),c.el('section',{class:'card connection-section','aria-labelledby':'peers-heading'},c.el('div',{class:'section-title connection-section-heading'},c.el('h2',{id:'peers-heading'},'Peers'),add),peers),c.el('a',{href:'/source.zip',class:'connection-licences'},'Source and licences'));queueMicrotask(()=>{paintPeers(peers);if(shutdownView)shutdownProgress({});else void refreshPeers();});return view;
}
const peer=async(action,data={})=>local('peer',{action,data});
let peerState={pairs:[],pending:[],connecting:[]},peerInvitation=null,peerCameraClose=null,peerBusy=false,peerError='';
async function refreshPeers(){
 if(peerBusy)return;
 peerBusy=true;
 try{
  peerState=await peer('status');peerError='';
  if(peerInvitation&&((peerState.connecting||[]).length||(peerState.pending||[]).length||(peerState.pairs||[]).some(p=>!peerInvitation.known.has(p.id)))){
   peerInvitation.close();peerInvitation=null;
  }
 }catch(error){peerError=error.message;}
 finally{peerBusy=false;const box=$('#desktop-peer-cards');if(box)paintPeers(box);}
}
function paintPeers(box){
 const rows=[...(peerState.pairs||[]),...(peerState.pending||[]).map(p=>({...p,pending:true})),...(peerState.connecting||[]).map(p=>({...p,connecting:true}))];
 const prior=new Map([...box.children].filter(card=>card.dataset.peerKey).map(card=>[card.dataset.peerKey,card]));
 let notice=box.querySelector('.peer-list-notice');
 if(!notice){notice=c.el('p',{class:'subtle peer-list-notice',role:'status'});box.append(notice);}
 const message=peerError||(!rows.length?'No saved peer connections. Use + to pair a device.':'');
 if(notice.textContent!==message)notice.textContent=message;
 notice.hidden=!message;
 for(const [index,p] of rows.entries()){
  const key=(p.pending?'pending:':p.connecting?'connecting:':'saved:')+(p.id||index);
  const ready=p.ready&&p.direct?.state==='ready',colour=ready?'green':'red';
  const detail=p.pending?'Awaiting local confirmation':ready?'Connected':p.connecting?'Connecting':p.direct?.message||'Connecting · retrying automatically';
  const title=p.name||(p.role==='mobile'?'Mobile device':'Peer computer');
  let card=prior.get(key);
  if(!card){
   card=connectionCard(p.id,title,detail,colour,current=>peerOptions(current._peer));
   card.dataset.peerKey=key;
   if(p.id)card.append(iconButton('Delete connection','delete',async()=>{await peer('revoke',{id:p.id});await refreshPeers();}));
  }
  card._peer=p;
  const status=card.querySelector('.connection-state'),heading=card.querySelector('h2');
  if(status.textContent!==detail)status.textContent=detail;
  if(heading.textContent!==title){heading.textContent=title;card.setAttribute('aria-label',title);}
  const className='connection-card connection-'+colour;
  if(card.className!==className)card.className=className;
  if(box.children[index]!==card){
   const before=box.children[index]||notice;
   if(box.moveBefore&&card.isConnected)box.moveBefore(card,before);else box.insertBefore(card,before);
  }
  prior.delete(key);
 }
 for(const card of prior.values())card.remove();
}
function peerOptions(p){const box=connectionDialog(p.name||'Peer connection',c.el('p',{},p.direct?.message||'Saved peers reconnect automatically whenever their route is available.'));
 if(p.pending)box.dialog.append(c.button('Confirm device','primary',guarded(async()=>{await peer('approve',{id:p.id});box.close();await refreshPeers();})));
}
async function generatePeerQR(){const value=await peer('invite'),parsed=new DOMParser().parseFromString(value.qr_svg,'image/svg+xml').documentElement;
 if(parsed.localName!=='svg'||parsed.querySelector('script,foreignObject'))throw Error('Invalid pairing graphic.');parsed.setAttribute('class','peer-qr');
 const box=connectionDialog('Connect another device',parsed,c.el('p',{},'Scan this QR on the other computer. It expires in two minutes.'));peerInvitation={...box,known:new Set((peerState.pairs||[]).map(p=>p.id))};setTimeout(()=>{box.close();if(peerInvitation?.dialog===box.dialog)peerInvitation=null;},120000);
}
async function readPeerQR(){
 peerCameraClose?.();const video=c.el('video',{autoplay:'',playsinline:'','aria-label':'Peer QR camera preview'}),status=c.el('p',{role:'status'},'Opening camera…'),canvas=document.createElement('canvas'),box=connectionDialog('Receive a peer QR code',video,status);video.muted=true;let stream=null,closed=false,timer;
 const close=()=>{if(closed)return;closed=true;clearTimeout(timer);for(const track of stream?.getTracks()||[])track.stop();video.srcObject=null;canvas.width=canvas.height=0;box.close();peerCameraClose=null;};peerCameraClose=close;box.dialog.querySelector('button')?.addEventListener('click',close);box.dialog.addEventListener('close',close);box.dialog.addEventListener('cancel',close);
 try{stream=await navigator.mediaDevices.getUserMedia({audio:false,video:{width:{ideal:1280},height:{ideal:960}}});if(closed){stream.getTracks().forEach(t=>t.stop());return;}video.srcObject=stream;await video.play();}catch(e){for(const track of stream?.getTracks()||[])track.stop();video.srcObject=null;status.textContent='The camera could not start. Check the camera and its permission.';return;}
 async function scan(){if(closed)return;try{if(video.readyState>=2&&video.videoWidth){const scale=Math.min(1,1280/video.videoWidth);canvas.width=Math.round(video.videoWidth*scale);canvas.height=Math.round(video.videoHeight*scale);canvas.getContext('2d').drawImage(video,0,0,canvas.width,canvas.height);const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.85));if(closed)return;if(blob&&blob.size<=1536*1024){const data=new Uint8Array(await blob.arrayBuffer());let raw='';for(let i=0;i<data.length;i+=16384)raw+=String.fromCharCode(...data.subarray(i,i+16384));const result=await peer('decode-qr',{image:btoa(raw)});if(closed)return;if(result.found!==false){await peer('import',{envelope:result.envelope,independent:true});close();await refreshPeers();c.toast('QR read. Connecting automatically.');return;}}}status.textContent='Point the camera at one clear device pairing QR.';}catch(e){status.textContent=e.message;}if(!closed)timer=setTimeout(scan,600);}
 timer=setTimeout(scan,250);
}
window.addEventListener('pagehide',()=>peerCameraClose?.());document.addEventListener('visibilitychange',()=>{if(document.hidden)peerCameraClose?.();});
// Completed cards are display state for this native window only.
const approvalHistory=new Map();
function approvalCards(child){
 if(!frame?.isConnected||frame.contentWindow!==child)return null;
 const identity=c.sessionIdentity();
 const user=c.getFamily().user;
 const scope=user?(state.scope?.endsWith('/'+user.id)?state.scope:null):state.logged_in?null:'local-core';
 if(!scope)return null;
 if(!approvalHistory.has(scope))approvalHistory.set(scope,new Map());
 return {scope,identity,cards:approvalHistory.get(scope),
  modal:open=>document.body.classList.toggle('protected-approval-open',open)};
}
function outsideApproval(event){
 if(!frame?.isConnected||event.target===frame)return;
 const view=frame.contentWindow;
 if(!view?.document.querySelector('#desktop-approval-modal[open]'))return;
 if(event.type==='keydown'&&event.key!=='Escape')return;
 event.preventDefault();
 event.stopImmediatePropagation();
 if(event.type!=='pointerdown')view.dismissDesktopApproval?.();
}
for(const type of ['pointerdown','click','keydown'])document.addEventListener(type,outsideApproval,true);

// Keep the protected document mounted, but let the Desktop page scroll its content.
let operationSizeObserver;
function updateOperationViewport(){
 if(!frame?.isConnected)return;
 const doc=frame.contentDocument;
 if(!doc?.body?.classList.contains('desktop-embedded'))return;
 const bounds=frame.getBoundingClientRect();
 const top=Math.max(0,-bounds.top);
 const bottom=Math.min(bounds.height,document.documentElement.clientHeight-bounds.top);
 if(bottom<=top)return;
 doc.documentElement.style.setProperty('--desktop-visible-top',top+'px');
 doc.documentElement.style.setProperty('--desktop-visible-height',(bottom-top)+'px');
}
function fitOperationFrame(){
 operationSizeObserver?.disconnect();
 const doc=frame.contentDocument;
 const main=doc?.location.pathname==='/agent'&&doc.querySelector('body > main');
 if(!main)return;
 const fit=()=>{
  if(!frame.isConnected||frame.contentDocument!==doc)return;
  const height=Math.ceil(main.getBoundingClientRect().height)+'px';
  if(frame.style.height!==height)frame.style.height=height;
  updateOperationViewport();
 };
 operationSizeObserver=new frame.contentWindow.ResizeObserver(()=>requestAnimationFrame(fit));
 operationSizeObserver.observe(main);
 fit();
}
window.addEventListener('resize',updateOperationViewport);
window.addEventListener('scroll',updateOperationViewport,true);
function operation(name){
 const src='/agent?embedded=1&page='+name;
 if(!frame){
  frame=c.el('iframe',{class:'desktop-operation-frame',title:'Protected local wallet operations',src});
  frame.addEventListener('load',fitOperationFrame);
 }else if(new URL(frame.src).searchParams.get('page')!==name){
  operationSizeObserver?.disconnect();
  frame.style.removeProperty('height');
  frame.src=src;
 }
 return page(operationPages[name],frame);
}
function multisig(wallet){return (wallet.multisig||[]).map(p=>{const label=p.required+' of '+p.total+' Multi-Signature Wallet',boxes=c.el('span',{class:'desktop-multisig',role:'img','aria-label':label,title:label});for(let i=0;i<Math.min(p.total,32);i++)boxes.append(c.el('span',{class:i<p.required?'required':'optional','aria-hidden':'true'}));return c.el('div',{class:'desktop-multisig-policy'},boxes);});}
let nextWalletTooltip=0;
function actionTooltip(button,label,kind,description,wallet=false){
 const tip=c.el('span',{class:'desktop-action-tip',role:'tooltip'},c.icon(kind),c.el('strong',{},label),c.el('span',{},description));
 if(wallet){
  button.removeAttribute('title');
  tip.id='wallet-action-tip-'+(++nextWalletTooltip);
  button.setAttribute('aria-describedby',tip.id);
 }
 return c.el('span',{},button,tip);
}
function iconButton(label,kind,fn,reason='',description=label,wallet=false){
 const b=c.button('', 'desktop-icon-button',guarded(fn),kind);
 b.setAttribute('aria-label',label);if(!wallet)b.title=reason||label;b.disabled=!!reason;
 return actionTooltip(b,label,kind,reason||description,wallet);
}
function currentLocal(wallet){const matches=localWallets.filter(w=>w.descriptor_id&&w.descriptor_id===wallet.descriptor_id);return wallet.local_wallet||(matches.length===1?matches[0].wallet:null);}
async function deleteWallet(name){
 const review=await action('delete.review',{wallet:name}),dialog=c.el('dialog',{class:'wallaby-dialog'},c.el('h2',{},'Delete '+review.wallet+'?'),c.el('p',{},'This permanently deletes the underlying wallet on this computer. Balance: '+c.btc((BigInt(review.sats)/100000000n).toString()+'.'+String(BigInt(review.sats)%100000000n).padStart(8,'0'))+'. Confirm that you have the backups you need.'));
 const close=()=>{dialog.close();dialog.remove();};dialog.append(c.button('Keep wallet','outline',close),c.button('Delete local wallet','danger',guarded(async()=>{await action('delete.confirm',{token:review.token,confirmed:true});close();await refreshWallets();c.render();})));document.body.append(dialog);dialog.showModal();
}
async function rename(wallet,family){
 const owner=(family.ownership||[]).find(o=>o.source===wallet.descriptor_id&&o.kind==='descriptor');let current={filename:currentLocal(wallet)||'',dashboard_name:wallet.name};
 if(state.server&&family.user&&owner)current=await(await c.api('/api/wallets/rename-names?wallet_id='+encodeURIComponent(owner.id))).json();
 const name=currentLocal(wallet)||localWallets.find(w=>w.wallet===current.filename)?.wallet;
 const filename=field('Underlying wallet filename',name||current.filename),label=field('Wallaby Dashboard name',current.dashboard_name);filename.input.disabled=!state.core||!name;label.input.disabled=!state.server||!family.user||!owner||owner.owner_id!==family.user.id;
 filename.input.title=filename.input.disabled?'Connect the local node holding this wallet.':'';label.input.title=label.input.disabled?'Log in to this wallet’s owner account on Wallaby Dashboard.':'';
 const feedback=c.el('p',{role:'alert'}),dialog=c.el('dialog',{class:'wallaby-dialog'},c.el('h2',{},'Rename '+wallet.name),filename.node,label.node,c.el('p',{class:'subtle'},'Filename changes require local authorisation. The server display name is stored separately.'),feedback),close=()=>{dialog.close();dialog.remove();};
 dialog.append(c.button('Cancel','outline',close),c.button('Save names','primary',async()=>{try{if(!label.input.disabled&&label.input.value!==current.dashboard_name)await c.api('/api/wallets/rename',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({wallet_id:owner.id,filename:null,dashboard_name:label.input.value.trim()})});if(!filename.input.disabled&&filename.input.value!==name){await action('rename',{wallet:name,new_name:filename.input.value.trim()});close();c.go('authorise');}else {close();await c.loadFamily();}}catch(e){feedback.textContent=e.message;}}));document.body.append(dialog);dialog.showModal();
}
const walletPasswordTests=new Map();
function paintPasswordResult(controls,test){
 const card=controls.closest('.balance-card');
 if(!card||!test?.result||test.until<=Date.now()||card.querySelector('.desktop-wallet-password-result'))return;
 const {result}=test,motion=!matchMedia('(prefers-reduced-motion: reduce)').matches&&card.animate;
 const mark=c.el('span',{class:'desktop-wallet-password-result password-'+result,role:'status',
    'aria-label':result==='correct'?'Password correct':'Incorrect password'},c.icon(result==='correct'?'check':'close'));
 const show=()=>{
  if(test.until<=Date.now())return;
  card.classList.add('show-wallet-password-result');card.append(mark);
  setTimeout(()=>{
   card.classList.remove('show-wallet-password-result');mark.remove();
   if(motion)card.animate([{opacity:0},{opacity:1}],{duration:500});
  },test.until-Date.now());
 };
 if(motion)card.animate([{opacity:1},{opacity:0}],{duration:500}).finished.then(show,show);
 else show();
}
function cardActions(wallet,family){
 const name=currentLocal(wallet),localRow=localWallets.find(w=>w.wallet===name);let extinct;
 if(state.server&&family.user&&!wallet.extinct){const current=c.retirementControl(wallet);extinct=current.querySelector('button');if(extinct){extinct.replaceChildren(c.icon('extinct'));extinct.setAttribute('aria-label','Make Extinct');extinct.title=extinct.disabled?extinct.title:'Make Extinct';extinct.className='button desktop-icon-button';extinct=actionTooltip(extinct,'Make Extinct','extinct',extinct.disabled?extinct.title:'Request retirement and preservation of this wallet’s history.',true);}}
 const noLocal=!state.core||!localRow?'Connect the local node holding this wallet.':'';
 const noPassword=noLocal||(wallet.watch_only||wallet.extinct||localRow?.private_keys_enabled!==true
  ?'This wallet has no local private signing keys.'
  :!localRow.descriptor_id||localRow.password_test_supported!==true?'This wallet has no testable local Core passphrase.':'');
 const controls=c.el('div',{class:'desktop-card-actions'},extinct||iconButton('Make Extinct','extinct',()=>{},'Connect Wallaby Dashboard and log in to the wallet owner.','',true),
  iconButton('Archive','disc',async()=>{await action('archive',{wallet:name});c.go('authorise');},noLocal||(wallet.watch_only?'Archiving requires local private signing keys.':''),'Request an archive of this local wallet.',true),
  iconButton('Rename','rename',()=>rename(wallet,family),wallet.kind==='exchange'?'Exchange names cannot be changed here.':'','Change the local filename or the Wallaby Dashboard display name.',true),
  iconButton('Delete local wallet','delete',()=>deleteWallet(name),noLocal||(localRow?.deletable===false?localRow.reason||'Deletion is unavailable for this wallet.':''),'Delete the wallet file on this node.',true),
  iconButton('Test wallet password','lock',async()=>{
   const key=localRow.descriptor_id;
   if(walletPasswordTests.has(key))return;
   const test={session:c.sessionIdentity()};walletPasswordTests.set(key,test);
   try{
    const result=await action('password.test',{wallet:name,descriptor_id:key});
    if(test.session!==c.sessionIdentity()){walletPasswordTests.delete(key);return;}
    if(!['correct','incorrect'].includes(result?.result))throw Error('The local wallet did not return a password test result.');
    test.result=result.result;test.until=Date.now()+2500;
    const current=[...document.querySelectorAll('.desktop-card-actions')].filter(node=>node.dataset.localWallet===key);
    current.forEach(control=>paintPasswordResult(control,test));
    setTimeout(()=>{if(walletPasswordTests.get(key)===test)walletPasswordTests.delete(key);},2500);
   }catch(e){walletPasswordTests.delete(key);throw e;}
  },noPassword,'Verify this local wallet password in a protected prompt.',true));
 if(localRow?.descriptor_id){
  const key=localRow.descriptor_id;
  controls.dataset.localWallet=key;
  const test=walletPasswordTests.get(key);
  if(test?.session===c.sessionIdentity())queueMicrotask(()=>paintPasswordResult(controls,test));
 }
 controls.addEventListener('pointerenter',()=>c.hideTip?.());controls.addEventListener('focusin',()=>c.hideTip?.());
 controls.addEventListener('click',event=>event.stopPropagation());return controls;
}
async function refreshWallets(){if(!state.core){localWallets=[];return;}localWallets=(await action('wallets')).wallets;}
async function localHistory(wallet){
 const dialog=c.el('dialog',{class:'wallet-history-dialog'},c.el('h2',{},wallet.name),...multisig(wallet)),body=c.el('div',{},'Loading local transaction history…'),close=()=>{dialog.close();dialog.remove();};dialog.append(body);dialog.addEventListener('cancel',e=>{e.preventDefault();close();});dialog.addEventListener('click',e=>{if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)close();}});document.body.append(dialog);dialog.showModal();
 try{const history=await action('history',{wallet:wallet.local_wallet});body.replaceChildren(c.el('p',{class:'subtle'},history.notice),...history.groups.map(g=>c.el('section',{},c.el('h3',{},g.name),c.el('table',{},c.el('thead',{},c.el('tr',{},...['Time (UTC)','Address','Amount (sats)','Balance (sats)'].map(s=>c.el('th',{},s)))),c.el('tbody',{},...g.rows.map(r=>c.el('tr',{},c.el('td',{},r.utc||new Date(r.timestamp*1000).toISOString()),c.el('td',{},r.address||''),c.el('td',{},r.amount_sats),c.el('td',{},r.balance_sats))))))));}catch(e){body.textContent=e.message;}
}
function localBalances(){
 const grid=c.el('div',{class:'balance-grid'}),content=page('Wallets',c.el('p',{class:'subtle'},'Local Core wallets · filenames · profit/loss requires Wallaby Dashboard'),grid,c.button('Refresh','outline',guarded(async()=>{await refreshWallets();c.render();})));
 for(const row of localWallets){const wallet={name:row.wallet,local_wallet:row.wallet,descriptor_id:row.descriptor_id,watch_only:!row.private_keys_enabled,multisig:row.multisig||[],kind:'descriptor'},card=c.el('article',{class:'balance-card unavailable',tabindex:0},c.el('strong',{},row.wallet),c.el('span',{class:'balance-btc'},row.sats===null?'Balance unavailable':c.btc(satsBtc(row.sats))),c.el('span',{class:'balance-aud'},state.fx&&row.sats!==null?c.cash(Number(satsBtc(row.sats))*Number(state.fx.aud)):'AUD price unavailable'),c.el('span',{class:'balance-state'},'Profit/loss unavailable'),cardActions(wallet,c.getFamily()));card.onclick=e=>{if(!e.target.closest('.desktop-card-actions'))void localHistory(wallet);};card.onkeydown=e=>{if(e.target===card&&(e.key==='Enter'||e.key===' ')){e.preventDefault();void localHistory(wallet);}};grid.append(card);}
 if(!localWallets.length)grid.append(c.el('p',{},'No loaded wallets found.'));
 if(state.fx)content.append(c.el('p',{class:'subtle'},'AUD price · '+state.fx.source+' · '+state.fx.utc+(state.fx.stale?' · stale quote':'')));return content;
}
function satsBtc(sats){let n=BigInt(sats),negative=n<0n;n=negative?-n:n;return (negative?'-':'')+n/100000000n+'.'+String(n%100000000n).padStart(8,'0');}
function localAddresses(){
 const cards=c.el('div',{class:'address-grid'}),status=c.el('p',{role:'status'},'Loading receiving addresses…');
 let entries=[];
 const colours=['green','blue','amber','purple','red','teal'];
 function paint(){
  cards.replaceChildren();
  for(const entry of entries){
   if(!addressHues.has(entry.id))addressHues.set(entry.id,crypto.getRandomValues(new Uint32Array(1))[0]%colours.length);
   const content=c.el('div',{class:'address-content'},c.el('div',{class:'address-heading'},c.resourceIcons(entry)),c.el('h2',{},entry.name));
   const history=WallabyAddressHistory.view({...c,entry,scope:'local-core',canGenerate:entry.can_generate&&!entry.has_vault,
    generate:()=>action('addresses.generate',{wallet:entry.id}),changed:paint});
   content.append(history);
   cards.append(c.el('article',{class:'card address-card colour-'+colours[addressHues.get(entry.id)]},content));
  }
 }
 async function refresh(){
  status.textContent='Loading receiving addresses…';
  try{const result=await action('addresses');entries=result.entries;paint();status.textContent=result.errors.join(' ')||(!entries.length?'No loaded receiving wallets found.':'');}
  catch(e){status.textContent=e.message;}
 }
 const view=page('Address Book',c.el('div',{class:'address-toolbar'},c.button('Refresh address list','outline',refresh,'refresh')),status,cards);
 void refresh();
 return view;
}
let selectedUser=null,autoAttempted=null,autoBusy=false;
function userChooser(family,manage=null){
 const users=[...(family.users||[])].sort((a,b)=>a.name.localeCompare(b.name,undefined,{sensitivity:'base'})||a.id.localeCompare(b.id));
 if(!users.length)return c.el('p',{},'No accounts are available. Create the first account through the server web interface.');
 let index=Math.max(0,users.findIndex(u=>u.id===(selectedUser||family.user?.id))),moving=false;
 let changing=false;
 const viewport=c.el('div',{class:'profile-viewport'}),name=c.el('h2',{class:'profile-selected-name'}),birth=c.el('p',{class:'profile-selected-birth'}),loginButton=c.button('Log in','primary',async()=>{if(changing)return;changing=true;loginButton.disabled=true;syncActions();try{const target=users[index].id;if(target===family.user?.id)await c.signOut();else await c.login(target);}finally{changing=false;loginButton.disabled=false;syncActions();}}),left=c.button('‹','profile-arrow',()=>scroll(-1)),right=c.button('›','profile-arrow',()=>scroll(1));left.setAttribute('aria-label','Previous user');right.setAttribute('aria-label','Next user');
 const change=manage&&family.user?c.button('Change password','outline',()=>{
  if(change.hidden||change.disabled||users[index].id!==family.user.id)return;
  WallabyAuth.changePassword(family.user,c.templateVault,c.post,()=>{c.toast('Account password changed.');c.render();});
 }):null;
 let passwordAvailable=false;
 const passwordControls=change?accountPasswordControls(available=>{passwordAvailable=available;syncActions();}):null;
 const edit=manage?c.button('Edit','outline',()=>{if(!edit.disabled)manage.edit(users[index]);}):null;
 const remove=manage?c.button('Delete','outline',()=>{if(!remove.disabled)manage.remove(users[index]);}):null;
 function syncActions(){
  if(!manage)return;
  const user=users[index],own=user.id===family.user?.id;
  const canEdit=!own&&manage.available(user);
  if(change){change.hidden=!own||!passwordAvailable;change.disabled=changing;}
  if(passwordControls)passwordControls.hidden=!own;
  for(const [control,verb]of [[edit,'Edit'],[remove,'Delete']]){
   control.hidden=!canEdit;
   control.disabled=changing||!canEdit;
   control.setAttribute('aria-label',verb+' '+user.name);
   control.title=verb+' '+user.name;
  }
 }
 function details(){const user=users[index];selectedUser=user.id;name.textContent=user.name;birth.textContent=user.date_of_birth||'Date of birth not provided';loginButton.textContent=user.id===family.user?.id?'Log out':family.user?'Change to this user':'Log in';syncActions();}
 const position=n=>'profile-position-'+(n<0?'minus'+(-n):n);
 function draw(){viewport.replaceChildren();for(let offset=-3;offset<=3;offset++){const user=users[(index+offset+users.length*4)%users.length],slot=c.el('div',{class:'profile-slot '+position(offset),'aria-hidden':offset!==0?'true':'false'},WallabyFamily.avatar(c.el,user));slot.dataset.offset=String(offset);viewport.append(slot);}details();}
 function scroll(direction){if(moving)return;moving=true;for(const slot of viewport.children){const offset=Number(slot.dataset.offset);slot.classList.remove(position(offset));slot.classList.add(position(offset-direction));}index=(index+direction+users.length)%users.length;details();name.animate([{opacity:.2},{opacity:1}],{duration:300});setTimeout(()=>{draw();moving=false;},300);}
 draw();
 const chooser=c.el('section',{class:'profile-chooser','aria-label':'Choose user'},c.el('div',{class:'profile-carousel'},left,viewport,right),c.el('div',{class:'profile-selected','aria-live':'polite'},name,birth),c.el('div',{class:'family-actions'},loginButton,change,edit,remove),passwordControls);
 if(manage)chooser.refreshUserActions=syncActions;
 return chooser;
}
async function autoLogin(){
 if(autoBusy||!state.server||c.getFamily().user||!c.getFamily().loaded)return;
 const config=state.settings?.config||{},key=JSON.stringify([config.hostname,config.ssh_user,config.ssh_port]);if(autoAttempted===key)return;
 autoAttempted=key;autoBusy=true;
 try{const saved=await local('credentials');if(saved.user_id&&(c.getFamily().users||[]).some(u=>u.id===saved.user_id)){selectedUser=saved.user_id;await c.login(saved.user_id);}}catch(e){c.toast(e.message);}finally{autoBusy=false;}
}
const logDownloadsInFlight=new Set();
async function downloadLogs(server){
 if(logDownloadsInFlight.has(server))return;
 const family=c.getFamily(), user=family.user?.id, session=user?c.sessionIdentity():null;
 const scope=state.scope, profile=state.guest_profile;
 const current=()=>c.getFamily().user?.id===user && state.scope===scope && state.guest_profile===profile &&
  (!session||session===c.sessionIdentity());
 logDownloadsInFlight.add(server);
 try{
  const response=await fetch('/desktop/api/'+(server?'server-logs':'client-logs'),{cache:'no-store',
   headers:session?{'X-Session-Token':session}:{}});
  if(!current())return;
  if(!response.ok){
   const detail=await response.json().catch(()=>({}));
   throw Error(detail.error||'Could not download the logs.');
  }
  const archive=!server&&response.headers.get('Content-Type')==='application/zip';
  if(!archive&&!response.headers.get('Content-Type')?.startsWith('text/plain'))
   throw Error('The log service returned an unexpected file type.');
  const body=await response.blob();
  if(!current())return;
  const clientName=response.headers.get('Content-Disposition')?.match(/^attachment; filename="([A-Za-z0-9_.-]+_client[.]log)"$/)?.[1];
  const url=URL.createObjectURL(body);
  const link=c.el('a',{href:url,download:server?'Wallaby_Wallet_Server.log':archive?'Wallaby_Wallet_Client_Logs.zip':clientName||'wallaby_client.log'});
  document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
 }finally{logDownloadsInFlight.delete(server);}
}
function paintBuildBadge(){
 const badge=$('#server-version'),release=state.server&&state.server_release;
 if(!badge)return;
 badge.hidden=!release;
 badge.textContent=release?'Dashboard: Version '+release.major+(release.build?' Build '+release.build:''):'';
}
function logDownloads(){
 const tooltip=!state.server?'Connect to the server for these logs to become available to download':
  !c.getFamily().user&&!state.guest_logs?'Sign in once on this Desktop to enable trusted Server log downloads while signed out.':null;
 const client=c.button('Download Client Logs','outline',guarded(()=>downloadLogs(false)),'download');
 const server=c.button('Download Server Logs','outline',guarded(()=>downloadLogs(true)),'download');
 server.disabled=!!tooltip;
 const wrap=c.el('span',{class:'server-log-control',title:tooltip,tabindex:tooltip?0:null,'aria-label':tooltip},server);
 const result=c.el('section',{class:'card profile-management desktop-logs','aria-label':'Logs'},
  c.el('div',{class:'section-title'},c.icon('file'),c.el('h2',{},'Logs')),
  c.el('div',{class:'family-actions desktop-log-downloads'},client,wrap));
 return result;
}
function accountPasswordControls(setAvailable){
 const body=c.el('div',{role:'status'},'Checking encrypted template sync…');
 const section=c.el('section',{'aria-label':'Account password and recovery'},body);
 const session=c.sessionIdentity();
 section.refreshPasswordControls=()=>c.templateVault('status').then(status=>{
  if(!section.isConnected||session!==c.sessionIdentity())return;
  const message={
   local:'This Wallaby Dashboard has no encrypted template sync. Templates remain on this desktop.',
   locked:'An encrypted vault already exists. Recover it with the password that previously unlocked it.',
   relogin:'The vault wrapping changed. Sign out and sign in to unlock it again.',
   error:'The vault could not be verified. Your saved vault has been preserved.',
   unchecked:'Sign in with your account password to unlock encrypted templates.',
  }[status.mode];
  body.replaceChildren(message?c.el('p',{},message):'');
  setAvailable(status.password_change===true&&['empty','ready'].includes(status.mode));
  if(status.mode==='locked')body.append(c.el('a',{href:'/desktop/recover-templates',class:'button primary'},'Recover encrypted templates'));
 }).catch(e=>{setAvailable(false);body.textContent=e.message;});
 void section.refreshPasswordControls();
 return section;
}
function login(family){
 const chooser=state.server?userChooser(family):c.el('p',{},'Connect to Wallaby Dashboard to select a user.');
 return page('Administration',chooser,logDownloads(),family.error&&state.server?c.el('p',{role:'alert'},family.error):null);
}
function noticesView(){
 for(const notice of operationNotices)seen.add(notice.id);
 queueMicrotask(updateDots);
 const list=c.el('div',{},...operationNotices.map(n=>c.el('article',{class:'card notification-card'},c.button(n.text,'notification-open',()=>{seen.add(n.id);updateDots();c.go(n.page);}))));
 const view=page('Notifications',list);
 if(c.getFamily().user&&(state.server||state.settings?.server_enabled)){
  const noticeStatus=c.getNoticeStatus();
  const {loaded}=noticeStatus,error=noticeStatus.error||(!state.server?'Wallaby Dashboard is unavailable.':'');
  const rows=c.getNotices().notifications;
  const status=error?c.el('p',{class:'error-banner',role:'alert'},'Could not load server notifications. '+error):
   !loaded?c.el('p',{role:'status'},'Loading server notifications…'):
   !rows.length?c.el('p',{role:'status'},'No server notifications.'):null;
  view.append(c.el('section',{'aria-label':'Server notifications'},status,...rows.map(n=>
   c.el('article',{class:'card notification-card'},
    c.button(n.text||n.message||'Wallaby Dashboard notification','notification-open',()=>c.go(n.target||n.page||'ownership'))))));
 }else if(!operationNotices.length)view.append(c.el('p',{role:'status'},'No notifications.'));
 return view;
}
function updateDots(){const unread=operationNotices.some(n=>!seen.has(n.id))||!!c.getNotices?.().unread_count;for(const selector of ['[data-route="notifications"] .notification-dot','#notification-bell .notification-dot']){const dot=$(selector);if(dot)dot.hidden=!unread;}const bell=$('#notification-bell');if(bell){bell.hidden=false;bell.disabled=!state.core&&!state.server;bell.onclick=()=>c.go('notifications');}for(const [name]of Object.entries({...operationPages,connectivity:'Connections'})){const dot=$('[data-route="'+name+'"] .notification-dot');if(dot)dot.hidden=!operationNotices.some(n=>n.page===name&&!seen.has(n.id));}}
function buildNotices(data){operationCounts=data.counts||{};const pending=data.pending||[];operationNotices=pending.map(p=>({id:p.id,page:'authorise',text:'Authorisation required · '+(p.wallet_name||p.kind)}));for(const [name,label]of Object.entries({...operationPages,connectivity:'Peer connection'})){if(name==='authorise')continue;const count=operationCounts[name==='connectivity'?'peers':name]||0;if(count)operationNotices.push({id:name+':'+count,page:name,text:label+' needs your attention'});}updateDots();}
function render(name,family){
 if(!c)return false;queueMicrotask(updateDots);
 if(name!=='connectivity')closeCorePanel();
 if(name!=='authorise')document.body.classList.remove('protected-approval-open');
 if(name==='connectivity'){replace(connectivity(),'Connections');return true;}
 if(operationPages[name]){
  // Reparenting the protected iframe reloads the local review and its countdown.
  if(frame?.isConnected&&new URL(frame.src).searchParams.get('page')===name){
   frame.contentWindow.syncDesktopApprovalScope?.();
   c.updateHeader();return true;
  }
  const reason=lock(name,family,null);
  replace(reason?page(operationPages[name],c.el('p',{},reason)):operation(name),operationPages[name]);
  return true;
 }
 if(['totals','history'].includes(name)&&cache){if(!c.getReport())c.setReport(cache);c.cachedView(name);$('#main').prepend(c.el('p',{class:'subtle'},'Latest CGT run saved on this client. It is replaced by the next completed run.'));return true;}
 if(state.core&&(!state.server||!family.user)&&['balances','addresses'].includes(name)){replace(name==='balances'?localBalances():localAddresses(),name==='balances'?'Wallets':'Address Book');return true;}
 if(name==='notifications'){replace(noticesView(),'Notifications');return true;}
 if(name==='admin'&&!family.user){replace(login(family),'Wallaby Dashboard login');return true;}
 if(name==='builder'&&family.user&&state.logged_in&&state.scope?.endsWith('/'+family.user.id)&&$('#main #desktop-workflow-stage'))return false;
 if(!state.server&&!state.core){replace(page('Connections required',c.el('p',{},'Connect Bitcoin Core or the Wallaby Dashboard.'),c.button('Connections','primary',()=>c.go('connectivity'))),'Connections');return true;}
 return false;
}
function workflowReady(){return state.server&&state.workflowReady===true&&state.capabilitySession===c.sessionIdentity();}
async function refreshServerNodeState(){
 const account=c.getFamily().user?.id,session=c.sessionIdentity();
 if(state.capabilitySession!==session)nextCapabilityCheck=0;
 if(!state.server||!account||!session){
  delete state.capabilitySession;
  delete state.clientInventory;
  delete state.remoteLogsSupported;
  delete state.serverNode;
  delete state.serverNodeReady;
  delete state.preparationReady;
  delete state.workflowReady;
  window.dispatchEvent(new Event('wallaby-desktop-preparation-ready'));
  nextCapabilityCheck=0;
  return;
 }
 if(Date.now()<nextCapabilityCheck)return;
 nextCapabilityCheck=Date.now()+5000;
 let remoteLogsSupported=false,connected=false,ready=false,preparation=false,workflow=false,inventory=state.capabilitySession===session?state.clientInventory:undefined;
 try{
  const caps=await(await c.api('/api/client/v1/capabilities')).json();
  if(caps.version!==1||typeof caps.node_connected!=='boolean'||typeof caps.node_ready_for_builders!=='boolean')
   throw Error('Invalid Wallaby Dashboard node status.');
  remoteLogsSupported=caps.remote_client_logs_version===1&&caps.remote_client_logs_policy==='authenticated_peers';
  inventory=caps.clients_inventory_version===1?1:0;
  connected=caps.node_connected;
  ready=connected&&caps.node_ready_for_builders;
  preparation=ready&&caps.transaction_preparation_version===1;
  workflow=ready&&caps.transaction_workflow_version===2;
 }catch(error){
  if(error.status===404){
   inventory=0;
   // Older servers expose only the stricter readiness flag in /api/family.
   await c.loadFamily(true);
   ready=connected=!c.getFamily().error&&c.getFamily().node_ready===true;
  }
 }
 if(c.getFamily().user?.id!==account||c.sessionIdentity()!==session)return;
 state.capabilitySession=session;
 state.clientInventory=inventory;
 state.remoteLogsSupported=remoteLogsSupported;
 state.serverNode=connected;
 state.serverNodeReady=ready;
 state.preparationReady=preparation;
 state.workflowReady=workflow;
 window.dispatchEvent(new Event('wallaby-desktop-preparation-ready'));
 c.setNodeReadiness?.(ready);
}
async function connectFamily(previous){
 const forward=state.settings?.status?.dashboard;
 if(!state.settings?.server_enabled||forward&&forward.color!=='green')return;
 if(forward?.color==='green'&&previous.settings?.status?.dashboard?.color!=='green')nextConnectionAttempt=0;
 if(state.server&&c.getFamily().loaded||Date.now()<nextConnectionAttempt)return;
 nextConnectionAttempt=Date.now()+5000;
 await c.loadFamily();
}
async function poll(force=false){if(shutdownView)return;if(polling){pollAgain ||= force;return;}polling=true;try{const old=state,now=await local('state');if(shutdownView)return;state={...old,...now};observeCorePanel();paintChainDetails();await connectFamily(old);if(state.core&&(!old.core||force||(location.hash==='#/balances'&&Date.now()-(state.walletRefreshed||0)>15000))){await refreshWallets();state.walletRefreshed=Date.now();try{state.fx=await local('fx');}catch{}}if(!state.core)localWallets=[];if(state.core||state.server){try{const notice=await local('notices');historyData=notice.transfer;paintHistory();buildNotices({counts:notice.sidebar_counts,pending:notice.pending});}catch{}}if(state.scope!==old.scope){if(old.scope)c.invalidateTransactionReview();cache=null;delete state.serverNode;delete state.serverNodeReady;nextCapabilityCheck=0;}if((force||!cache||state.report_revision!==old.report_revision)&&(!state.logged_in||state.scope)){try{cache=await local('report');}catch{}}await refreshServerNodeState();paintBuildBadge();
 if(state.server&&!state.logged_in)void autoLogin();if(!state.server)autoAttempted=null;
 const newSignature=JSON.stringify([state.core,state.server,state.serverNode,state.serverNodeReady,state.logged_in,state.guest_logs,state.guest_profile,state.settings?.core_service?.state,state.chain?.updating,state.chain?.catching_up,state.core_starting,state.core_error,state.settings?.core_enabled,state.settings?.server_enabled,state.settings?.status?.dashboard?.message,state.settings?.status?.node?.message,state.settings?.config?.enabled?.node,state.scope,cache?.financial_year]);if(force||signature!==newSignature){signature=newSignature;c.render();}else c.updateHeader();updateDots();}catch(e){if(force)error(e);}finally{polling=false;if(pollAgain){pollAgain=false;void poll(true);}}}
function init(context){c=context;window.addEventListener('wallaby-template-vault-changed',()=>{
 if(location.hash==='#/admin'){c.render();$('[aria-label="Account password and recovery"]')?.refreshPasswordControls?.();}
});window.addEventListener('message',e=>{if(e.origin===location.origin&&frame&&e.source===frame.contentWindow&&e.data?.kind==='wallaby-operation-notices')buildNotices(e.data);});setInterval(()=>{void poll();if(location.hash==='#/connectivity')void refreshPeers();},3000);void poll(true);setInterval(async()=>{if(!state.core)return;try{state.fx=await local('fx');if(location.hash==='#/balances'&&!state.server)c.render();}catch{}},120000);}
async function saveReport(report){try{await local('export.report',{report});}catch(e){error(e);}}
return {approvalCards,beginShutdownView,shutdownProgress,finishShutdownView,guestMempool:family=>!family.user&&!state.logged_in&&(state.settings?.server_enabled?'server':state.core?'local':'unavailable'),guestMempoolScope:()=>[state.guest_profile,!!state.server],mempoolPrice:()=>state.fx?.aud,profileScope:()=>state.scope||null,clientInventory:()=>state.capabilitySession===c.sessionIdentity()?state.clientInventory:undefined,workflowConnection:()=>!state.server?'server':state.serverNode===false?'disconnected':workflowReady()?'ready':'waiting',workflowReady,preparationReady:()=>state.server&&state.preparationReady===true,nodeRegistrationStatus,logDownloads,logout:()=>local('logout',{}),userChooser,credentialWarning:text=>c.toast(text),saveReport,init,render,lock,cardActions,multisig,local,action,poll};})();
