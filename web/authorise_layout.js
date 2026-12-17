'use strict';
window.visibleApprovals=function(rows){
 if(embeddedDesktop)return rows;
 const group=$('#approval-filter').value||'all',query=($('#approval-search').value||'').trim().toLocaleLowerCase();
 const kinds={signing:['sign_psbt_partial','broadcast_transaction'],setup:['wallet_setup','wallet_setup_policy','builder_cancel'],archive:['archive_wallet','archive_cancel','destroy_disc']};
 return rows.filter(p=>{const matches=group==='all'||(group==='management'?!Object.values(kinds).flat().includes(p.kind):kinds[group]?.includes(p.kind));return matches&&(!query||(kindTitle(p.kind)+' '+(p.wallet_name||'')).toLocaleLowerCase().includes(query));});
};
window.updateAuthoriseLayout=function(w){
 const needs=w.pending.filter(p=>p.state==='pending').length,staged=w.pending.filter(p=>p.state==='staged').length,setups=w.setups?.length||0;
 $('#authorise-summary').replaceChildren(...[[needs,'Awaiting review'],[staged,'Staged backups'],[setups,'Setups in progress']].map(([n,label])=>el('article',{},el('strong',{},String(n)),el('span',{},label))));
 $('#queue-count').textContent=String(w.pending.length);$('#authorise-setups').hidden=!setups;
 $('#denial-count').textContent=String((w.exclusions?.length||0)+(w.request_exclusions?.length||0)+(w.denied?.length||0)+(w.obsolete_sync_denials?.length||0));
};
if(!embeddedDesktop)for(const [id,event] of [['#approval-search','input'],['#approval-filter','change']])$(id).addEventListener(event,()=>{approvalSignature='';if(workspace)renderApprovals();});

if(embeddedDesktop){
 const panel=$('#approval-review');
 const heading=el('h3',{id:'desktop-approval-heading',tabindex:'-1'},'Review request');
 const message=el('p',{class:'warning',role:'alert',hidden:''});
 const extra=el('details',{},el('summary',{},'Request actions and reference'));
 const modal=el('dialog',{id:'desktop-approval-modal','aria-labelledby':heading.id},heading,message,panel,extra);
 document.body.append(modal);
 document.body.classList.add('desktop-approval-cards');
 for(const field of ['approval-search','approval-filter']){
  document.querySelector('label[for='+field+']').remove();
  document.getElementById(field).remove();
 }
 const main=document.querySelector('main');
 let reviewTop=0;
 const fitReview=new ResizeObserver(()=>requestAnimationFrame(()=>{
  if(!modal.open)return;
  const height=Math.ceil(reviewTop+modal.getBoundingClientRect().height+24)+'px';
  if(main.style.minHeight!==height)main.style.minHeight=height;
 }));
 const context=()=>parent.WallabyDesktop?.approvalCards(window);
 let currentScope, currentIdentity, shown, openedContext;
 window.syncDesktopApprovalScope=()=>{
  const current=context();
  if(current?.scope===currentScope&&current?.identity===currentIdentity)return;
  currentScope=current?.scope;
  currentIdentity=current?.identity;
  window.dismissDesktopApproval();
  approvalSignature='';
 };
 const completed=()=>context()?.cards;
 window.desktopApprovalSignature=()=>[...(completed()?.keys()||[])];
 const rowLabel=p=>p.wallet_name||'Local wallet operation';
 function dismiss(){
  const id=shown;
  openedContext?.modal(false);
  shown=null;
  openedContext=null;
  if(modal.open)modal.close();
  fitReview.disconnect();
  main.style.removeProperty('min-height');
  selectedApproval=null;
  reviewEpoch++;
  clearPolicyReviewTimer();
  panel.replaceChildren();
  extra.open=false;
  extra.replaceChildren(el('summary',{},'Request actions and reference'));
  message.hidden=true;
  if(id)[...$('#approval-list').children].find(node=>node.dataset.requestId===id)?.focus();
 }
 window.dismissDesktopApproval=dismiss;
 modal.addEventListener('cancel',event=>{event.preventDefault();dismiss();});
 modal.addEventListener('click',event=>{
  if(event.target!==modal)return;
  const r=modal.getBoundingClientRect();
  if(event.clientX<r.left||event.clientX>=r.right||event.clientY<r.top||event.clientY>=r.bottom)dismiss();
 });
 window.desktopApprovalMessage=error=>{
  if(!modal.open)return;
  message.textContent=error?.message||'';
  message.hidden=!message.textContent;
 };
 function card(row,done=false,actionable=!done){
  return el(actionable?'button':'article',{class:'desktop-request-card '+(done?'request-complete':'request-awaiting'),
   ...(actionable?{type:'button','aria-haspopup':'dialog'}:{}),'data-request-id':row.id},
   el('strong',{},kindTitle(row.kind)),el('span',{},rowLabel(row)),
   el('small',{},done&&!actionable?(row.kind==='sign_psbt_partial'?'Signed locally':'Authorised locally'):
    ({pending:'Needs your review',staged:'Staged in protected RAM',awaiting_backups:'Waiting for replacement discs'}[row.state]||'Needs reconciliation')));
 }
 const followUp=row=>['staged','awaiting_backups'].includes(row.state);
 window.desktopApprovalCard=(row,details)=>{
  const done=completed()?.has(row.id);
  if(done&&!followUp(row))return null;
  const control=card(row,done,true);
  control.onclick=()=>void run(async()=>{
   if(!workspace.pending.some(p=>p.id===row.id&&p.state===row.state)||completed()?.has(row.id)&&!followUp(row))return;
   openedContext=context();
   if(!openedContext)throw Error('The active Wallet session is changing. Try opening the review again.');
   shown=row.id;
   heading.textContent=row.kind==='sign_psbt_partial'?'Transaction Signing':kindTitle(row.kind);
   panel.replaceChildren(el('p',{role:'status'},'Checking request…'));
   details.querySelector('.actions>button')?.remove();
   extra.append(details);
   reviewTop=(Number.parseFloat(document.documentElement.style.getPropertyValue('--desktop-visible-top'))||0)+18;
   modal.style.top=reviewTop+'px';
   modal.showModal();
   fitReview.observe(modal);
   openedContext.modal(true);
   heading.focus({preventScroll:true});
   if(['pending','staged','awaiting_backups'].includes(row.state)||row.kind==='wallet_rename')await reviewApproval(row.id);
   else panel.replaceChildren(el('p',{role:'status'},'Check the existing outcome before taking any further action.'));
  });
  return control;
 };
 window.completedDesktopApprovals=()=>{
  const followUps=new Set(workspace.pending.filter(followUp).map(row=>row.id));
  return window.visibleApprovals([...(completed()?.values()||[])]).filter(row=>!followUps.has(row.id)).map(row=>card(row,true));
 };
 const approvals=new Set(['authorise/approve','authorise/participate','authorise/rename',
  'authorise/retire','authorise/destroy-disc','authorise/destroy-retired-disc','authorise/refresh-destroyed','synchronisation/approve-receive']);
 window.captureDesktopApproval=(path,body)=>{
  if(body?.id!==shown||!modal.open||!(path==='authorise/sign'||approvals.has(path)))return;
  const prior=context(),row=workspace?.pending.find(p=>p.id===body.id);
  if(!prior||prior.scope!==openedContext?.scope||prior.identity!==openedContext.identity||!row){
   dismiss();
   throw Error('This local request or the current Wallet session changed. Review the request again.');
  }
  return reply=>{
   const latest=context();
   if(latest?.scope!==prior.scope||latest?.identity!==prior.identity||!reply||typeof reply!=='object'||reply.error||reply.ok===false)return;
   if(path==='authorise/sign'){
    if(row.kind==='sign_psbt_partial'&&!(reply?.queued===true&&reply.request_hash===row.id&&reply.delivery==='queued'))return;
    if(row.kind==='broadcast_transaction'&&!(typeof reply?.txid==='string'&&/^[a-f0-9]{64}$/.test(reply.txid)))return;
    if(!['sign_psbt_partial','broadcast_transaction'].includes(row.kind))return;
   }else if(path==='synchronisation/approve-receive'){
    if(reply.busy!==true)return;
   }else if(typeof reply.message!=='string'&&reply.viewable!==true)return;
   latest.cards.set(row.id,{id:row.id,kind:row.kind,wallet_name:row.wallet_name});
   if(shown===row.id)dismiss();
   approvalSignature='';
   renderApprovals();
  };
 };
}
