/* Account passwords stay in the protected client and the OS credential wallet. */
window.WallabyAuth=(()=>{'use strict';
let modulePromise;
const requirements='Use 8–1,024 characters, including at least one digit and one punctuation or symbol character.';
function passwordError(value){return value.length<8||value.length>1024||!/[0-9]/.test(value)||!/[\p{P}\p{S}]/u.test(value)?requirements:'';}
const keyStretching={'argon2id-custom':{iterations:3,memory:65536,parallelism:1}};
const load=()=>modulePromise||(modulePromise=import('/assets/opaque.js').then(async m=>{await m.ready;return m;}));
async function native(action,data={}){const r=await fetch('/desktop/api/credential.'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}),v=await r.json();if(!r.ok)throw Error(v.error||'Remembered login unavailable.');return v;}
async function exchange(user,password,post,vault){
 const opaque=await load(),start=opaque.client.startLogin({password});
 const reply=await post('/api/auth/start',{user_id:user.id,mode:'login',request:start.startLoginRequest});
 const proof=opaque.client.finishLogin({password,clientLoginState:start.clientLoginState,loginResponse:reply.response,identifiers:{client:user.id,server:reply.server_identity},keyStretching});
 if(!proof){const e=Error('The password is incorrect.');e.badPassword=true;throw e;}
 const result=await post('/api/auth/finish',{id:reply.id,request:proof.finishLoginRequest});
 if(vault){
  try{await vault('activate',{password});}
  catch{window.WallabyDesktop?.credentialWarning('Signed in. The encrypted template vault needs attention in Administration.');}
 }
 return result;
}
async function login(user,post,vault,{switching=false}={}){
 const meta=await post('/api/auth/info',{user_id:user.id});if(meta.registration_required)throw Error('Set up this account password through the server web interface first.');
 let saved=null;try{saved=await native('read',{user_id:user.id});}catch{}
 if(saved?.password){
  try{return await exchange(user,saved.password,post,vault);}catch(e){if(!e.badPassword)throw e;await native('forget');}finally{saved.password='';saved=null;}
 }else if(!switching){await native('forget');}
 return new Promise((resolve,reject)=>{
  const dialog=document.createElement('dialog');dialog.className='password-dialog';
  const form=document.createElement('form'),heading=document.createElement('h2'),description=document.createElement('p'),password=document.createElement('input'),error=document.createElement('p'),submit=document.createElement('button'),cancel=document.createElement('button');
  heading.textContent='Log in as '+user.name;description.textContent='Your login is remembered securely in KDE Wallet until you log out or change users.';
  password.type='password';password.required=true;password.autocomplete='current-password';password.maxLength=1024;password.setAttribute('aria-label','Password');
  submit.type='submit';submit.className='button primary';submit.textContent='Log in';cancel.type='button';cancel.className='button outline';cancel.textContent='Cancel';error.className='error-banner';error.hidden=true;
  const finish=(result,err)=>{password.value='';dialog.close();dialog.remove();err?reject(err):resolve(result);};cancel.onclick=()=>finish(null,Object.assign(new Error('Login cancelled.'),{cancelled:true}));dialog.addEventListener('cancel',e=>{e.preventDefault();finish(null,Object.assign(new Error('Login cancelled.'),{cancelled:true}));});
  const label=document.createElement('label');label.textContent='Password';label.append(password);form.append(heading,description,label,error,submit,cancel);dialog.append(form);document.body.append(dialog);dialog.showModal();password.focus();
  form.addEventListener('submit',async e=>{e.preventDefault();submit.disabled=true;cancel.disabled=true;error.hidden=true;
   try{
    const result=await exchange(user,password.value,post,vault);
    try{if(switching)await native('forget');await native('save',{user_id:user.id,password:password.value});}catch(e){window.WallabyDesktop?.credentialWarning(e.message);}
    finish(result);
   }catch(e){error.hidden=false;error.textContent=e.badPassword?'The password is incorrect.':e.message||'Login failed.';password.value='';submit.disabled=false;cancel.disabled=false;password.focus();}
  });
 });
}
async function replacePassword(user,password,vault){
 const opaque=await load();
 const registration=opaque.client.startRegistration({password});
 const initial=await vault('password.begin',{request:registration.registrationRequest});
 const identifiers={client:user.id,server:initial.server_id};
 const record=opaque.client.finishRegistration({password,clientRegistrationState:registration.clientRegistrationState,
  registrationResponse:initial.response,identifiers,keyStretching});
 const login=opaque.client.startLogin({password});
 const reply=await vault('password.prove',{id:initial.id,record:record.registrationRecord,request:login.startLoginRequest});
 if(reply.server_id!==initial.server_id)throw Error('Wallaby Dashboard identity changed.');
 const proof=opaque.client.finishLogin({password,clientLoginState:login.clientLoginState,
  loginResponse:reply.response,identifiers,keyStretching});
 if(!proof)throw Error('The new password could not be verified.');
 await vault('password.commit',{id:reply.id,request:proof.finishLoginRequest,password});
 try{await native('save',{user_id:user.id,password});}
 catch(e){window.WallabyDesktop?.credentialWarning(e.message);}
}
function changePassword(user,vault,post,onDone){
 const dialog=document.createElement('dialog');
 dialog.className='password-dialog';
 const form=document.createElement('form'),heading=document.createElement('h2'),description=document.createElement('p');
 heading.textContent='Change account password';
 description.textContent='Enter your current password, then enter and confirm a new password. If Wallaby Dashboard asks you to sign in again, do that before retrying.';
 const current=document.createElement('input'),password=document.createElement('input'),again=document.createElement('input'),error=document.createElement('p');
 for(const input of [current,password,again]){input.type='password';input.required=true;input.maxLength=1024;input.autocomplete='new-password';}
 current.autocomplete='current-password';
 const label=(text,input)=>{const node=document.createElement('label');node.textContent=text;node.append(input);return node;};
 const save=document.createElement('button'),cancel=document.createElement('button');
 save.type='submit';save.className='button primary';save.textContent='Change password';
 cancel.type='button';cancel.className='button outline';cancel.textContent='Cancel';
 error.setAttribute('role','alert');error.className='error-banner';error.hidden=true;
 const close=()=>{current.value='';password.value='';again.value='';dialog.close();dialog.remove();};
 cancel.onclick=close;dialog.addEventListener('cancel',e=>{e.preventDefault();if(!save.disabled)close();});
 form.append(heading,description,label('Current password',current),label('New password',password),label('Confirm new password',again),error,save,cancel);
 dialog.append(form);document.body.append(dialog);dialog.showModal();current.focus();
 form.addEventListener('submit',async e=>{
  e.preventDefault();
  const message=passwordError(password.value)||(password.value!==again.value?'The two passwords do not match.':'');
  if(message){error.textContent=message;error.hidden=false;return;}
  save.disabled=cancel.disabled=true;error.hidden=true;
  try{await post('/api/auth/info',{user_id:user.id});await exchange(user,current.value,post,vault);
   current.value='';await replacePassword(user,password.value,vault);close();onDone();}
  catch(e){error.textContent=e.message;error.hidden=false;current.value=password.value=again.value='';save.disabled=cancel.disabled=false;current.focus();}
 });
}
return {login,passwordError,changePassword};})();
