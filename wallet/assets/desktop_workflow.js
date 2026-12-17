/* Private draft projection and review for the separate Desktop workflow. */
window.WallabyDesktopWorkflow=(()=>{
'use strict';
const FEE='network-fee';
const used=e=>e.max===true||BigInt(e.amount_sats||'0')>0n;
const positive=e=>window.WallabyBuilderValues.positiveFee(e.fee_rate);
const descriptor=id=>/^\["descriptor","[a-f0-9]{64}"\]$/.test(id);

function plan(d,wallet){
 if(!d.loaded)throw Error('Wait for the wallet catalogue to load.');
 const edges=d.edges.filter(e=>e.to!==FEE&&used(e));
 if(!edges.length)throw Error('Add a Bitcoin payment to this plan.');
 const contributions=d.edges.filter(e=>e.to===FEE&&positive(e));
 if(!contributions.length)throw Error('Add a positive Network Fee contribution.');
 const allSources=[...new Set([...edges,...contributions].map(e=>e.from))];
 const sources=new Map(allSources.map(id=>{
  const row=wallet({id});
  if(!descriptor(id)||row.kind!=='descriptor'||!row.preparationOwner||row.catalogueIssue)
   throw Error('Confirm the assigned owner of each funding wallet in Ownership. Historical records and exchanges cannot fund a payment.');
  return [id,row];
 }));
 const payments=edges.map(edge=>{
  const target=wallet({id:edge.to});
  if(target.kind==='unavailable'||target.catalogueIssue||!target.address)
   throw Error('A receiving address is unavailable. Resolve the receiving wallet in Address Book or replace that card before continuing.');
  return {source:sources.get(edge.from),target,sats:edge.max?null:Number(edge.amount_sats)};
 });
 const fees=contributions.map(edge=>({source:sources.get(edge.from),rate:String(edge.fee_rate)}));
 return {payments,fees,sources};
}

function reason(d,wallet){
 try{plan(d,wallet);return '';}catch(error){return error.message;}
}

const money=n=>n===null?'Send maximum':Number(n).toLocaleString()+' sats';
const terminal=state=>['broadcast','broadcast_refused','cancelled'].includes(state);
const requestStatus={
 pending:'Waiting for local approval',complete:'Signature contribution returned',
 denied:'Declined locally',error:'Signing failed',cancelled:'Cancelled'
};

function paymentIntent(planned){
 return {
  payments:planned.payments.map(({source,target,sats})=>({wallet_id:source.id,target:target.id,sats,address:target.address})),
  fees:planned.fees.map(({source,rate})=>({wallet_id:source.id,rate})),
  max_fee_sats:100000
 };
}

function openStage(c,anchor,{planned,payload,onBack,resumeId,returnToEditor}={}){
 const {el,button,icon,workflow}=c;
 const heading=el('h2',{tabIndex:-1},'Authorise the transaction on each signing node');
 const root=el('section',{id:'desktop-workflow-stage',class:'card builder-stage-two',
  'aria-label':'Transaction signing and broadcast'},
  el('div',{class:'builder-stage'},el('strong',{},'Stage 3 of 3'),el('span',{},'Signing and broadcast')),heading);
 const content=el('div');
 const feedback=el('p',{class:'signing-error',role:'status','aria-live':'polite'});
 const back=(payload||returnToEditor)?button('Back to diagram','outline',()=>hideStage()):null;
 const exit=button('Return to templates','outline',()=>{
  c.trackReview?.(null);
  if(c.workspace.workspace)c.workspace.cancel();
  else hideStage();
 });
 root.append(content,feedback,el('div',{class:'family-actions'},back,exit));
 let state,review,busy=false,stale=false,timer,detailsOpen=false,refused=false;
 let selectedBroadcast='', conflictCode='', confirmCancel=false, openingId=resumeId;
 const deleted=new Set();
 const selectedSigners=new Map();
 let sources=planned?.sources||new Map();
 let connection=WallabyDesktop.workflowConnection();
 const readyForAction=()=>WallabyDesktop.workflowReady()&&!stale&&!refused;
 const refreshReadiness=()=>{
  if(!root.isConnected){window.removeEventListener('wallaby-desktop-preparation-ready',refreshReadiness);return;}
  const current=WallabyDesktop.workflowConnection();
  if(connection===current)return;
  connection=current;
  if(state)renderState();
 };
 window.addEventListener('wallaby-desktop-preparation-ready',refreshReadiness);
 const source=id=>sources.get(id);
 const name=id=>source(id)?.name||'Funding wallet';

 function hideStage(){
  c.trackReview?.(null);
  clearTimeout(timer);
  window.removeEventListener('wallaby-desktop-preparation-ready',refreshReadiness);
  root.replaceWith(anchor);
  onBack?.(!!review&&!refused&&(!state||!terminal(state.state)));
  anchor.querySelector('#builder-next, button')?.focus({preventScroll:true});
 }
 function show(){
  anchor.replaceWith(root);
  window.addEventListener('wallaby-desktop-preparation-ready',refreshReadiness);
  refreshReadiness();
  if(review&&!terminal(state?.state))c.trackReview?.(review.id);
  heading.focus({preventScroll:true});
  root.scrollIntoView({block:'start'});
  schedule();
 }
 function schedule(){
  clearTimeout(timer);
  if(root.isConnected&&!deleted.has(review?.id)&&!refused&&state&&state.state!=='prepare_unconfirmed'&&!terminal(state.state))
   timer=setTimeout(()=>void poll(),3000);
 }
 async function run(callback,{refresh=false,operation}={}){
  if(!root.isConnected||busy)return;
  clearTimeout(timer);
  busy=true;
  if(!refresh){
   content.inert=true;
   exit.disabled=true;
   if(back)back.disabled=true;
   feedback.textContent='Checking…';
  }
  try{
   await callback();
   if(root.isConnected)feedback.textContent='';
  }catch(error){
   if(root.isConnected){
    if(deleted.has(review?.id)||deleted.has(openingId))return;
    feedback.textContent=error.unconfirmed&&operation==='cancel'
     ?'Cancellation is unconfirmed. Check the saved status.':error.message;
    conflictCode=error.code;
    if(error.code==='review_retired'||error.prepare_refused&&(!state||state.state==='prepare_unconfirmed')){
     refused=true;
     c.trackReview?.(null);
     state=null;
     renderUnconfirmed();
    }else if(state&&(refresh||error.unconfirmed||error.code)&&!stale){
     stale=true;
     renderState();
    }else if(!state)renderUnconfirmed();
   }
  }finally{
   busy=false;
   content.inert=false;
   exit.disabled=false;
   if(back)back.disabled=false;
   if(!refresh)void c.pending?.refresh();
   schedule();
  }
 }
 function action(label,style,callback,operation){
  return button(label,style,()=>void run(callback,{operation}));
 }
 function take(result){
  if(!root.isConnected||deleted.has(result.id))return;
  const changed=stale||JSON.stringify(result)!==JSON.stringify(state);
  stale=false;
  state=result;
  review={id:result.id};
  root.dataset.workflowId=result.id;
  c.trackReview?.(state.state==='broadcast'?null:result.id);
  exit.textContent=terminal(state.state)?'Return to templates':'Leave review';
  exit.title=terminal(state.state)?'':'Keeps the submitted review and its status for later.';
  if(changed)renderState();
  if(result.state==='broadcast'&&result.final_txid)c.followBroadcast?.(result);
 }
 function poll(){
  if(!root.isConnected)return;
  if(root.contains(document.activeElement)&&document.activeElement.matches('select, input')){
   schedule();
   return;
  }
  return run(async()=>take(await workflow('status',{id:review.id})),{refresh:true});
 }
 async function prepare(){
  if(!review){
   review=await workflow('review',payload);
   root.dataset.workflowId=review.id;
   c.pending?.generated(review);
  }
  try{
   if(root.isConnected){
    c.trackReview?.(review.id);
    take(await workflow('prepare',{id:review.id,confirmed:true}));
   }
  }finally{c.pending?.settled();}
 }
 function readings(rows){
  return el('ul',{},rows.map(r=>el('li',{},el('strong',{},money(r.sats)),el('code',{},r.address))));
 }
 function renderUnconfirmed(){
  if(refused){
   const reserved=['input_reserved','inputs_reserved','inputs_held_for_approval'].includes(conflictCode);
   heading.textContent='Preparation blocked';
   if(back)back.textContent='Review payment again';
   content.replaceChildren(el('p',{},back
    ?'Return to the diagram to review or correct the payment. Select Next to make a fresh preparation request.'
    :'Return to templates to review the payment again.'));
   if(reserved)content.append(action('Go to Pending Transaction Requests','outline',()=>document.querySelector('#desktop-pending-transactions')?.scrollIntoView({block:'center'})));
  }else if(review){
   content.replaceChildren(el('p',{},'Check whether Wallaby Dashboard received the reviewed transaction.'),
    action('Check preparation status','outline',async()=>take(await workflow('status',{id:review.id}))));
  }else{
   content.replaceChildren(el('p',{},payload?'Preparation could not start.':'The saved transaction could not be opened.'),
    action(payload?'Try preparation again':'Check saved status','outline',payload?prepare:()=>restore({id:resumeId})));
  }
 }
 async function restore({id}={}){
  if(!id)throw Error('Open the transaction from Pending Transaction Requests.');
  openingId=id;
  try{
   const catalogue=await c.catalog();
   if(deleted.has(id))return;
   const result=await workflow('resume',{id});
   if(!root.isConnected||deleted.has(id))return;
   sources=new Map(catalogue.wallets.map(row=>[row.id,row]));
   refused=false;confirmCancel=false;selectedSigners.clear();selectedBroadcast='';
   if(back)back.textContent='Back to diagram';
   take(result);
  }catch(error){if(!deleted.has(id))throw error;}
  finally{openingId=null;}
 }

 function cancelReview(){
  return el('div',{class:'notification-card notification-warning'},
   el('p',{},'Cancel this unsigned transaction on Wallaby Dashboard? This releases its reserved inputs after the server confirms. The saved template stays available.'),
   el('div',{class:'family-actions'},button('Keep review','outline',()=>{confirmCancel=false;renderState();}),
    action('Confirm cancellation','danger',async()=>{
     confirmCancel=false;
     take(await workflow('cancel',{id:review.id,confirmed:true}));
    },'cancel')));
 }
 function renderRequirement(row,status){
  const title=name(row.wallet_id);
  const available=row.signers||[];
  const waiting=row.requests.some(request=>request.state==='pending');
  const picker=el('select',{'aria-label':'Signing node for '+title},
   el('option',{value:''},waiting?'Signing request pending':available.length?'Select signing node…':'No eligible signing node for this wallet'),
   available.map(node=>el('option',{value:node.signer_id},node.hostname)));
  const chosen=selectedSigners.get(row.wallet_id);
  if(available.some(node=>node.signer_id===chosen))picker.value=chosen;
  else if(available.length===1)picker.value=available[0].signer_id;
  const canRequest=['prepared','signing'].includes(status)&&!row.complete&&!waiting&&readyForAction();
  const card=el('button',{type:'button',class:'signing-wallet agent-signing-card desktop-signing-requirement'+
      (row.complete?' signing-complete verified-signing':' signing-waiting'),
    'aria-label':'Request signature for '+title,
    onclick:()=>void run(async()=>{
     const route=available.find(node=>node.signer_id===picker.value);
     if(!route||!canRequest||!readyForAction())return;
     take(await workflow('sign',{id:review.id,wallet_id:row.wallet_id,node_id:route.node_id,
      signer_id:route.signer_id,confirmed:true}));
    })},
   el('span',{class:'ownership-icons'},icon('wallet'),source(row.wallet_id)?.multisig?.length?icon('multisig'):null),
   el('strong',{},title),source(row.wallet_id)?.owner||null,
   el('span',{class:'signing-wallet-state'},row.complete?'Required signatures verified':
    waiting?'Awaiting local approval':stale?'Checking signing node status…':row.progress||'Awaiting valid signatures'));
  picker.disabled=!canRequest||!available.length;
  card.disabled=!canRequest||!picker.value;
  picker.addEventListener('change',()=>{
   selectedSigners.set(row.wallet_id,picker.value);
   card.disabled=!canRequest||!picker.value;
  });
  return el('div',{class:'agent-signing-slot'},row.complete?null:picker,card,
   row.requests.map(request=>el('small',{class:'subtle'},request.hostname+' · '+requestStatus[request.state])));
 }
 function renderState(){
  if(state.state==='prepare_unconfirmed'){
   content.replaceChildren(el('p',{},'Preparation was interrupted. You can retry the same reviewed payment.'),
    el('details',{class:'desktop-workflow-details'},el('summary',{},'Payment details'),readings(state.payments),
      el('p',{},'Maximum total fee '+money(state.max_fee_sats))),
    action('Check preparation status','outline',async()=>take(await workflow('status',{id:review.id}))),
    action('Retry the same preparation','primary',async()=>{if(readyForAction())await prepare();}));
   content.querySelector('.primary').disabled=!readyForAction();
   return;
  }
  const status=state.state;
  heading.textContent=status==='signed'?'Choose a broadcast node':
   status==='broadcast_pending'?'Waiting for verified broadcast':
   terminal(status)?'Transaction outcome':'Authorise the transaction on each signing node';
  const grid=el('div',{class:'signing-wallet-grid'},state.requirements.map(row=>renderRequirement(row,status)));
  const details=['prepared','signing'].includes(status)?el('details',{class:'desktop-workflow-details',open:detailsOpen,
    ontoggle:event=>{detailsOpen=event.target.open;}},
   el('summary',{},'Transaction details'),
   el('h3',{},'Payments'),readings(state.payments),
   state.change.length?el('section',{},el('h3',{},'Proposed change'),readings(state.change)):null):null;
  const broadcastNodes=state.broadcast_nodes;
  const picker=el('select',{'aria-label':'Broadcast node'},el('option',{value:''},
    broadcastNodes.length?'Select broadcast node…':status==='signed'?'No eligible broadcast node':'Available after signatures verify'),
   broadcastNodes.map(node=>el('option',{value:node.node_id},node.hostname)));
  if(broadcastNodes.some(node=>node.node_id===selectedBroadcast))picker.value=selectedBroadcast;
  picker.disabled=!state.can_send||!broadcastNodes.length||!readyForAction();
  const send=button('Send','primary',()=>{
   const chosen=broadcastNodes.find(node=>node.node_id===picker.value);
   if(!state.can_send||!chosen||!readyForAction())return;
   void run(async()=>take(await workflow('send',{id:review.id,node_id:chosen.node_id,confirmed:true})));
  },'arrow');
  send.id='desktop-workflow-send';
  function updateSend(){
   send.disabled=!state.can_send||!picker.value||!readyForAction();
  }
  send.title='Select an eligible broadcast node after all signatures are verified.';
  picker.addEventListener('change',()=>{
   selectedBroadcast=picker.value;
   updateSend();
  });
  updateSend();
  const waitingBroadcast=status==='signed'&&!broadcastNodes.length&&!state.send_notice;
  const message={
   broadcast:'The selected node confirmed the exact transaction.',
   broadcast_refused:'The selected node did not provide an exact verified receipt. Check the outcome on that node.',
   broadcast_pending:'Waiting for verified broadcast from the selected node.',
   cancelled:'Wallaby Dashboard confirmed cancellation. You can load the saved template and prepare a new review.'
  }[status];
  const linkMessage={
   server:'Wallaby Dashboard is unreachable. Your transaction review remains open.',
   disconnected:'Signing node disconnected. Your signing progress is still available.',
   waiting:'Waiting for a ready Wallaby Dashboard node. Your signing progress is still available.'
  }[connection];
  const controls=el('div',{class:'builder-next-actions'},
   !terminal(status)?action('Refresh signing status','outline',async()=>take(await workflow('status',{id:review.id}))):null,
   state.can_cancel&&!stale&&!confirmCancel?button('Cancel transaction','outline',()=>{confirmCancel=true;renderState();}):null,
   !terminal(status)?el('label',{},'Broadcast node',picker):null,!terminal(status)?send:null);
  content.replaceChildren(...[
   ['prepared','signing'].includes(status)?el('p',{class:'subtle'},'Choose a signing node for each wallet, then click the wallet card to request local approval.'):null,
   state.fee_sats!=null?el('p',{},'Network fee ',el('strong',{},money(state.fee_sats))):null,
   !terminal(status)&&linkMessage?el('p',{role:'status',class:'subtle'},linkMessage):null,
   grid,details,controls,confirmCancel&&state.can_cancel&&!stale?cancelReview():null,
   state.was_routed&&['prepared','signing'].includes(status)?el('p',{class:'subtle'},'A signing request may have reached a device. Check its outcome on the signing device.'):null,
   state.send_notice?el('p',{role:'status'},state.send_notice):null,
   waitingBroadcast?el('p',{class:'subtle'},
    'Wallaby Dashboard needs a connected mainnet node with Bitcoin Core RPC that can broadcast and return the resulting transaction.'):null,
   message?el('p',{role:'status'},message):null,
   state.final_txid?el('p',{},'Verified transaction ID ',el('code',{},state.final_txid)):null].filter(child=>child!=null));
 }
 root.addEventListener('wallaby-desktop-open-review',event=>void run(()=>restore({id:event.detail})));
 root.addEventListener('wallaby-desktop-pending-deleted',({detail:id})=>{
  deleted.add(id);
  if(review?.id!==id&&openingId!==id)return;
  clearTimeout(timer);
  state=null;refused=true;confirmCancel=false;
  delete root.dataset.workflowId;
  heading.textContent='Transaction deleted';
  content.replaceChildren(el('p',{},'Open another transaction from Pending Transaction Requests.'));
  feedback.textContent='';
  exit.textContent='Return to templates';
  exit.title='';
 });
 root.addEventListener('wallaby-desktop-pending-cancelled',event=>{
  if(root.isConnected&&review?.id===event.detail)void run(async()=>take(await workflow('status',{id:review.id})));
 });
 content.append(el('p',{role:'status'},payload?'Preparing the transaction…':'Opening the saved transaction…'));
 show();
 void run(payload?prepare:()=>restore({id:resumeId}));
 return {node:root,show};
}

return {reason,plan,paymentIntent,openStage};
})();
