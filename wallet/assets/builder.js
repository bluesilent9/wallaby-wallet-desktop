/* Stage 1: public visual intent only. Drafts are isolated by browser/profile/ownership context. */
window.WallabyBuilder=(()=>{'use strict';
const V=window.WallabyBuilderValues,FEE_ID='network-fee';
const feeWallet={id:FEE_ID,name:'Network Fee',kind:'network_fee',colour:'neutral',owner:'',btc:null,aud:null,address:null,can_send:false,can_receive:true};
const drafts=new Map();let serial=0,cancelConnection=null,outsideEditor=null,privateOutside=null;document.addEventListener('keydown',e=>{if(e.key==='Escape')cancelConnection?.();});document.addEventListener('click',e=>outsideEditor?.(e));document.addEventListener('click',e=>privateOutside?.(e),true);
function refreshBalances(scope,rows){
 const d=drafts.get(scope);
 if(!d?.wallets||d.stage2||d.preparing)return;
 const updated=new Map(rows.map(row=>[row.id,row]));
 let changed=false;
 for(const wallet of d.wallets){
  const value=updated.get(wallet.id);
  if(value&&(value.btc!==wallet.btc||value.aud!==wallet.aud)){
   Object.assign(wallet,{btc:value.btc,aud:value.aud});changed=true;
  }
 }
 if(changed&&!d.editorDirty?.())d.refreshView?.();
}
function hasWorkflow(scope){const row=drafts.get(scope)?.stage2;return !!row&&!row.completed&&!row.cancelled;}
function leave(scope){}
function finishWorkflow(id){for(const [scope,draft]of drafts)if(draft.stage2?.id===id)drafts.delete(scope);}
function stageCount(scope){const d=drafts.get(scope);if(!d)return null;if(d.stage2)return d.stage2.stage_count+1;const n=new Set(d.edges.filter(V.hasData).map(e=>e.from)).size;return n?3:null;}
function hasDraft(scope){return drafts.has(scope);}
function diagramKey(d){
 return JSON.stringify([d.nodes.map(n=>[n.id,n.x,n.y]),d.edges.map(e=>
  [e.from,e.to,String(e.amount_sats||'0'),String(e.fee_rate||'0'),!!e.max])]);
}
function dirty(scope){
 const d=drafts.get(scope);
 return !!d&&!d.stage2&&!d.preparing&&(d.editorDirty?.()||
  (d.savedDiagram!==undefined?diagramKey(d)!==d.savedDiagram:d.nodes.some(n=>n.id!==FEE_ID)||d.edges.length>0));
}
function begin(scope,saved){const diagram=saved?.diagram;drafts.set(scope,{draftId:'diagram-'+Date.now()+'-'+(++serial),nodes:diagram?diagram.nodes.map(n=>({...n})):[{id:FEE_ID,x:400,y:330}],edges:diagram?diagram.edges.map(e=>({...e,id:'payment-'+(++serial)})):[],pending:null,loaded:false,template:saved?.id?{id:saved.id,name:saved.name,revision:saved.revision}:null});}
function workspaceTemplate(template){
 return template?.id?.startsWith('sync:')?{id:template.id,name:'Encrypted desktop template',revision:template.revision}:template;
}
async function restoreTemplate(c,template){
 if(!template?.id?.startsWith('sync:'))return template||null;
 try{
  const row=await(await c.api('/api/templates?id='+encodeURIComponent(template.id))).json();
  return {...template,name:row.name};
 }catch{return template;}
}
function templatesView(c){if(c.workspace?.workspace===null)drafts.delete(c.scope);const {el,button,api,toast,go,refresh}=c;const list=el('div',{class:'template-list',role:'status'},'Loading templates…');const page=el('section',{},el('p',{class:'eyebrow'},'REUSABLE PLANS'),el('h1',{},'Transaction Builder'),el('div',{class:'builder-stage'},el('strong',{id:'builder-template-stage-label'},c.privateDraft?'Stage 1 of 3':'Stage 1'+(stageCount(c.scope)?' of '+stageCount(c.scope):'')+' - Transaction Templates')),el('p',{class:'intro'},'Create a reusable plan or load a saved template. Wallet balances, destinations and fee estimates are refreshed when a template opens.'),button('Create a new transaction','primary',async()=>{if(hasDraft(c.scope)&&!confirm('Replace the current working diagram? Unsaved changes will be lost.'))return;await c.workspace.start({draftId:'diagram-'+Date.now(),nodes:[{id:FEE_ID,x:400,y:330}],edges:[]});requestAnimationFrame(()=>document.querySelector('#builder-plan')?.scrollIntoView({block:'start',behavior:'smooth'}));},'plus'),list);
api('/api/templates').then(r=>r.json()).then(data=>{if(!page.isConnected)return;list.replaceChildren();const vaultMessage=data.vault_error||({locked:'An encrypted vault is locked. Recover it in Administration.',relogin:'The vault changed. Sign out and sign in again.',error:'The encrypted vault could not be verified. Check Administration.',unchecked:'Sign in with your password to unlock encrypted templates.'}[data.vault?.mode]);
 if(vaultMessage)list.append(el('p',{class:'error-banner',role:'alert'},vaultMessage),button('Open Administration','outline',()=>go('admin')));
 if(!data.templates.length&&!vaultMessage)list.append(el('p',{class:'subtle'},'No saved templates yet.'));for(const t of data.templates){const load=button(c.privateDraft?'Load template':'Load','primary',async()=>{if(hasDraft(c.scope)&&!confirm('Replace the current working diagram? Unsaved changes will be lost.'))return;load.disabled=true;try{const saved=await(await api('/api/templates?id='+encodeURIComponent(t.id))).json();if(!c.privateDraft&&saved.diagram.nodes.some(n=>n.id.startsWith('receive-')))await c.workspace.start();for(const n of c.privateDraft?[]:saved.diagram.nodes){if(!n.id.startsWith('receive-'))continue;const old=n.id,newWallet=await(await api('/api/builder/new-address',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({wallet_id:old})})).json();n.id=newWallet.id;for(const e of saved.diagram.edges){if(e.to===old)e.to=n.id;if(e.from===old)e.from=n.id;}}await c.workspace.start({draftId:'diagram-'+Date.now(),nodes:saved.diagram.nodes,edges:saved.diagram.edges,template:c.privateDraft?{id:saved.id,name:saved.name,revision:saved.revision}:workspaceTemplate({id:saved.id,name:saved.name,revision:saved.revision})});requestAnimationFrame(()=>document.querySelector('#builder-plan')?.scrollIntoView({block:'start',behavior:'smooth'}));}catch(e){toast(e.message);load.disabled=false;}});list.append(el('article',{class:'card template-row'},el('div',{},el('h2',{},t.name),el('p',{class:'subtle'},'Saved '+new Date(t.updated_utc).toLocaleString()+(t.device_only?' · This desktop only':t.id.startsWith('sync:')?' · Encrypted sync':''))),el('div',{class:'family-actions'},load,button('Delete','outline',async()=>{if(!confirm('Delete template “'+t.name+'”?'))return;try{await api('/api/templates/delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:t.id,revision:t.revision})});refresh();}catch(e){toast(e.message);}}))));}}).catch(e=>{list.textContent=e.message;list.classList.add('error-banner');});return page;}
async function openWorkflow(c,id){const row=await(await c.api('/api/transaction?id='+encodeURIComponent(id))).json();if(row.completed||row.cancelled)throw Error('This transaction is closed. Use Transaction Templates to start another plan.');begin(c.scope,{diagram:row.diagram});const d=drafts.get(c.scope);d.wallets=row.wallets;d.loaded=true;d.stage2=row;d.estimate=row.estimate;d.scrollStage2=true;return row;}
function notificationTime(stamp){const d=new Date(stamp);if(!Number.isFinite(d.getTime()))return 'Date unavailable';const pad=n=>String(n).padStart(2,'0');return pad(d.getUTCDate())+'/'+pad(d.getUTCMonth()+1)+'/'+d.getUTCFullYear()+' '+pad(d.getUTCHours())+':'+pad(d.getUTCMinutes())+':'+pad(d.getUTCSeconds())+' UTC';}
function notificationsView(c){const {el,button}=c;const page=el('section',{},el('p',{class:'eyebrow'},'YOUR ACTIONS'),el('h1',{},'Notifications'));if(!c.notifications.length)page.append(el('p',{class:'intro'},'No notifications.'));for(const n of c.notifications){const text=notificationTime(n.created_utc)+' - '+n.text;page.append(el('article',{class:'card notification-card'+(' notification-warning '+(n.severity==='red'?'overdue':n.severity==='green'?'notification-success':''))+(n.kind==='message'?' user-message-notice':''),'data-notice-id':n.id},n.kind==='message'?el('p',{class:'notification-message'},text):button(text,'notification-open',()=>['node_unavailable','run_freshness','node_conflict','vault_spend_warning','archive_outcome'].includes(n.kind)?c.navigate(n.target):n.kind==='bitaroo_warning'?c.ownership():c.navigate('ownership'),'bell'),n.completed?el('p',{class:'subtle'},'This transaction is complete.'):n.cancelled?el('p',{class:'subtle'},n.cancel_reason==='cancelled'?'This transaction was cancelled.':'This transaction was reopened for editing.'):null,(n.kind==='node_conflict'||n.kind==='bitaroo_warning')?null:el('button',{type:'button',class:'notification-delete','aria-label':'Delete notification',disabled:n.dismissible===false,title:n.dismissible===false?'Refresh the relevant process to remove this notification.':'Delete notification',onclick:()=>c.remove(n.id)},'×')));}return page;}
function signingRequestText(wallet,hasOptions){
 const request=wallet.request;
 if(request?.state==='denied')return 'Declined on the Agent. Clear that local denial before an explicit retry.';
 if(request?.state==='error')return 'Agent reported an error or an uncertain outcome. Inspect it locally before an explicit retry.';
 if(request?.state==='pending')return 'Request sent — review its status on the Agent before sending another.';
 if(request?.state==='complete')return 'Signature returned; select another distinct signing key if the threshold is incomplete.';
 return hasOptions?'Not requested — select this card to request signing':'Needs a synchronised private-key wallet and Agent partial-signing support';
}
function feeReviewControl(el,estimate,edges,changed){
 const review=V.feeReview(estimate,edges),check=el('input',{type:'checkbox','aria-label':'Acknowledge unusually high network fee'}),node=el('section',{class:review.required?'fee-review warning':'fee-review'},el('strong',{},'Total network fee: '+review.total_sats+' sats'),el('p',{},(review.percent?review.percent+'% of planned payments · ':'')+review.rate+' sats/vB'));
 if(review.required){node.append(el('p',{},review.reason+' This is a review warning, not a limit.'),el('label',{},check,' I have reviewed this network fee and want to continue.'));check.addEventListener('change',changed);}
 return {node,accepted:()=>!review.required||check.checked===true};
}
function view(c){const {el,button,icon,btc,cash,api,toast}=c;let d=drafts.get(c.scope);if(!d)return el('p',{},'Create or load a transaction template first.');
const page=el('section',{id:'builder-plan',class:'builder-page'},el('p',{class:'eyebrow'},'PLAN TOGETHER'),el('h2',{},c.calculationOnly?'Plan your salary':'Construct your transaction'),el('div',{class:'builder-stage'},el('strong',{id:'builder-stage-one-label'},c.calculationOnly?'Salary diagram':c.privateDraft?'Stage 2 of 3':'Stage 2'),el('span',{},'Choose wallets and connect the proposed payments')));
const vaultWarning=el('p',{class:'notification-card notification-warning',role:'status',hidden:true});page.append(vaultWarning);
const help=el('p',{class:'intro'},'Add wallets, then drag the centre of each card to arrange it. Click a card’s edge to start sending, then click its destination. Click the source again or press Escape to cancel. Click a line to enter an amount or fee contribution. Click either connection dot to remove the payment.');
const select=el('select',{id:'builder-wallet','aria-label':'Wallet or exchange to add'}),add=button('Add to diagram','primary',async()=>{let w=d.wallets?.find(w=>w.id===select.value);if(!w||w.catalogueIssue)return;try{if(d.nodes.some(n=>n.id===w.id)){if(c.privateDraft)throw Error('Adding a new receiving address requires a supported Desktop preparation workflow.');if(w.kind!=='descriptor'||copies(w.id)>=2)throw Error('Only two cards for the same Bitcoin wallet can be added.');await c.workspace?.flush();w=await(await api('/api/builder/new-address',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({wallet_id:w.id})})).json();if(w.error)throw Error(w.error);d.wallets.push(w);}const i=d.nodes.filter(n=>n.id!==FEE_ID).length;d.nodes.push({id:w.id,x:50+(i%3)*350,y:55+Math.floor(i/3)*235});draw();options();}catch(e){toast(e.message);}},'plus');add.id='builder-add';add.disabled=true;
const status=el('p',{class:'builder-status',role:'status'},'Loading your wallets…'),scroll=el('div',{class:'builder-scroll',tabindex:0,'aria-label':'Transaction planning diagram. Scroll to explore the canvas.'}),canvas=el('div',{class:'builder-canvas'}),svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('class','builder-lines');svg.setAttribute('role','group');svg.setAttribute('aria-label','Proposed payments');canvas.append(svg);scroll.append(canvas);
let defs=document.createElementNS(svg.namespaceURI,'defs'),marker=document.createElementNS(svg.namespaceURI,'marker');const markerId='builder-arrow-'+(++serial);marker.id=markerId;for(const [k,v]of Object.entries({viewBox:'0 0 10 10',refX:9,refY:5,markerWidth:7,markerHeight:7,orient:'auto-start-reverse'}))marker.setAttribute(k,v);const arrow=document.createElementNS(svg.namespaceURI,'path');arrow.setAttribute('d','M 0 0 L 10 5 L 0 10 Z');arrow.setAttribute('fill','#567b60');marker.append(arrow);defs.append(marker);svg.append(defs);
const nodesLayer=el('div',{class:'builder-nodes'});canvas.append(nodesLayer);let pointer=null,editor=null,activeEdge=null,originalEdges=null;cancelConnection=()=>{if(page.isConnected){closeEditor();d.pending=null;draw();}};outsideEditor=e=>{if(page.isConnected&&editor&&!editor.contains(e.target)&&!e.target.closest('[data-edit-edge]'))closeEditor();};
const feeNotice=el('p',{class:'fee-review-notice',role:'status',hidden:true});
const nextButton=button('Next','primary',prepareTransaction,'arrow');nextButton.id='builder-next';nextButton.disabled=true;const nextStatus=el('span',{class:'subtle',role:'status'});
function privateNextReason(){
 if(privateStage)return '';
 if(!WallabyDesktop.workflowReady())return 'Connect to Wallaby Dashboard 37 or later with a ready signing node.';
 if(editor)return 'Finish or cancel the current edit.';
 return WallabyDesktopWorkflow.reason(d,wallet);
}
let privateStage=null;
function refreshNext(){if(page.isConnected)syncNext();}
if(c.privateDraft){
 window.addEventListener('wallaby-desktop-preparation-ready',refreshNext);
 const observer=new MutationObserver(()=>{
  if(page.isConnected||privateStage?.node.isConnected)return;
  observer.disconnect();
  window.removeEventListener('wallaby-desktop-preparation-ready',refreshNext);
 });
 observer.observe(document.body,{childList:true,subtree:true});
}
function syncNext(){if(c.calculationOnly)return;
 if(c.privateDraft){
  const reason=privateNextReason();
  nextButton.disabled=!!reason;
  nextButton.title=reason;
  nextStatus.textContent=reason||(privateStage?'Open the existing transaction review.':'Next shares the payment amounts or maximum choices, receiving scripts, funding wallet IDs and fee preferences with Wallaby Dashboard.');
  return;
 }
 let reason=editor?'Apply or cancel the current edit first.':!d.edges.some(e=>e.to!==FEE_ID&&BigInt(e.amount_sats||'0')>0n)?'Add at least one Bitcoin payment to a wallet or exchange.':!d.edges.some(e=>e.to===FEE_ID&&V.positiveFee(e.fee_rate))?'Add a positive Network Fee contribution.':d.estimatePending?'Checking confirmed funds and estimating the fee…':d.estimateError||d.estimate?.validation_message||'Refresh the fee estimate to check the plan.';const valid=!editor&&!d.estimatePending&&!d.estimateError&&d.estimate?.can_continue===true,ready=!d.stage2&&!d.preparing&&valid;if(!c.privateDraft)nextButton.disabled=!ready;const count=stageCount(c.scope);page.querySelector('#builder-stage-one-label').textContent='Stage 2'+(count?' of '+count:'');const templateLabel=document.getElementById('builder-template-stage-label');if(templateLabel)templateLabel.textContent='Stage 1'+(count?' of '+count:'')+' - Transaction Templates';if(c.privateDraft)return;nextButton.title=reason;nextStatus.textContent=d.stage2?'Unsigned transaction prepared below.':d.preparing?'Preparing the unsigned transaction for local Agent signing…':ready?'Plan checked. Continue to prepare the unsigned PSBT.':reason;}
function wallet(n){return n.id===FEE_ID?feeWallet:d.wallets?.find(w=>w.id===n.id)||{id:n.id,name:n.id.startsWith('receive-')?'Unresolved receiving address':'Unavailable wallet',kind:'unavailable',colour:'neutral',owner:'Unavailable',btc:null,aud:null,address:null,can_send:false,can_receive:false};}
function colours(id){if(id===FEE_ID&&d.edges.some(e=>V.positiveFee(e.fee_rate)))return ' transaction-receiver';if(!d.edges.some(V.hasData))return id===FEE_ID?' fee-idle':'';const edges=d.edges.filter(V.hasData),out=edges.some(e=>e.from===id),into=edges.some(e=>e.to===id);return out&&into?' transaction-both':out?' transaction-sender':into?' transaction-receiver':' transaction-inactive';}
function copies(id){return d.nodes.filter(n=>n.id===id||wallet(n).base_wallet_id===id).length;}
function options(){
 const available=(d.wallets||[]).filter(w=>!w.new_address&&copies(w.id)<(!c.privateDraft&&w.kind==='descriptor'?2:1));
 select.replaceChildren(...available.map(w=>el('option',{value:w.id,disabled:w.catalogueIssue?true:null},
  w.name+' · '+w.owner+(w.catalogueIssue==='Multiple resources share this name and owner'?' · Name is ambiguous':''))));
 if(!available.length)select.append(el('option',{},d.ambiguousResources?'Resources with duplicate routing IDs are unavailable':'All available wallets are on the diagram'));
 else if(d.ambiguousResources)select.append(el('option',{disabled:true},'Some records have duplicate routing IDs'));
 select.disabled=!available.length;
 add.disabled=!available.some(w=>!w.catalogueIssue);
}


function role(id){const sending=d.pending===id||d.edges.some(e=>e.from===id),receiving=d.edges.some(e=>e.to===id);return sending&&receiving?'both':sending?'sender':receiving?'receiver':'neutral';}
const preview=c.privateDraft?WallabyDesktopPreview.controller({
 page,api:c.preview,wallet,read:()=>d.edges,
 commit:result=>{d.privateEstimate=result;draw();},
 refreshEditor:()=>editor?._privatePreview?.()
}):null;
requestAnimationFrame(()=>preview?.start());
function setStatus(text){if(c.privateDraft){
 status.textContent=text||WallabyDesktopPreview.describe(d.privateEstimate,{name:id=>wallet({id}).name});
 return;
}if(c.calculationOnly){status.textContent=text||d.edges.filter(V.hasData).length+(c.privateDraft?' planned connections · funds and network fee unverified':' planned connections · calculation only');return;}const check=V.feeReview(d.estimate,d.edges);feeNotice.hidden=!d.estimate||!check.required;feeNotice.textContent=check.required?'Fee review: '+check.total_sats+' sats'+(check.percent?' · '+check.percent+'% of payments':'')+'. '+check.reason+' Review the exact fee before requesting Agent signatures.':'';status.textContent=text||(d.estimatePending?'Estimating the combined fee from confirmed unspent outputs…':d.estimateError?'Fee estimate unavailable: '+d.estimateError:d.estimate?'Estimated network fee: '+btc(V.btcValue(d.estimate.total_fee_sats))+' · '+d.estimate.vbytes+' vB · combined contribution '+d.estimate.combined_rate+' sats/vB. ':'')||(d.pending?'Choose a receiving wallet. Click the source again to cancel.':d.edges.length?d.edges.length+' proposed payment'+(d.edges.length===1?'':'s')+'.':'Add a wallet to start your diagram.');}
d.refreshView=()=>{if(page.isConnected)draw();};
function updateEstimate(){
 if(c.readOnly)return;
 if(c.privateDraft){d.privateEstimate=null;draw();void preview.update();return;}
 if(c.calculationOnly){d.estimate=null;d.estimateError='';d.estimatePending=false;draw();return;}
 if(d.stage2||d.preparing)return;
 d.estimate=null;d.estimateError='';d.estimatePending=false;const sequence=d.estimateSequence=(d.estimateSequence||0)+1;
 const edges=d.edges.filter(e=>V.hasData(e)||editor&&e===activeEdge).map(e=>({from:e.from,to:e.to,amount_sats:e.amount_sats||'0',fee_rate:e.fee_rate||'0',max:!!e.max}));
 if(!edges.some(e=>V.positiveFee(e.fee_rate)||e.max)){draw();return;}
 d.estimatePending=true;editor?._pendingMaximum?.();draw();
 api(d.imported?'/api/builder/vault-estimate':editor?'/api/builder/preview':'/api/builder/estimate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d.imported?{export_id:d.imported.id,diagram:{nodes:d.nodes,edges}}:{edges,...(editor&&activeEdge?{preview_target:{from:activeEdge.from,to:activeEdge.to}}:{})})}).then(r=>r.json()).then(result=>{if(result.error)throw Error(result.error);if(sequence!==d.estimateSequence)return;d.estimate=result;for(const adjusted of result.preview_adjustments||[]){const edge=d.edges.find(e=>e.from===adjusted.from&&e.to===adjusted.to);if(edge){Object.assign(edge,{max:true,amount_sats:adjusted.amount_sats});if(editor&&activeEdge===edge){editor.querySelector('[name=send-maximum]').checked=true;editor._toggleMaximum?.();}}}for(const e of d.edges)if(e.max&&result.maximum_amounts?.[e.from]!==undefined)e.amount_sats=result.maximum_amounts[e.from];if(editor&&activeEdge){editor._syncAmount?.(activeEdge.amount_sats);if(editor.dataset.clamp==='1'&&!activeEdge.max){delete editor.dataset.clamp;}}d.estimatePending=false;if(editor?.dataset.applyWhenReady==='1'){delete editor.dataset.applyWhenReady;closeEditor(true);updateEstimate();return;}d.refreshView?.();for(const [source,a] of Object.entries(result.availability||{})){if(BigInt(a.locked_sats||'0')<=0n||d.edges.some(e=>e.from===source&&e.max))continue;const sent=d.edges.filter(e=>e.from===source&&e.to!==FEE_ID).reduce((n,e)=>n+BigInt(e.amount_sats||'0'),0n),fee=result.wallet_fees_sats?.[source]||'0';if(sent>0n&&sent+BigInt(fee)>=BigInt(a.available_sats))spendability(source,'amount',String(sent),fee).catch(e=>toast(e.message));}}).catch(error=>{if(sequence!==d.estimateSequence)return;d.estimatePending=false;d.estimateError=error.message;if(editor)editor.setAttribute('aria-busy','false');d.refreshView?.();if(error.message.includes('awaiting local Agent approval'))setTimeout(()=>{if(page.isConnected&&!editor&&!d.stage2)updateEstimate();},5000);});
}
function shownBalance(w){
 if(c.privateDraft){
  const result=d.privateEstimate,active=d.edges.some(e=>V.hasData(e)&&(e.from===w.id||e.to===w.id));
  if(w.btc===null)return {amount:'Balance unavailable',aud:'',caption:'Current balance'};
  try{
   const before=V.bitcoinPipe(V.balanceSats(w.btc));
   if(!active)return {amount:before,aud:w.aud===null?'':cash(w.aud),caption:w.owner};
   const sats=V.walletProjection(w.id,w.btc,d.edges,result);
   if(sats===null)return {amount:'Maximum unavailable',aud:'',before,caption:'Current balance shown below'};
   const amount=V.btcValue(sats),price=d.price?.aud_per_btc;
   return {amount:V.bitcoinPipe(sats),aud:price?cash(Number(amount)*Number(price)):'',
    before,caption:result?.state==='ready'?'Projected after transaction':'Projected before fees',negative:BigInt(sats)<0n};
  }catch{return {amount:'Projection unavailable',aud:'',caption:'Balance unavailable'};}
 }
 if((d.estimatePending||d.estimateError)&&d.edges.some(e=>e.max&&(e.from===w.id||e.to===w.id)))return {amount:d.estimatePending?'Calculating maximum…':'Maximum unavailable',aud:'',caption:c.privateDraft?'Maximum to be verified before preparation':'After transaction · verifying available funds'};
 if(w.new_address&&!d.edges.some(e=>e.to===w.id&&V.hasData(e)))return {amount:'New Address',aud:'',caption:w.owner};
 if(w.btc===null)return {amount:'Balance unavailable',aud:'AUD value unavailable',caption:'Current balance'};
 const active=d.edges.filter(V.hasData).some(e=>e.from===w.id||e.to===w.id);if(!active)return {amount:btc(w.btc),aud:w.aud===null?'AUD value unavailable':cash(w.aud),caption:w.owner};
 try{const confirmed=d.estimate?.confirmed_balances_sats?.[w.id],base=confirmed!==undefined?V.btcValue(confirmed):w.btc;const sats=V.projection(w.id,base,d.edges,d.estimate?.wallet_fees_sats),amount=V.btcValue(sats);const price=d.price?.aud_per_btc||(Number(w.btc)>0&&w.aud!==null?Number(w.aud)/Number(w.btc):null);return {amount:btc(amount),aud:price?cash(Number(amount)*Number(price)):'AUD value unavailable',before:btc(base),confirmed:confirmed!==undefined,caption:d.estimate?'After transaction · estimate':d.estimatePending?'After payments · estimating fee':d.estimateError?'After payments · fee unavailable':d.edges.some(e=>V.positiveFee(e.fee_rate))?'After payments · fee pending':'After planned payments',negative:BigInt(sats)<0n};}catch{return {amount:'Balance unavailable',aud:'AUD value unavailable',caption:w.owner};}
}
function lockedCard(id){return id!==FEE_ID&&!!d.imported?.diagram.nodes.some(n=>n.id===id);}
function lockedEdge(edge){return !!d.imported?.diagram.edges.some(e=>e.from===edge.from&&e.to===edge.to);}
function showVaultWarning(result){if(!result.notice)return;vaultWarning.hidden=false;vaultWarning.textContent=notificationTime(result.notice.created_utc)+' - '+result.notice.text;}
async function spendability(source,action,amount='0',reserved='0'){
 const result=await(await api('/api/builder/spendability',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({source,action,amount_sats:amount,reserved_sats:reserved})})).json();if(result.error)throw Error(result.error);if(page.isConnected){(d.availability||={})[source]=result;showVaultWarning(result);}return result;
}
async function choose(id){
 if(d.checkingConnection)return;
 if(lockedCard(id)||d.stage2||d.preparing)return;if(editor)closeEditor();
 const w=wallet({id});
 if(d.pending===id){d.pending=null;draw();return;}
 if(d.pending){if(!w.can_receive){setStatus('No verified receiving address is available for this wallet. Choose another destination.');return;}if(d.edges.some(e=>e.from===d.pending&&e.to===id)){setStatus('This proposed payment already exists.');return;}if(!c.calculationOnly&&!c.privateDraft){const source=d.pending;d.checkingConnection=true;setStatus('Checking available funds and vault restrictions…');try{const result=await spendability(source,'connection');if(!page.isConnected||d.pending!==source)return;if(result.blocked){d.pending=null;draw();return;}}catch(e){setStatus('Unable to verify available funds: '+e.message);return;}finally{d.checkingConnection=false;}}d.edges.push({id:'payment-'+(++serial),from:d.pending,to:id,amount_sats:'0',fee_rate:'0'});d.pending=null;draw();return;}
 if(!w.can_send){setStatus('Only descriptor wallets can send. Start from a descriptor wallet’s edge.');return;}
 d.pending=id;draw();
}
function endpoint(a,b){return V.diagramEndpoint(a,b);}
function path(a,b){return V.diagramPath(a,b);}
function line(a,b,cls){const p=document.createElementNS(svg.namespaceURI,'path');p.setAttribute('d',path(a,b));p.setAttribute('class',cls);p.setAttribute('marker-end','url(#'+markerId+')');p.setAttribute('aria-hidden','true');svg.append(p);return p;}
function drawLines(){svg.replaceChildren(defs);arrow.setAttribute('fill','#567b60');if(!defs.querySelector('#'+markerId+'-red')){const red=marker.cloneNode(true);red.id=markerId+'-red';red.querySelector('path').setAttribute('fill','#b74742');defs.append(red);}for(const n of canvas.querySelectorAll('.builder-dot,.builder-edge-label'))n.remove();
 for(const {edge:e,from,to,a,b} of V.diagramRoutes(d.nodes,d.edges)){
 const curve=line(a,b,'builder-link'+(V.hasData(e)?' configured':'')+(lockedEdge(e)?' vault-immutable-link':'')),hit=document.createElementNS(svg.namespaceURI,'path');hit.setAttribute('d',curve.getAttribute('d'));hit.setAttribute('class','builder-line-hit');hit.setAttribute('data-edit-edge',e.id);hit.setAttribute('tabindex','0');hit.setAttribute('role','button');hit.setAttribute('aria-label',(e.to===FEE_ID?'Edit fee contribution from ':'Edit Bitcoin amount from ')+wallet(from).name+' to '+wallet(to).name);const midpoint=curve.getPointAtLength(curve.getTotalLength()/2);hit.addEventListener('click',ev=>{ev.stopPropagation();openEditor(e,midpoint);});hit.addEventListener('keydown',ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();openEditor(e,midpoint);}});svg.append(hit);if(lockedEdge(e))curve.setAttribute('marker-end','url(#'+markerId+'-red)');
 if(V.hasData(e)){const labelY=Math.hypot(a.x-b.x,a.y-b.y)<200?Math.max(16,Math.min(from.y,to.y)-25):midpoint.y;if(labelY!==midpoint.y){const leader=document.createElementNS(svg.namespaceURI,'line');for(const [key,value]of Object.entries({x1:midpoint.x,x2:midpoint.x,y1:labelY+20,y2:midpoint.y}))leader.setAttribute(key,value);leader.setAttribute('class','builder-label-leader');leader.setAttribute('aria-hidden','true');svg.append(leader);}const values=[];if(e.max&&c.privateDraft)values.push(d.privateEstimate?.maximums?.[e.from]!==undefined
  ?'Maximum · '+WallabyDesktopPreview.amount(d.privateEstimate.maximums[e.from]):'Maximum');
 else if(e.max)values.push(d.estimateError?'Maximum unavailable':d.estimatePending?'Maximum · calculating…':'Maximum');if(BigInt(e.amount_sats||'0')&&!(c.privateDraft&&e.max)&&(!e.max||!d.estimatePending&&!d.estimateError))values.push(btc(V.btcValue(e.amount_sats)));if(V.positiveFee(e.fee_rate))values.push(e.fee_rate+' sats/vB');canvas.append(el('button',{type:'button',class:'builder-edge-label','data-edit-edge':e.id,style:'left:'+midpoint.x+'px;top:'+labelY+'px',onclick:ev=>{ev.stopPropagation();openEditor(e,midpoint);}},...values.map(t=>el('span',{},t))));}
 for(const [side,p]of [['source',a],['destination',b]])canvas.append(el('button',{type:'button',class:'builder-dot','data-edge':e.id,'data-side':side,style:'left:'+p.x+'px;top:'+p.y+'px','aria-label':'Remove proposed payment from '+wallet(from).name+' to '+wallet(to).name,onclick:ev=>{ev.stopPropagation();if(activeEdge?.id===e.id)closeEditor();d.edges=d.edges.filter(x=>x.id!==e.id);updateEstimate();}},''));
 }
 if(d.pending&&pointer){const n=d.nodes.find(n=>n.id===d.pending),a=endpoint(n,{x:pointer.x-145,y:pointer.y-89});line(a,{x:pointer.x,y:pointer.y,vx:-a.vx,vy:-a.vy},'builder-preview');}
}
function draw(){if(!editor)persist(c);nodesLayer.replaceChildren();canvas.style.width=Math.max(1080,...d.nodes.map(n=>n.x+360))+'px';canvas.style.height=Math.max(620,...d.nodes.map(n=>n.y+235))+'px';
 for(const n of d.nodes){const w=wallet(n);if(!w)continue;const r=role(n.id),card=el('article',{class:'builder-card colour-'+w.colour+' role-'+r+colours(n.id)+(d.pending===n.id?' pending':''),'data-wallet-id':n.id,style:'left:'+n.x+'px;top:'+n.y+'px',tabindex:0,'aria-label':w.name+' · '+r,...(w.kind==='network_fee'?{}:{title:'Owner: '+w.owner})},el('div',{class:'builder-card-heading'},icon(w.kind==='network_fee'?'fee':w.kind==='bitaroo'?'exchange':'wallet'),...(w.has_vault?[icon('vault')]:[]),...(w.multisig?.length?[icon('multisig')]:[]),...(w.disc_only?[icon('disc')]:[]),el('strong',{},w.name)));
 if(c.privateDraft&&w.kind==='network_fee'&&d.privateEstimate?.fee_sats!==undefined&&d.privateEstimate.state!=='fee_needed'){
  card.append(el('span',{class:'builder-owner'},'Provisional network fee'),
   el('span',{class:'builder-amount'},WallabyDesktopPreview.amount(d.privateEstimate.fee_sats)),
   el('span',{class:'builder-detail'},d.privateEstimate.vbytes?d.privateEstimate.vbytes+' vB':'Based on current funding estimate'));
 }
 else if((c.calculationOnly||c.privateDraft)&&w.kind==='network_fee'){const scale=100000000n,total=d.edges.reduce((sum,e)=>sum+BigInt((String(e.fee_rate||'0').split('.')[0]||'0'))*scale+BigInt((String(e.fee_rate||'0').split('.')[1]||'').padEnd(8,'0')),0n);card.append(el('span',{class:'builder-owner'},'Combined fee contribution'),el('span',{class:'builder-amount'},V.btcValue(total).replace(/\.?0+$/,'')+' sats/vB'),el('span',{class:'builder-detail'},'Transaction size not defined'));}
 else if(w.kind==='network_fee'&&d.edges.some(e=>V.positiveFee(e.fee_rate)||e.to===FEE_ID&&V.hasData(e))){card.append(el('span',{class:'builder-owner'},d.estimate?'Estimated network fee':'Network fee contributions'),el('span',{class:'builder-amount'},d.estimate?btc(V.btcValue(d.estimate.total_fee_sats)):d.estimatePending?'Estimating…':d.estimateError?'Fee unavailable':'Fee estimate pending'),el('span',{class:'builder-detail'},d.estimate?d.estimate.combined_rate+' sats/vB · '+d.estimate.vbytes+' vB':'Combined transaction fee'));}
 else if(w.kind!=='network_fee'&&(r!=='neutral'||w.new_address)){const shown=shownBalance(w);card.append(el('span',{class:'builder-owner'},shown.caption),el('span',{class:'builder-amount'+(shown.negative?' overdrawn':'')},shown.amount),el('span',{class:'builder-detail'},r==='sender'?shown.aud:w.address||'Receiving address unavailable'));if(shown.before)card.append(el('span',{class:'builder-before'},(shown.confirmed?'Confirmed ':'Current ')+shown.before));if(shown.negative)card.append(el('span',{class:'builder-before overdrawn'},'Insufficient balance'));}
 const edge=el('button',{class:'builder-connect',type:'button','aria-label':'Connect from '+w.name,onclick:e=>{e.stopPropagation();choose(n.id);}},'');card.append(edge);if(n.id!==FEE_ID&&!lockedCard(n.id))card.append(el('button',{class:'builder-remove',type:'button','aria-label':'Remove '+w.name+' from diagram',onclick:e=>{e.stopPropagation();if(activeEdge&&(activeEdge.from===n.id||activeEdge.to===n.id))closeEditor();const base=w.base_wallet_id||w.id,related=d.nodes.filter(x=>x.id===base||wallet(x).base_wallet_id===base),hadLines=d.edges.some(e=>related.some(x=>x.id===e.from||x.id===e.to));d.nodes=d.nodes.filter(x=>x.id!==n.id);d.edges=d.edges.filter(x=>x.from!==n.id&&x.to!==n.id);const remaining=d.nodes.filter(x=>x.id===base||wallet(x).base_wallet_id===base);if(!hadLines&&remaining.length===1&&wallet(remaining[0]).new_address)remaining[0].id=base;if(d.pending===n.id)d.pending=null;updateEstimate();options();}},'×'));
 let drag=null;card.addEventListener('pointerdown',e=>{if(d.stage2||d.preparing||e.button!==0||e.target.closest('button'))return;if(d.pending){choose(n.id);return;}drag={x:e.clientX,y:e.clientY,nx:n.x,ny:n.y,moved:false};card.setPointerCapture(e.pointerId);});
 card.addEventListener('pointermove',e=>{if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(Math.hypot(dx,dy)>4)drag.moved=true;if(!drag.moved)return;n.x=Math.max(20,Math.round(drag.nx+dx));n.y=Math.max(20,Math.round(drag.ny+dy));card.style.left=n.x+'px';card.style.top=n.y+'px';canvas.style.width=Math.max(canvas.clientWidth,n.x+340)+'px';canvas.style.height=Math.max(canvas.clientHeight,n.y+220)+'px';drawLines();});
 card.addEventListener('pointerup',()=>{drag=null;persist(c);});card.addEventListener('pointercancel',()=>{drag=null;persist(c);});card.addEventListener('keydown',e=>{if(d.stage2||d.preparing||e.target!==card)return;if(e.key==='Enter'||e.key===' '){e.preventDefault();choose(n.id);}if(e.key.startsWith('Arrow')){e.preventDefault();const step=e.shiftKey?30:10;n.x=Math.max(20,n.x+({ArrowLeft:-step,ArrowRight:step}[e.key]||0));n.y=Math.max(20,n.y+({ArrowUp:-step,ArrowDown:step}[e.key]||0));draw();Array.from(nodesLayer.children).find(x=>x.dataset.walletId===n.id)?.focus();}});nodesLayer.append(card);
 }
 drawLines();setStatus();syncNext();if(d.stage2)freezePlan();if(d.imported){for(const n of d.nodes)if(lockedCard(n.id))Array.from(nodesLayer.children).find(card=>card.dataset.walletId===n.id)?.querySelector('.builder-connect')?.setAttribute('disabled','');for(const e of d.edges)if(lockedEdge(e)){for(const control of canvas.querySelectorAll('[data-edge="'+e.id+'"],[data-edit-edge="'+e.id+'"]')){control.disabled=true;control.style.pointerEvents='none';control.setAttribute('tabindex','-1');}}}}
function closeEditor(keep=false){keep=keep===true;const changed=!!originalEdges;if(!keep&&originalEdges){for(const edge of d.edges){const original=originalEdges.find(e=>e.id===edge.id);if(!original)continue;for(const key of ['amount_sats','fee_rate','max']){if(key in original)edge[key]=original[key];else delete edge[key];}}}editor?.remove();editor=null;activeEdge=null;originalEdges=null;syncNext();if(changed&&!keep)updateEstimate();}

function previewEditor(){
 if(!editor||!activeEdge||editor.dataset.audPending==='1')return false;
 try{const network=activeEdge.to===FEE_ID,maximum=!network&&editor.querySelector('[name=send-maximum]').checked;let amount=network?'0':maximum?activeEdge.amount_sats||'0':V.previewAmount(editor.querySelector('[name=amount-head]').value,editor.querySelector('[name=amount-tail]').value),fee=network?V.parseFee(editor.querySelector('[name=fee-rate]').value):'0';
 if(maximum&&d.edges.some(e=>e!==activeEdge&&e.from===activeEdge.from&&e.max))throw Error('Choose only one maximum payment per wallet.');
 if(!network&&!c.calculationOnly&&!c.privateDraft){if(editor.dataset.spendabilityPending)throw Error('Wait for the current available-funds check.');const a=d.availability?.[activeEdge.from];if(!a)throw Error('Available funds have not been verified.');if(a.blocked)throw Error('This vault is still locked.');const reserved=d.edges.filter(e=>e!==activeEdge&&e.from===activeEdge.from&&e.to!==FEE_ID).reduce((n,e)=>n+BigInt(e.amount_sats||'0'),0n),limit=BigInt(a.available_sats)>reserved?BigInt(a.available_sats)-reserved:0n;if(!maximum&&BigInt(amount)>limit){amount=String(limit);editor._syncAmount?.(amount);editor.dataset.clamp='1';}}
 activeEdge.max=maximum;activeEdge.amount_sats=amount;activeEdge.fee_rate=fee;editor._syncAmount?.(amount);editor.querySelector('.builder-editor-error').textContent='';updateEstimate();return true;
 }catch(error){if(editor)editor.querySelector('.builder-editor-error').textContent=error.message;return false;}
}
function commitEditor(){if(!editor)return true;if(editor.dataset.spendabilityPending||editor.dataset.audPending==='1')return previewEditor();if(d.estimatePending){editor.querySelector('.builder-editor-error').textContent='Wait for the current amount and fee estimate.';return false;}if(!previewEditor())return false;closeEditor(true);updateEstimate();return true;}

function openPrivateEditor(edge,point){
 d.editorDirty=()=>!!editor&&editor.dataset.changed==='1';
 const network=edge.to===FEE_ID,parts=V.amountParts(edge.amount_sats);
 const input=(name,label,value='',mode='decimal')=>el('input',{name,autocomplete:'off',autocorrect:'off',spellcheck:false,type:'text',inputMode:mode,'aria-label':label,value});
 const head=input('amount-head','Amount Bitcoin portion',parts.head),tail=input('amount-tail','Amount sats portion',parts.tail,'numeric');
 const rate=input('fee-rate','Fee sats per vbyte',edge.fee_rate==='0'?'':edge.fee_rate);
 const aud=input('amount-aud','Amount AUD'),maximum=el('input',{type:'checkbox',name:'send-maximum',checked:!!edge.max,'aria-label':'Send maximum'});
 const feedback=el('p',{class:'builder-editor-error',role:'alert'});
 const maximumStatus=el('p',{class:'subtle builder-editor-estimate',role:'status'},'Checking provisional funding…');
 const manual=el('div',{},el('label',{class:'builder-aud-input'},'AUD amount',aud),
  el('div',{class:'builder-pipe-input'},el('span',{},'₿'),head,el('span',{},'|'),tail,el('span',{},'sats')));
 const hint=el('p',{class:'subtle'},'Click outside to update the diagram. Press Escape to discard this edit.');
 const left=Math.max(15,Math.min(canvas.clientWidth-355,point.x-170)),top=Math.max(15,Math.min(canvas.clientHeight-230,point.y+20));
 const form=el('form',{class:'builder-edge-editor',role:'dialog','aria-label':network?'Network fee contribution':'Bitcoin payment amount',style:'left:'+left+'px;top:'+top+'px'},
  el('div',{class:'builder-editor-heading'},el('strong',{},wallet({id:edge.from}).name+' → '+wallet({id:edge.to}).name),
   el('button',{type:'button','aria-label':'Cancel editing',onclick:()=>closeEditor()},'×')),
  network?el('label',{},'Fee contribution',rate,' sats/vB'):el('div',{},manual,
   el('label',{class:'maximum-toggle'},maximum,'Send maximum')),
  maximumStatus,hint,feedback);
 form.addEventListener('input',()=>{form.dataset.changed='1';});
 const updateMaximum=()=>{
  head.disabled=tail.disabled=aud.disabled=maximum.checked;
  manual.hidden=maximum.checked;
  feedback.textContent='';
  recalculate();
 };
 let audEdited=false;
 function convertAud(){
  if(!audEdited||!aud.value.trim()||maximum.checked)return;
  const amount=V.amountParts(V.satsForAud(aud.value.trim(),d.price?.aud_per_btc));
  head.value=amount.head;tail.value=amount.tail;audEdited=false;
 }
 function staged(){
  const max=!network&&maximum.checked;
  return {max,amount_sats:network||max?'0':V.parseAmount(head.value,tail.value),
   fee_rate:network?V.parseFee(rate.value):'0'};
 }
 let sequence=0,previewTimer,expiryTimer;
 function recalculate(){
  clearTimeout(previewTimer);clearTimeout(expiryTimer);
  const index=++sequence;
  maximumStatus.textContent='Checking provisional funding…';
  previewTimer=setTimeout(async()=>{
   if(editor!==form||!form.isConnected)return;
   try{
    const values=staged();
    const result=await preview.calculate(d.edges.map(current=>current===edge?{...edge,...values}:current));
    if(index!==sequence||editor!==form)return;
    maximumStatus.textContent=(values.max&&result.maximums?.[edge.from]===undefined?'Exact maximum unavailable · ':'')+
     WallabyDesktopPreview.describe(result,{source:edge.from,name:id=>wallet({id}).name});
    if(result.valid_ms)expiryTimer=setTimeout(()=>{
     if(editor===form)maximumStatus.textContent='Funding data expired. Checking for a fresh snapshot…';
    },result.valid_ms);
   }catch(error){
    if(index===sequence&&editor===form)maximumStatus.textContent=error.message;
   }
  },80);
 }
 form._privatePreview=recalculate;
 function convertPreview(){try{convertAud();feedback.textContent='';recalculate();}catch(error){feedback.textContent=error.message;}}
 for(const input of [head,tail])input.addEventListener('input',()=>{aud.value='';audEdited=false;feedback.textContent='';recalculate();});
 rate.addEventListener('input',recalculate);
 aud.addEventListener('input',()=>{audEdited=true;convertPreview();});
 aud.addEventListener('change',()=>{audEdited=true;convertPreview();});
 maximum.addEventListener('change',updateMaximum);
 form.addEventListener('submit',event=>event.preventDefault());
 form.addEventListener('keydown',event=>{if(event.key==='Escape'){event.stopPropagation();closeEditor();}});
 editor=form;activeEdge=edge;canvas.append(form);
 updateMaximum();
 privateOutside=event=>{
  if(!page.isConnected||editor!==form||form.contains(event.target))return;
  try{
   convertAud();
   const values=staged();
   if(values.max&&d.edges.some(other=>other!==edge&&other.from===edge.from&&other.max))
    throw Error('Choose only one maximum payment per wallet.');
   Object.assign(edge,values);
   closeEditor(true);
   updateEstimate();
  }catch(error){
   event.preventDefault();event.stopImmediatePropagation();
   feedback.textContent=error.message;
  }
 };
 (network?rate:maximum.checked?maximum:head).focus();
}

function openEditor(edge,point){
 if(lockedEdge(edge))return;
 if(d.stage2||d.preparing)return;
 if(editor)closeEditor();
 if(c.privateDraft){openPrivateEditor(edge,point);return;}
 originalEdges=d.edges.map(e=>({...e}));activeEdge=edge;const network=edge.to===FEE_ID;const parts=V.amountParts(edge.amount_sats);const head=el('input',{name:'amount-head',type:'text',inputMode:'decimal','aria-label':'Amount Bitcoin portion',value:parts.head,maxLength:11}),tail=el('input',{name:'amount-tail',type:'text',inputMode:'numeric','aria-label':'Amount sats portion',value:parts.tail,maxLength:7}),fee=el('input',{name:'fee-rate',type:'text',inputMode:'decimal','aria-label':'Fee sats per vbyte',value:edge.fee_rate==='0'?'':edge.fee_rate,maxLength:21});
 const aud=el('input',{name:'amount-aud',type:'text',inputMode:'decimal','aria-label':'Amount AUD',placeholder:'Optional AUD amount'}),audInfo=el('small',{class:'builder-aud-quote',role:'status'});let audSequence=0,audTimer=null;
 const maximum=el('input',{type:'checkbox',name:'send-maximum',checked:!!edge.max,'aria-label':'Send maximum'});function toggleMaximum(){head.disabled=tail.disabled=aud.disabled=maximum.checked;if(maximum.checked){clearTimeout(audTimer);audSequence++;if(editor)editor.dataset.audPending='0';audInfo.textContent='';}}maximum.addEventListener('change',()=>{toggleMaximum();if(maximum.checked&&!c.calculationOnly&&!c.privateDraft)spendability(edge.from,'maximum').then(()=>{if(editor===form)previewEditor();}).catch(e=>toast(e.message));else previewEditor();});toggleMaximum();
 const left=Math.max(15,Math.min(canvas.clientWidth-355,point.x-170)),top=Math.max(15,Math.min(canvas.clientHeight-230,point.y+20));
 editor=el('form',{class:'builder-edge-editor',role:'dialog','aria-label':network?'Network fee contribution':'Bitcoin payment amount',style:'left:'+left+'px;top:'+top+'px'},el('div',{class:'builder-editor-heading'},el('strong',{},wallet({id:edge.from}).name+' → '+wallet({id:edge.to}).name),el('button',{type:'button','aria-label':'Cancel editing',onclick:closeEditor},'×')),!network?el('label',{class:'builder-aud-input'},'AUD amount',aud,audInfo):null,network?el('span',{class:'builder-fee-input'},fee,el('span',{},'sats/vB')):el('span',{class:'builder-pipe-input'},el('span',{},'₿'),head,el('span',{},'|'),tail,el('span',{},'sats')),!network&&!c.calculationOnly?el('label',{class:'maximum-toggle'},maximum,'Send maximum'):null,el('p',{class:'builder-editor-error',role:'alert'}),el('button',{type:'submit',class:'button small primary'},'Apply'));
 const form=editor;form._toggleMaximum=toggleMaximum;for(const input of [head,tail,fee,aud]){input.autocomplete='off';input.setAttribute('autocomplete','off');input.setAttribute('autocorrect','off');input.setAttribute('autocapitalize','off');input.spellcheck=false;}form.setAttribute('autocomplete','off');form._pendingMaximum=()=>{if(!maximum.checked)return;form.setAttribute('aria-busy','true');for(const input of [head,tail,...(form._audUsed?[aud]:[])]){input.value='';input.placeholder='Calculating maximum…';}};form._syncAmount=value=>{form.setAttribute('aria-busy','false');head.placeholder='';tail.placeholder='';aud.placeholder='Optional AUD amount';const parts=V.amountParts(value);head.value=parts.head;tail.value=parts.tail;if(form._audUsed&&form._quote){aud.value=V.audValue(value,form._quote);audInfo.textContent='≈ '+cash(aud.value)+' · BTC/AUD '+cash(form._quote)+' · '+form._quoteStamp;}};for(const input of [head,tail,fee])input.addEventListener('change',()=>previewEditor());
 if(!network&&!c.calculationOnly&&!c.privateDraft){form.dataset.spendabilityPending='1';spendability(edge.from,'inspect').then(result=>{if(editor!==form)return;delete form.dataset.spendabilityPending;if(result.blocked)form.querySelector('.builder-editor-error').textContent='This vault is still locked; its funds cannot be sent.';else if(maximum.checked)previewEditor();}).catch(error=>{if(editor===form){form.dataset.spendabilityPending='error';form.querySelector('.builder-editor-error').textContent='Available funds could not be verified: '+error.message;}});}

 const target=wallet({id:edge.to}),sameWallet=!network&&target.new_address&&target.base_wallet_id===edge.from;
 if(sameWallet&&!c.calculationOnly&&!c.privateDraft){const check=el('input',{type:'checkbox',checked:!!target.vault_destination,'aria-label':'Vault this new receiving address'});const label=el('label',{class:'maximum-toggle'},check,'Vault');editor.insertBefore(label,editor.querySelector('.builder-editor-error'));check.addEventListener('change',async()=>{check.checked=!!target.vault_destination;check.disabled=true;try{if(!commitEditor())return;persist(c);await c.workspace.flush();if(target.vault_destination){const state=await(await api('/api/builder/vault-state')).json();await c.workspace.mutate(async()=>{await api(state.workspace?'/api/builder/vault-cancel':'/api/builder/vault-remove',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({source:edge.from,target:edge.to})});});}else window.WallabyInlineVault.open({el,api,workspace:c.workspace,source:edge.from,target:edge.to,toast});}catch(e){toast(e.message);}finally{check.disabled=false;}});}


 async function convertAud(){clearTimeout(audTimer);if(editor!==form)return;const sequence=++audSequence;if(!aud.value.trim()){form.dataset.audPending='0';audInfo.textContent='';return;}form.dataset.audPending='1';audInfo.textContent='Looking up BTC/AUD…';try{
 const data=await(await api('/api/builder/aud-amount',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({aud:aud.value.trim(),ceiling_sats:d.availability?.[edge.from]?.available_sats})})).json();if(data.error)throw Error(data.error);if(editor!==form||sequence!==audSequence)return;const p=V.amountParts(data.sats);head.value=p.head;tail.value=p.tail;audInfo.textContent='≈ '+cash(data.estimated_aud)+' · BTC/AUD '+cash(data.quote.aud_per_btc)+' · '+data.quote.observed_utc+' · rounded';form.dataset.audPending='0';form._audUsed=true;form._quote=data.quote.aud_per_btc;form._quoteStamp=data.quote.observed_utc;if(data.limited_to_available){maximum.checked=true;toggleMaximum();}form._syncAmount(data.sats);if(data.limited_to_available)edge.amount_sats=data.sats;previewEditor();}catch(e){if(editor===form&&sequence===audSequence){audInfo.textContent=e.message;form.dataset.audPending='1';}}}
 aud.addEventListener('input',()=>{clearTimeout(audTimer);audSequence++;form.dataset.audPending=aud.value.trim()?'1':'0';audTimer=setTimeout(convertAud,600);});aud.addEventListener('change',convertAud);
 for(const input of [head,tail])input.addEventListener('input',()=>{clearTimeout(audTimer);audSequence++;aud.value='';form._audUsed=false;audInfo.textContent='';form.dataset.audPending='0';});
 editor.addEventListener('submit',ev=>{ev.preventDefault();if(!commitEditor()&&editor&&d.estimatePending)editor.dataset.applyWhenReady='1';});editor.addEventListener('keydown',ev=>{if(ev.key==='Enter'){ev.preventDefault();if(!commitEditor()&&editor&&d.estimatePending)editor.dataset.applyWhenReady='1';}if(ev.key==='Escape'){ev.stopPropagation();closeEditor();}});canvas.append(editor);syncNext();if(!network&&maximum.checked&&!c.privateDraft)form._pendingMaximum();const first=network?fee:head;if(first.disabled)maximum.focus();else{first.focus();first.select();}
}
canvas.addEventListener('pointermove',e=>{if(!d.pending)return;const r=canvas.getBoundingClientRect();pointer={x:e.clientX-r.left,y:e.clientY-r.top};drawLines();});canvas.addEventListener('keydown',e=>{if(e.key==='Escape'){d.pending=null;draw();}});
const templateTitle=el('p',{class:'template-title'},d.template?'Template: '+d.template.name:'Unsaved transaction template'),saveStatus=el('p',{class:'subtle',role:'status'}),nameInput=el('input',{type:'text',maxLength:100,required:true,'aria-label':'Template name',placeholder:'Template name'}),nameForm=el('form',{class:'template-name-form',hidden:true},nameInput,el('button',{class:'button primary',type:'submit'},'Save template'),button('Cancel','outline',()=>{nameForm.hidden=true;}));let saveAs=false,saving=false;
async function saveTemplate(asNew){if(d.nodes.some(n=>wallet({id:n.id}).vault_destination)){toast('Vault policies are specific to this build. Untick Vault before saving a reusable template.');return;}if(d.imported){toast('Imported vault intent cannot be saved as an editable template. Cancel this build before starting a different plan.');return;}if(saving)return;if(editor&&!commitEditor())return;const name=asNew?nameInput.value:d.template.name;saving=true;saveStatus.textContent='Saving…';try{const result=await(await api('/api/templates/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:asNew?null:d.template.id,revision:asNew?null:d.template.revision,name,diagram:{nodes:d.nodes.map(({id,x,y})=>({id,x,y})),edges:d.edges.map(({from,to,amount_sats,fee_rate,max})=>({from,to,amount_sats,fee_rate,...(max?{max:true}:{})}))}})})).json();d.template={id:result.id,name:result.name,revision:result.revision};d.savedDiagram=diagramKey(d);templateTitle.textContent='Template: '+result.name;nameForm.hidden=true;saveStatus.textContent='Template saved.';persist(c);}catch(e){saveStatus.textContent=e.message;}finally{saving=false;}}
function askName(asNew){if(editor&&!commitEditor())return;saveAs=asNew;nameInput.value=asNew?'':d.template?.name||'';nameForm.hidden=false;nameInput.focus();}
nameForm.addEventListener('submit',e=>{e.preventDefault();saveTemplate(saveAs||!d.template);});
if(!c.calculationOnly)page.append(templateTitle,el('div',{class:'family-actions'},button(c.privateDraft?'Save template':'Save','primary',()=>{if(d.template)saveTemplate(false);else askName(true);},'check'),button(c.privateDraft?'Save as new template':'Save as','outline',()=>askName(true))),nameForm,saveStatus);
page.append(help,...(!c.calculationOnly&&!c.privateDraft?[agentReceiver()]:[]),el('div',{class:'builder-toolbar'},el('label',{},'Wallet or exchange',select),add,...(!c.calculationOnly&&!c.privateDraft?[button('Refresh fee estimate','outline',updateEstimate,'refresh')]:[]),button('Cancel connection','outline',()=>{d.pending=null;draw();},'close')),status,scroll,el('p',{class:'subtle',hidden:!!c.calculationOnly||!!c.privateDraft},'Fee estimates use confirmed public UTXOs, conservative input/change sizes and one change output per funding wallet. Contributions add to the combined sats/vB rate. Final fees and change are checked when the transaction is built. Next constructs one unsigned PSBT for all sending wallets; signing is requested through the locally authorised Agent. Maximum uses all confirmed spendable Bitcoin and reserves that wallet’s share of the fee.'));
if(!c.calculationOnly)page.append(el('div',{class:'builder-next-actions'},feeNotice,nextStatus,nextButton));
if(!c.calculationOnly&&!c.privateDraft&&!d.stage2)page.append(window.WallabyInlineVault.progress({el,api,workspace:c.workspace,toast,onPending:pending=>{const changed=!!d.policyPending!==pending;d.policyPending=pending;if(changed){canvas.inert=pending;for(const control of page.querySelectorAll('button,input,select')){if(control.closest('.transaction-policy-progress'))continue;if(pending){control.dataset.beforePolicyDisabled=control.disabled?'1':'0';control.disabled=true;}else if('beforePolicyDisabled' in control.dataset){control.disabled=control.dataset.beforePolicyDisabled==='1';delete control.dataset.beforePolicyDisabled;}}d.preparing=pending;}syncNext();}}));
function agentReceiver(){
 const message=el('p',{class:'subtle',role:'status'},'Vault proposals sent by a connected Agent appear here automatically.');let timer=null,busy=false;
 async function receive(){clearTimeout(timer);if(busy||!page.isConnected||d.stage2||d.imported)return;busy=true;
 try{const result=await(await api('/api/builder/agent-lease',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({draft_id:d.draftId})})).json();if(!page.isConnected||d.stage2||d.imported)return;
 if(result.exports.length){const received=result.exports[0];if(d.edges.some(e=>received.diagram.nodes.some(n=>n.id!==FEE_ID&&(e.from===n.id||e.to===n.id)))){message.textContent='An Agent proposal overlaps a wallet already connected in this plan. Clear or start a new diagram to receive it.';return;}
 closeEditor();d.imported=received;d.nodes=[...d.nodes.filter(n=>!received.diagram.nodes.some(r=>r.id===n.id)),...received.diagram.nodes.map(n=>({...n}))];d.edges=[...d.edges,...received.diagram.edges.map(e=>({...e,id:'vault-'+(++serial)}))];d.wallets=[...new Map([...(d.wallets||[]),...received.wallets].map(w=>[w.id,w])).values()];d.loaded=true;d.estimate=received.estimate;d.estimatePending=false;d.estimateError='';d.estimateSequence=(d.estimateSequence||0)+1;d.pending=null;message.textContent='Verified vault proposal received. Its red connections are fixed.';options();updateEstimate();}
 }catch(e){message.textContent=e.message;}finally{busy=false;if(page.isConnected&&!d.stage2&&!d.imported)timer=setTimeout(receive,3000);}}
 setTimeout(receive,300);return message;
}
function showAgentSigning(row,jump){
 const section=el('section',{id:'builder-stage-two',class:'card builder-stage-two',tabindex:-1},el('div',{class:'builder-stage'},el('strong',{},'Stage 3 of 3'),el('span',{},'Agent signing and broadcast')),el('h2',{},'Authorise the transaction on each signing Agent'),el('p',{class:'subtle'},'Choose a connected signing node for each wallet. Review and authorise locally on that Agent; private keys and passphrases stay there.'));
 const feedback=el('p',{class:'signing-error',role:'alert'}),grid=el('div',{class:'signing-wallet-grid'}),widgets=new Map(),busy=new Set(),feeGuard=feeReviewControl(el,row.estimate,row.diagram.edges,()=>paint());
 for(const wallet of row.signing_wallets){const markers=el('span',{class:'ownership-icons'},icon('wallet'),...(wallet.multisig?.length?[icon('multisig')]:[]),...(wallet.disc_only?[icon('disc')]:[])),picker=el('select',{'aria-label':'Signing node for '+wallet.name}),state=el('span',{class:'signing-wallet-state'}),card=el('button',{type:'button',class:'signing-wallet agent-signing-card','aria-label':'Request signature for '+wallet.name,title:'Owner: '+wallet.owner,onclick:async()=>{if(card.disabled||!feeGuard.accepted())return;busy.add(wallet.id);paint();try{await api('/api/transaction/sign',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:row.id,wallet_id:wallet.id,node_id:(wallet.nodes||[]).find(n=>n.signer_id===picker.value)?.id,signer_id:picker.value})});feedback.textContent='Review and authorise on the selected Agent.';}catch(e){feedback.textContent=e.message;}finally{busy.delete(wallet.id);poll();}}},markers,el('strong',{},wallet.name),el('span',{},wallet.owner),state);picker.addEventListener('change',()=>{widgets.get(wallet.id).selectedSigner=picker.value;paint();});grid.append(el('div',{class:'agent-signing-slot'},picker,card));widgets.set(wallet.id,{picker,card,state,markers});}
 const combined=row.signing_wallets.length>1,broadcastLabel=combined?'Broadcast Combined PSBT':'Broadcast PSBT';
 const broadcastNode=el('select',{'aria-label':'Node to broadcast the PSBT automatically'}),broadcast=button(broadcastLabel,'primary',async()=>{if(broadcast.disabled||!feeGuard.accepted())return;broadcast.disabled=true;try{const result=await(await api('/api/transaction/broadcast',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:row.id,node_id:broadcastNode.value})})).json();feedback.textContent='PSBT sent to the Agent. Waiting for automatic broadcast confirmation.';if(c.onBroadcast)c.onBroadcast(result,row);else await poll();}catch(e){feedback.textContent=e.message;}finally{paint();}},'arrow');broadcast.id='builder-broadcast';
 const checking=el('p',{class:'signer-check-status subtle',role:'status'});const done=completeButton(row,feedback),cancel=cancelButton(row,feedback,'agent');section.append(feeGuard.node,button('Refresh signing accounts','outline',async()=>{try{await api('/api/transaction/disc-check',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:row.id})});feedback.textContent='';checking.textContent='Checking signers…';checking.hidden=false;await poll();}catch(e){feedback.textContent=e.message;}},'refresh'),checking,grid,el('p',{class:'subtle'},'Physical cosigner: open Disc Operations on the Agent, load the required encrypted disc accounts into its protected workspace, Wallaby Dashboard checks connected Agents automatically; use Refresh signing accounts to check again now. Review and sign on the Agent’s Authorise page. Never upload private backups or passphrases to Wallaby Dashboard.'),feedback,el('label',{},'Broadcast node',broadcastNode),el('div',{class:'builder-next-actions'},cancel,broadcast,done));page.append(section);freezePlan();
 function paint(){const check=row.signer_check||{active:false,nodes:[]};checking.textContent=check.active?'Checking signers… '+check.nodes.filter(n=>n.state!=='ready').map(n=>n.hostname+': '+(n.state==='checking'?'checking loaded discs':'Agent busy; retrying')).join(' · '):'Loaded disc signer check complete.';checking.hidden=!check.nodes.length;for(const wallet of row.signing_wallets){const w=widgets.get(wallet.id),chosen=w.selectedSigner||w.picker.value,options=wallet.nodes||[];w.markers.replaceChildren(icon('wallet'),...(wallet.multisig?.length?[icon('multisig')]:[]),...(wallet.disc_only?[icon('disc')]:[]));const optionSignature=JSON.stringify([options,options.length?false:!!row.signer_check?.active]);if(w.optionSignature!==optionSignature){w.picker.replaceChildren(el('option',{value:''},options.length?'Select signing node…':row.signer_check?.active?'Checking signers…':'No eligible Agent'),...options.map(n=>el('option',{value:n.signer_id},n.hostname+' · '+n.wallet)));w.optionSignature=optionSignature;}if(options.some(n=>n.signer_id===chosen))w.picker.value=chosen;else if(!chosen&&options.length===1)w.picker.value=options[0].signer_id;if(w.picker.value)w.selectedSigner=w.picker.value;const waiting=(wallet.requests||[]).some(r=>r.state==='pending')&&!options.length;w.picker.disabled=wallet.complete||waiting||row.creator_id!==c.userId;w.card.classList.toggle('signing-complete',wallet.complete);w.card.classList.toggle('signing-waiting',!wallet.complete);w.card.disabled=!feeGuard.accepted()||wallet.complete||waiting||busy.has(wallet.id)||!w.picker.value||row.creator_id!==c.userId||row.cancelled||row.completed;w.state.textContent=wallet.complete?'Required signatures verified':waiting?'Awaiting local Agent authorisation':(!options.length&&row.signer_check?.active?'Checking signers…':signingRequestText(wallet,options.length));if(!feeGuard.accepted()&&!wallet.complete)w.state.textContent='Review and acknowledge the network fee above.';if(!wallet.complete&&wallet.signature_progress)w.state.textContent=wallet.signature_progress.received+' / '+wallet.signature_progress.required+' signatures per input · '+w.state.textContent;}
 const selected=broadcastNode.value,available=row.broadcast_nodes||[];broadcastNode.replaceChildren(el('option',{value:''},available.length?'Select broadcast node…':'No Agent with automatic broadcast support'),...available.map(n=>el('option',{value:n.id},n.hostname)));if(available.some(n=>n.id===selected))broadcastNode.value=selected;else if(available.length===1)broadcastNode.value=available[0].id;broadcast.disabled=!row.all_signed||row.creator_id!==c.userId||!feeGuard.accepted()||!broadcastNode.value||row.cancelled||row.completed||!!row.broadcast_txid||row.broadcast_request?.state==='pending';broadcast.title=!row.all_signed?'Every wallet signature must be verified first.':!broadcastNode.value?'A connected, synchronised Agent with automatic broadcast support is required.':'';done.disabled=!row.can_complete;cancel.hidden=!!row.broadcast_txid;if(row.broadcast_txid)feedback.textContent='Broadcast confirmed by the node: '+row.broadcast_txid;else if(row.broadcast_request?.state==='pending')feedback.textContent='Waiting for Agent broadcast confirmation.';else if(['error','denied'].includes(row.broadcast_request?.state))feedback.textContent='Agent broadcast failed: '+(row.broadcast_request.message||'Check the Agent and retry.');}
 broadcastNode.addEventListener('change',paint);
 let pollTimer=null,pollBusy=false;async function poll(){clearTimeout(pollTimer);if(pollBusy||!page.isConnected||d.stage2?.id!==row.id)return;pollBusy=true;try{const state=await(await api('/api/transaction/status?id='+row.id)).json();Object.assign(row,state);d.stage2=row;paint();}catch(e){feedback.textContent=e.message;}finally{pollBusy=false;if(page.isConnected&&d.stage2?.id===row.id)pollTimer=setTimeout(poll,2000);}}
 paint();poll();if(jump)requestAnimationFrame(()=>{section.scrollIntoView({block:'start',behavior:'smooth'});section.focus({preventScroll:true});});
}
function freezePlan(){for(const n of page.querySelectorAll('.builder-toolbar button,.builder-toolbar select,.builder-connect,.builder-remove,.builder-dot,.builder-edge-label'))n.disabled=true;canvas.style.pointerEvents='';for(const n of canvas.querySelectorAll('[tabindex]'))n.tabIndex=-1;nextButton.disabled=true;}
async function prepareTransaction(){if(c.privateDraft){
 if(privateNextReason())return;
 if(privateStage){preview.stop();privateStage.show();return;}
 try{
  const planned=WallabyDesktopWorkflow.plan(d,wallet);
  preview.stop();
  const payload=WallabyDesktopWorkflow.paymentIntent(planned);
  if(d.loadedTemplate){
   const {id,revision}=d.loadedTemplate;
   payload._template={id,revision,diagram:{nodes:d.nodes,edges:d.edges}};
  }
  privateStage=WallabyDesktopWorkflow.openStage(c,page,{
   planned,payload,
   onBack:pinned=>{
    if(!pinned)privateStage=null;
    for(const section of page.querySelectorAll('.builder-toolbar,.builder-scroll'))section.inert=pinned;
    d.preparing=pinned;
    d.privateEstimate=null;
    preview.start();
    draw();
   }
  });
 }catch(error){toast(error.message);}
 return;
}await c.workspace?.flush();if(d.imported){if(d.preparing||d.stage2)return;d.preparing=true;syncNext();try{const row=await(await api('/api/builder/vault-prepare',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({export_id:d.imported.id,diagram:{nodes:d.nodes,edges:d.edges.filter(V.hasData)}})})).json();d.stage2=row;showStage2(row,true);}catch(e){toast(e.message);}finally{d.preparing=false;syncNext();}return;}if(d.preparing||d.stage2)return;if(editor&&!commitEditor())return;d.preparing=true;page.classList.add('preparing-plan');syncNext();try{const diagram={nodes:d.nodes.map(({id,x,y})=>({id,x,y})),edges:d.edges.filter(V.hasData).map(({from,to,amount_sats,fee_rate,max})=>({from,to,amount_sats,fee_rate,max:!!max}))};const row=await(await api('/api/builder/prepare',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({diagram})})).json();d.stage2=row;d.pending=null;d.estimate=row.estimate;for(const e of d.edges){const found=row.diagram.edges.find(x=>x.from===e.from&&x.to===e.to);if(found)e.amount_sats=found.amount_sats;}draw();showStage2(row,row.creator_id===c.userId||row.participants.includes(c.userId));}catch(e){d.estimateError=e.message;draw();toast(e.message);}finally{d.preparing=false;page.classList.remove('preparing-plan');syncNext();}}
function completeButton(row,feedback){const done=button('Complete','primary',async()=>{done.disabled=true;try{await api('/api/transaction/complete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:row.id})});drafts.delete(c.scope);await c.onComplete?.();c.go('fees');}catch(e){feedback.textContent=e.message;done.disabled=!row.can_complete;}},'check');done.id='builder-complete';done.disabled=!row.can_complete;done.title=row.creator_id!==c.userId?'Only the transaction creator can complete this process.':row.can_complete?'Finish this wallet server process.':'Wait for the node to confirm broadcast before completing.';return done;}
function cancelButton(row,feedback,stage){const cancel=button('Cancel','danger',()=>c.workspace.cancel(),'close');cancel.id='builder-cancel-'+stage;cancel.disabled=row.creator_id!==c.userId||row.cancelled||row.completed;return cancel;}

function showStage2(row,jump){
 page.querySelector('#builder-stage-two')?.remove();page.querySelector('#builder-stage-three')?.remove();
 if(!row.agent_signing){toast('This older transaction uses a retired signing workflow. Create or load a template to prepare it with the current Agents.');return;}
 showAgentSigning(row,jump);
}

if(!c.calculationOnly&&!d.stage2)page.append(button(c.privateDraft?'Return to templates':'Cancel Transaction Build','danger',()=>c.privateDraft?c.discardEditor():c.workspace.cancel(),'close'));draw();if(d.loaded){options();draw();if(d.stage2)showStage2(d.stage2,d.scrollStage2);else if(d.edges.some(V.hasData))updateEstimate();d.scrollStage2=false;}
else (c.privateDraft?c.catalog():api(c.calculationOnly?'/api/salary/catalog':'/api/builder').then(r=>r.json())).then(data=>{if(data.error)throw Error(data.error);if(d.imported||d.stage2||!page.isConnected)return;d.wallets=data.wallets;d.ambiguousResources=!!data.ambiguousResources;d.price=data.price;d.loaded=true;options();draw();if(d.nodes.some(n=>n.id!==FEE_ID&&!d.wallets.some(w=>w.id===n.id))){saveStatus.textContent='Some template wallets are unavailable in the current Ownership records. Remove or replace these cards before using the plan.';}else if(d.edges.some(e=>!wallet({id:e.from}).can_send||!wallet({id:e.to}).can_receive)){saveStatus.textContent='Some template connections cannot be used with the current wallet records or receiving addresses. Review these connections before using the plan.';}if(d.edges.some(V.hasData))updateEstimate();}).catch(e=>{setStatus(e.message);status.classList.add('error-banner');});return page;
}

function persist(c){const d=drafts.get(c.scope);if(!d||d.stage2||!c.workspace||c.readOnly)return;const value={draftId:d.draftId,nodes:d.nodes.map(({id,x,y})=>({id,x,y})),edges:d.edges.map(({from,to,amount_sats,fee_rate,max})=>({from,to,amount_sats:amount_sats||'0',fee_rate:fee_rate||'0',...(c.privateDraft&&!max?{}:{max:!!max})})),...(c.privateDraft?{savedDiagram:d.savedDiagram}:{}),template:c.privateDraft?d.template:workspaceTemplate(d.template),...(d.imported?{imported_id:d.imported.id}:{})};c.workspace.save(value)?.catch(e=>c.toast(e.message));}
function restoreView(c){const box=c.el('section',{class:'transaction-workspace'}),w=c.workspace.workspace;
 const heading=()=>c.privateDraft?document.createDocumentFragment():c.el('div',{class:'builder-stage'},c.el('strong',{id:'builder-template-stage-label'},'Stage 1 - Transaction Templates'),c.el('span',{},w.draft.template?.name||'New template'));const load=async()=>{try{const latest=w.operations.at(-1);if(latest){await openWorkflow(c,latest);const d=drafts.get(c.scope);d.template=await restoreTemplate(c,w.draft.template);if(w.draft.imported_id)d.imported=await(await c.api('/api/builders/transaction/export?id='+w.draft.imported_id)).json();box.replaceChildren(heading(),view(c));return;}const v=w.draft;begin(c.scope,{diagram:{nodes:v.nodes||[{id:FEE_ID,x:400,y:330}],edges:v.edges||[]}});const d=drafts.get(c.scope);d.draftId=v.draftId||w.id;d.template=c.privateDraft?v.template:await restoreTemplate(c,v.template);if(c.privateDraft){d.loadedTemplate=v.template;d.savedDiagram=v.savedDiagram??(v.template?diagramKey(d):undefined);}if(v.imported_id){const data=await(await c.api('/api/builders/transaction/export?id='+v.imported_id)).json();d.imported=data;d.wallets=data.wallets;d.loaded=true;d.estimate=data.estimate;}
 box.replaceChildren(heading(),view(c));}catch(e){box.replaceChildren(c.el('p',{class:'error-banner'},e.message),c.button('Cancel Transaction Build','danger',()=>c.workspace.cancel()));}};queueMicrotask(load);return box;}
function reidentify(mapping){for(const d of drafts.values()){for(const n of d.nodes)n.id=mapping[n.id]||n.id;for(const e of d.edges){e.from=mapping[e.from]||e.from;e.to=mapping[e.to]||e.to;}for(const w of d.wallets||[]){w.id=mapping[w.id]||w.id;if(w.base_wallet_id)w.base_wallet_id=mapping[w.base_wallet_id]||w.base_wallet_id;}d.estimateSequence=(d.estimateSequence||0)+1;d.estimate=null;d.estimatePending=false;}}
function calculatorView(c,diagram){begin(c.scope,{diagram});return view(c);}
return {refreshBalances,dirty,discardDraft:scope=>drafts.delete(scope),reidentify,calculatorView,restoreView,view,templatesView,hasDraft,hasWorkflow,openWorkflow,notificationsView,leave,finishWorkflow,stageCount};})();
