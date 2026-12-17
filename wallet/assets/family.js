/* Password-authenticated family profiles and source-driven ownership setup. */
window.WallabyFamily=(()=>{'use strict';
let draftScope='',drafts=new Map(),autoBalanceKey='',completionTimer=null,hintRules={},hintProfile='';
const colours=['green','blue','amber','purple','red','teal'];
function avatar(el,user){const n=el('span',{class:'family-avatar colour-'+user.colour+' avatar-'+(user.gender||'male'),'aria-hidden':'true'});const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 48 48');const path=document.createElementNS(svg.namespaceURI,'path');path.setAttribute('d',user.gender==='female'?'M14 19C11 4 37 4 34 19L36 27H29V29C36 30 40 35 40 42H8C8 35 12 30 19 29V27H12ZM24 12C13 12 17 28 24 28S35 12 24 12Z':'M24 8A9 9 0 1 1 24 26A9 9 0 1 1 24 8M8 42C8 23 40 23 40 42Z');svg.append(path);n.append(svg);return n;}
function admin(c){const {el,button,data,go,action}=c;let editing=null,saving=false;
if(data.users.length&&!data.user)return el('section',{class:'family-admin card',id:'user-administration'},el('h2',{},'Choose your user'),el('p',{class:'intro'},'Log in to open your saved wallets and work. Existing users without a password will be asked to create one.'),el('div',{class:'family-users'},...data.users.map(u=>el('button',{type:'button',class:'family-user',onclick:()=>action('/api/login',{user_id:u.id},'home')},avatar(el,u),el('strong',{},u.name),el('span',{class:'subtle'},'Log in')))),data.error?el('div',{class:'error-banner'},data.error):null);
const name=el('input',{id:'family-name',type:'text',maxLength:100,required:true,placeholder:'User name',autocomplete:'off'}),colour=el('select',{id:'family-colour',required:true},el('option',{value:''},'Choose colour'),...colours.map(v=>el('option',{value:v},v[0].toUpperCase()+v.slice(1))));
const calendar=el('input',{id:'family-birth',type:'date',required:true,autocomplete:'bday',max:new Date().toLocaleDateString('en-CA'),'aria-label':'Date of birth'});
const gender=el('select',{id:'family-gender',required:true},el('option',{value:''},'Choose icon'),el('option',{value:'male'},'Male'),el('option',{value:'female'},'Female'));
const preview=el('div',{class:'family-profile-preview','aria-label':'Profile icon preview'});
function refreshPreview(){preview.replaceChildren(avatar(el,{colour:colour.value,gender:gender.value}),el('span',{},'Profile preview'));}
colour.addEventListener('change',refreshPreview);gender.addEventListener('change',refreshPreview);refreshPreview();
const title=el('h2',{id:'user-editor-title'},'Create User');
const save=el('button',{type:'submit',class:'button primary',id:'save-family-user'},'Save user');
const form=el('form',{class:'family-editor'},preview,
 el('div',{class:'form-grid'},el('label',{},'Name',name),el('label',{},'Date of birth',calendar),
  el('label',{},'Profile colour',colour),el('label',{},'Profile icon',gender)),
 el('div',{class:'family-actions'},save));
const dialog=el('dialog',{class:'wallaby-dialog','aria-labelledby':'user-editor-title'},title,form);
dialog.addEventListener('close',()=>dialog.remove());
let outsideDown=false;
function onBackdrop(e){
 const bounds=dialog.getBoundingClientRect();
 return e.target===dialog&&(e.clientX<bounds.left||e.clientX>=bounds.right||e.clientY<bounds.top||e.clientY>=bounds.bottom);
}
dialog.addEventListener('pointerdown',e=>{outsideDown=onBackdrop(e);});
dialog.addEventListener('click',e=>{
 if(!saving&&outsideDown&&onBackdrop(e)){form.reset();dialog.close();}
 outsideDown=false;
});
dialog.addEventListener('cancel',e=>{if(saving)e.preventDefault();});
function populateEditor(user){
 title.textContent=user?'Edit '+user.name:'Create User';
 editing=user?.id||null;name.value=user?.name||'';calendar.value=user?.date_of_birth?.split('/').reverse().join('-')||'';
 colour.value=user?.colour||'';gender.value=user?.gender||'';refreshPreview();
 name.focus();
}
function showEditor(user){
 if(dialog.open)return;
 document.body.append(dialog);dialog.showModal();populateEditor(user);
}
form.addEventListener('submit',async e=>{
 e.preventDefault();
 if(saving||editing&&!c.canManageUser(editing))return;
 saving=true;save.disabled=true;
 try{
  const result=await action('/api/users/save',{id:editing,name:name.value,date_of_birth:calendar.value.split('-').reverse().join('/'),colour:colour.value,gender:gender.value,revision:data.revision},'admin');
  if(result===true)dialog.close();
 }finally{saving=false;save.disabled=false;}
});
const manage={
 available:user=>c.canManageUser(user.id),
 edit:user=>{if(c.canManageUser(user.id))showEditor(user);},
 remove:user=>{
  if(c.canManageUser(user.id)&&confirm('Delete '+user.name+'? Their wallets will remain in config.cfg but require an owner to be assigned again.'))
   void action('/api/users/delete',{id:user.id,revision:data.revision},'admin');
 },
};
return el('section',{class:'family-admin card',id:'user-administration'},
 el('h2',{class:'section-title'},c.icon('user'),'User Administration'),window.WallabyDesktop.userChooser(data,manage),
 data.error?el('div',{class:'error-banner'},data.error):null,
 el('div',{class:'family-actions'},button('Create User','primary',()=>showEditor(null))));
}

function ownership(c){const {el,button,icon,data,uploadControl,settings,startJob,action,go,familyUploadReady}=c;
if(!settings.opening_losses_by_user)settings.opening_losses_by_user=Object.fromEntries(data.users.map(u=>[u.id,u.id===data.user?.id?settings.carried_losses||'0':'0']));
const zone=el('input',{id:'ownership-timezone',type:'text',value:settings.timezone,placeholder:'Tax-year timezone (operating system default)',oninput:e=>settings.timezone=e.target.value});
const losses=el('div',{class:'opening-losses'},...data.users.map(u=>el('label',{},u.name+' · opening capital losses · AUD',el('input',{type:'number',min:0,step:'.01',value:settings.opening_losses_by_user?.[u.id]??(u.id===data.user?.id?settings.carried_losses||'0':'0'),'aria-label':'Opening capital losses for '+u.name,oninput:e=>{settings.opening_losses_by_user={...(settings.opening_losses_by_user||{}),[u.id]:e.target.value||'0'};}}))));
const fees=el('input',{type:'checkbox',checked:settings.include_fiat_fees,onchange:e=>settings.include_fiat_fees=e.target.checked});

const page=el('section',{},el('p',{class:'eyebrow'},'ONE SETUP FOR YOUR RECORDS'),el('h1',{},'Ownership'),el('p',{class:'intro'},'Load your records here, then assign every wallet and exchange to a family user or someone else. Balance verification starts automatically once every owner is assigned. CGT reports are a separate process.'),data.error?el('div',{class:'error-banner'},data.error):null,c.descriptorSection,el('section',{id:'ownership-records',hidden:!c.descriptorReady,class:'card ownership-inputs'},el('div',{class:'builder-stage ownership-stage'},el('strong',{role:'heading','aria-level':'2'},'Stage 1 of 2 - Load your records')),el('div',{class:'family-records-grid'},...data.users.map(u=>c.accountUploadControl(u))),el('div',{class:'upload-grid'},uploadControl('exchanges')),el('details',{class:'advanced'},el('summary',{},'Timezone and additional calculation data'),el('div',{class:'advanced-body'},el('label',{},'Tax-year timezone (IANA)',zone),el('div',{},el('p',{class:'subtle'},'Unapplied capital losses before the earliest supplied financial year. Losses calculated within the loaded history carry forward automatically.'),losses),el('label',{class:'checkbox-row'},fees,'Deduct matched AUD sale fees'),...['quotes','cpi','tax_context'].map(uploadControl))),el('div',{class:'family-actions'},el('button',{id:'ownership-run',type:'button',class:'button primary',disabled:!c.descriptorReady||!familyUploadReady(),onclick:()=>startJob('inventory')},'Load records and review ownership')),el('p',{class:'subtle'},'Provide personal and SMSF Bitaroo PDFs for each enabled account, or select its corresponding Non-Bitaroo checkbox. Exchanges ODS is required. Extinct wallets are read from labelled watch-only addresses on your nodes. Include historical and current AUD/BTC statements together; their periods are detected automatically. On local 1 July, a matching pair ending on the previous day’s 30 June is also accepted as current. Node wallets are discovered automatically while the Wallaby Dashboard is idle. Nothing is automatically removed from config.cfg when files change.')));
if(!c.descriptorReady)return page;
if(!data.inventory_ready){page.append(el('div',{class:'info-banner'},'Load the current files to review ownership. Previously saved assignments will be filled in automatically.'));return page;}
const scope=data.user.id+JSON.stringify(data.ownership);if(scope!==draftScope){draftScope=scope;drafts=new Map();}const saved=new Map(data.ownership.map(r=>[r.id,r])),editors=[];
const profile=data.users.map(u=>u.id).sort().join(':');if(profile!==hintProfile){hintProfile=profile;hintRules={};}
const hints=window.WallabyOwnershipHints?.create(data.inventory,data.users,data.ownership,hintRules);
let dirty=false,completionStatus=el('p',{class:'subtle',role:'status'});
const assignments=()=>editors.map(({item,name,owner,smsf})=>({id:item.id,name:item.kind==='descriptor'&&!item.extinct?name.value:item.name,owner_id:owner.value==='external'?null:owner.value,external:owner.value==='external',smsf:smsf.checked}));
const updateCompletion=()=>{clearTimeout(completionTimer);const complete=editors.length&&!editors.some(e=>!e.owner.value),rows=assignments(),assignmentsSaved=rows.every(row=>{const old=saved.get(row.id);return old?.confirmed&&old.owner_id===row.owner_id&&!!old.external===row.external&&!!old.smsf===row.smsf&&(old.dashboard_name||old.name)===row.name;});completionStatus.textContent=data.balances_ready&&!dirty&&assignmentsSaved?'Ownership and balances are verified.':!dirty&&assignmentsSaved&&data.ownership_available&&!data.balance_refresh_required?'Saved ownership is retained. Use Refresh verified balances to request a new trace.':complete?(data.descriptor_history_ready===false?'Every owner is assigned. Saving ownership; balance verification will wait for complete node history.':'Every owner is assigned. Balance verification will start automatically.'):'Assign an owner to every row to begin balance verification.';if(!complete||!dirty&&assignmentsSaved&&data.ownership_available&&!data.balance_refresh_required||data.balances_ready&&!dirty&&assignmentsSaved||data.process_active)return;const key=data.user.id+':'+(data.ownership_completed_utc||'')+':'+JSON.stringify(rows);if(key===autoBalanceKey)return;completionTimer=setTimeout(()=>{if(!page.isConnected)return;autoBalanceKey=key;action('/api/ownership/save',{rows,revision:data.revision},'ownership');},800);};
const table=el('table',{class:'ownership-table'},el('thead',{},el('tr',{},...['Source','Wallet / exchange name','Which user owns it?','SMSF'].map(t=>el('th',{},t))))),body=el('tbody');
for(const item of data.inventory){const old=drafts.get(item.id)||saved.get(item.id)||{},fixedAccount=item.kind==='bitaroo',isExchange=fixedAccount||item.kind==='exchange',name=item.kind==='descriptor'&&!item.extinct?el('input',{type:'text',maxLength:1000,'aria-label':'Wallet name for '+(item.source_name||item.name),value:old.name&&(old.display_name_set||old.name!==(item.source_name||item.name))?old.name.replace(/\bwatch\b/gi,'').replace(/\s+/g,' ').trim().replace(/\bsmsf\b/gi,'SMSF'):item.name}):el('span',{class:'ownership-source-name'},item.name),owner=fixedAccount?el('span',{class:'ownership-fixed-owner','data-owner-id':item.source},data.users.find(u=>u.id===(item.owner_id||item.source.replace(':smsf','')))?.name||'Unknown user'):el('select',{'aria-label':'Owner of '+item.source},el('option',{value:''},'Select owner…'),...data.users.map(u=>el('option',{value:u.id},u.name)),el('option',{value:'external'},'Someone else / external'));
owner.value=fixedAccount?(item.owner_id||item.source.replace(':smsf','')):old.external?'external':old.owner_id||item.suggested_owner_id||'';const smsf=el('input',{type:'checkbox',disabled:isExchange||item.smsf_detected,checked:item.smsf===true||!isExchange&&(!!old.smsf||item.smsf_detected),'aria-label':'SMSF for '+item.source});
const markers=el('span',{class:'ownership-icons'});
const updateMarkers=()=>{const kinds=[...(item.has_vault?['vault']:[]),...(item.extinct||item.kind==='wallet'?['extinct']:[]),(isExchange?'exchange':'wallet'),...(item.multisig?.length?['multisig']:[]),...(item.disc_only?['disc']:item.watch_only?['eye']:[]),...(smsf.checked?['smsf']:[])];if(kinds.length>4)kinds.splice(kinds.indexOf('wallet'),1);markers.replaceChildren(...kinds.concat([null,null,null,null]).slice(0,4).map(kind=>el('span',{class:'ownership-icon-slot','data-icon-kind':kind||''},kind?icon(kind):null)));};
const row=el('tr',{'data-descriptor-id':item.kind==='descriptor'?item.source:''});const updateRow=()=>{row.className=owner.value?'ownership-complete':'ownership-incomplete';owner.setAttribute('aria-invalid',owner.value?'false':'true');updateMarkers();};
const remember=()=>{dirty=true;drafts.set(item.id,{name:item.kind==='descriptor'&&!item.extinct?name.value:item.name,display_name_set:true,owner_id:owner.value==='external'?null:owner.value,external:owner.value==='external',smsf:smsf.checked});updateRow();updateCompletion();};owner.addEventListener('change',()=>{remember();for(const hint of hints?.assign(item.id,owner.value,id=>editors.find(e=>e.item.id===id)?.owner.value)||[]){const peer=editors.find(e=>e.item.id===hint.id);if(peer&&!peer.owner.value){peer.owner.value=hint.owner;peer.remember();}}});smsf.addEventListener('change',remember);if(item.kind==='descriptor'&&!item.extinct)name.addEventListener('input',remember);
row.append(el('td',{},el('span',{class:'ownership-source'},markers,el('strong',{},item.extinct||item.kind==='wallet'?'Extinct Wallet':item.kind==='bitaroo'?'Bitaroo account':item.kind==='descriptor'&&!item.extinct?(item.source_name||item.name):item.source))),el('td',{},name),el('td',{},owner),el('td',{},smsf));updateRow();body.append(row);editors.push({item,name,owner,smsf,remember});}
table.append(body);if(data.ownership_available)page.append(button('Refresh verified balances','outline',()=>action('/api/ownership/save',{rows:assignments(),revision:data.revision},'ownership')));if(data.ownership_ready)page.append(el('div',{class:'info-banner'},'Ownership complete. Address Book and CGT are ready. Changing an assignment automatically verifies balances again.'),el('div',{class:'family-actions'},button('Open Address Book','outline',()=>go('addresses'),'book'),button('Go to CGT setup','primary',()=>go('setup'),'route')));page.append(el('section',{id:'ownership-confirm',class:'card ownership-editor',tabindex:-1},el('div',{class:'builder-stage ownership-stage'},el('strong',{role:'heading','aria-level':'2'},'Stage 2 of 2 - Confirm Ownership')),el('p',{class:'subtle'},'Live descriptor wallet display names can be edited here; historical wallet labels and exchange names stay as supplied. SMSF wallets retain their owner here, but are excluded from that person’s personal CGT. Bitaroo account owners come from Stage 1. Assign an owner to each remaining entry. Bitaroo SMSF accounts are identified by their separate statement uploads. Other exchange rows cannot be marked as SMSF accounts.'),table,completionStatus));updateCompletion();return page;}
return {admin,ownership,avatar};})();
