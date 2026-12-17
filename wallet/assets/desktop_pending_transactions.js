/* Account-scoped requests for verified Desktop workflows. */
window.WallabyPendingTransactions=(()=>{
'use strict';
function panel(c,open){
 const {el,button,workflow}=c;
 const body=el('tbody'),message=el('p',{role:'status',class:'subtle'});
 const table=el('table',{class:'desktop-pending-table'},
  el('thead',{},el('tr',{},...['Transaction','Node','Status','Action'].map(name=>el('th',{scope:'col'},name)))),body);
 const root=el('section',{class:'card desktop-pending-transactions',id:'desktop-pending-transactions'},
  el('h2',{},'Pending Transaction Requests'),table,message);
 let groups=[],rendered='',busy=false,index=0,success=false,notice='',nodes=new Map(),generatedGroup=null,known=false;
 const stages={
  generated:'Generated',prepared:'Generated',signing:'Awaiting signature',signed:'Ready to send',
  broadcast_pending:'Awaiting verified broadcast',broadcast_refused:'Broadcast failed or unconfirmed'
 };
 function status(text,color){
  return el('span',{class:'pending-transaction-status '+color},
   el('i',{class:'connection-dot '+color,'aria-hidden':'true'}),text);
 }
 function unreachable(id){
  return (success&&nodes.get(id)===false)||WallabyDesktop.workflowConnection()==='server';
 }
 function routeStatus(row){
  if(row.verified)return status('Signature verified','green');
  if(['error','denied','cancelled'].includes(row.state))
   return status({error:'Delivery or signing failed',denied:'Declined',cancelled:'Signing request cancelled'}[row.state],'red');
  if(unreachable(row.node_id))
   return status('Signing node unreachable','red');
  return status('Awaiting signature','amber');
 }
 let deleting=false,revision=0,deleteNotice='';
 async function deleteReview(group){
  if(deleting)return;
  deleting=true;revision++;deleteNotice='';
  try{
   const result=await workflow('pending.cancel',{id:group.id,confirmed:true});
   if(result.id!==group.id||!['deleted','cancelled'].includes(result.state))
    throw Error('Wallaby Dashboard has not confirmed removal of this transaction.');
   if(generatedGroup?.id===group.id)generatedGroup=null;
   groups=groups.filter(row=>row.id!==group.id);
   if(result.state==='deleted'){
    apply(result);
    c.deleted?.(group.id);
   }else{
    document.querySelector('#desktop-workflow-stage')?.dispatchEvent(new CustomEvent('wallaby-desktop-pending-cancelled',{detail:group.id}));
    const current=await workflow('pending',{});
    if(!root.isConnected)return;
    apply(current);
   }
   notice='';
   if(!groups.length)c.emptyAfterDelete?.();
  }catch(error){deleteNotice=error.unconfirmed?'Deletion is unconfirmed. Click Delete Transaction again to check the same attempt.':error.message;}
  finally{deleting=false;paint(true);}
 }
 function paint(force=false){
  if(!root.isConnected||(!force&&body.contains(document.activeElement)))return;
  const signature=JSON.stringify([known,groups,notice,deleteNotice,WallabyDesktop.workflowConnection(),[...nodes]]);
  if(signature===rendered)return;
  rendered=signature;
  body.replaceChildren();
  for(const group of groups){
   const requests=group.requests?.length?group.requests:[null];
   for(const [i,request] of requests.entries()){
    const row=el('tr',{'data-transaction-number':group.number});
    if(i===0){
     row.append(el('th',{scope:'rowgroup',rowspan:requests.length},
      el('strong',{},'#'+group.number+' · '+group.label)));
    }
    const progress=group.delete_reason?.startsWith('Cancellation is unconfirmed')
     ?status('Cancellation unconfirmed','red')
     :group.state==='broadcast_pending'&&unreachable(group.broadcast_node)
      ?status('Broadcast node unreachable · outcome unverified','red')
      :['signed','broadcast_pending','broadcast_refused'].includes(group.state)
       ?status(stages[group.state],group.state==='broadcast_refused'?'red':'amber')
       :request?routeStatus(request):status(stages[group.state]||'Generated','amber');
    row.append(el('td',{},request?.hostname||group.broadcast||'—'),el('td',{},progress));
    if(i===0)row.append(el('td',{rowspan:requests.length},
     el('div',{class:'family-actions'},button('Open review','small outline',()=>open(group.id)),
      button('Delete Transaction','small danger',()=>deleteReview(group)),
       group.delete_reason?el('p',{class:'subtle'},group.delete_reason):null)));
    body.append(row);
   }
  }
  root.hidden=known&&!groups.length&&!notice&&!deleteNotice;
  table.hidden=!groups.length;
  message.textContent=deleteNotice||notice||(!groups.length?'No pending transactions.':'');
 }
 function generated(review){
  if(!root.isConnected)return;
  if(!groups.some(row=>row.id===review.id)){
   generatedGroup={id:review.id,number:review.number,label:review.label,state:'generated',requests:[],
    delete_reason:'Wait for Wallaby Dashboard to respond to preparation.'};
   groups=[...groups,generatedGroup].sort((a,b)=>a.number-b.number);
   paint(true);
  }
 }
 function apply(result){
  groups=result.groups;
  known=true;
  if(generatedGroup&&!groups.some(row=>row.id===generatedGroup.id))
   groups=[...groups,generatedGroup].sort((a,b)=>a.number-b.number);
 }
 function settled(){generatedGroup=null;void refresh();}
 async function refresh(remote=false){
  if(!root.isConnected||busy||deleting)return;
  busy=true;
  const generation=revision;
  const current=()=>root.isConnected&&generation===revision;
  try{
   let result=await workflow('pending',{});
   if(!current())return;
   apply(result);notice='';
   paint();
   if(remote&&groups.length&&WallabyDesktop.workflowConnection()!=='server'){
    result=await workflow('pending.index',{});
    if(!current())return;
    apply(result);
    if(!groups.length)return;
    const group=groups[index++%groups.length];
    const active=document.querySelector('#desktop-workflow-stage')?.dataset.workflowId;
    if(group.id!==active){
     result=await workflow('pending.status',{id:group.id});
     if(!current())return;
     apply(result);
     if(result.verified_broadcast)c.followBroadcast(result.verified_broadcast);
    }
    if(c.nodes){
     const snapshot=await c.nodes();
     if(!current())return;
     nodes=new Map(snapshot.map(node=>[node.id,node.connected]));
     success=true;
    }
   }
  }catch(error){
   if(!current())return;
   notice=groups.length?'Some transaction statuses could not be refreshed. The saved requests are still shown.':
    'Pending transactions are temporarily unavailable.';
  }finally{busy=false;paint();}
 }
 const timer=setInterval(()=>{
  if(root.isConnected)void refresh(true);
  else clearInterval(timer);
 },6000);
 queueMicrotask(()=>void refresh());
 body.addEventListener('focusout',()=>queueMicrotask(()=>paint()));
 return {root,refresh,generated,settled};
}
return {panel};
})();
