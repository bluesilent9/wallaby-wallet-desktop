/* Run through node_repl, or with node when available. Tests use synthetic credentials only. */
globalThis.runDesktopAuthChecks=async function(fs,vm,root){
 const source=await fs.readFile(root+'/wallet/assets/password_auth.js','utf8');
 function assert(value,message){if(!value)throw Error(message);}
 function harness(saved=null,networkFailure=false){
  let record=saved?{...saved}:null;const calls=[],dialogs=[],warnings=[];
  class Element{
   constructor(tag){this.tag=tag;this.children=[];this.handlers={};this.value='';this.hidden=false;this.textContent='';}
   append(...items){this.children.push(...items);}
   setAttribute(){} focus(){} showModal(){this.open=true;} close(){this.open=false;} remove(){this.removed=true;}
   addEventListener(kind,fn){this.handlers[kind]=fn;}
   async fire(kind){await this.handlers[kind]({preventDefault(){}});}
  }
  const body=new Element('body');body.append=function(item){this.children.push(item);dialogs.push(item);};
  const fakeOpaque={client:{startLogin:()=>({startLoginRequest:'opaque-blind',clientLoginState:'opaque-state'}),finishLogin:({password})=>password==='Correct!42'?{finishLoginRequest:'opaque-proof'}:null}};
  const sandbox={document:{createElement:tag=>new Element(tag),body},fakeOpaque,console};sandbox.window=sandbox;sandbox.WallabyDesktop={credentialWarning:s=>warnings.push(s)};
  sandbox.fetch=async(path,options)=>{const data=JSON.parse(options.body),action=path.split('.').pop();calls.push({native:action,data});let value;
   if(action==='read')value={password:record?.user_id===data.user_id?record.password:null};
   if(action==='forget'){record=null;value={forgotten:true};}
   if(action==='save'){record={...data};value={saved:true};}
   return {ok:true,json:async()=>value};
  };
  const post=async(path,data)=>{calls.push({remote:path,data});if(path.endsWith('/info'))return {registration_required:false};if(networkFailure)throw Error('Connection failed.');if(path.endsWith('/start'))return {id:'opaque-exchange',response:'opaque-response',server_identity:'a'.repeat(64)};return {user:{id:user.id}};};
  const user={id:'b'.repeat(32),name:'Alice'};
  vm.runInNewContext(source.replace('let modulePromise;','let modulePromise=Promise.resolve(fakeOpaque);'),sandbox);
  const login=()=>sandbox.WallabyAuth.login(user,post);
  function form(){const dialog=dialogs.at(-1),form=dialog.children[0];return {dialog,form,input:form.children[2].children[0],error:form.children[3]};}
  return {calls,dialogs,login,form,user,get record(){return record;}};
 }
 const pause=()=>new Promise(resolve=>setTimeout(resolve,0));
 const cached=harness({user_id:'b'.repeat(32),password:'Correct!42'});await cached.login();assert(cached.dialogs.length===0,'Cached login displayed a password dialog.');assert(!cached.calls.some(c=>c.native==='forget'),'Valid cached credential was deleted.');
 const stale=harness({user_id:'b'.repeat(32),password:'Old!42'}),pending=stale.login();await pause();const form=stale.form();assert(form.error.hidden,'Stale saved password displayed an initial error.');assert(stale.record===null,'Rejected saved password was not deleted.');form.input.value='Wrong!42';await form.form.fire('submit');assert(!form.error.hidden&&form.error.textContent==='The password is incorrect.','Manual failure did not explain incorrect password.');form.input.value='Correct!42';await form.form.fire('submit');await pending;assert(stale.record.password==='Correct!42','Successful manual login was not saved.');assert(form.input.value==='','Password field was not cleared.');
 const switched=harness({user_id:'c'.repeat(32),password:'Another!42'}),switching=switched.login();await pause();assert(switched.record===null,'Switching accounts retained the previous secret.');const switchForm=switched.form();switchForm.input.value='Correct!42';await switchForm.form.fire('submit');await switching;assert(switched.record.user_id===switched.user.id,'New account was not remembered.');
 const network=harness({user_id:'b'.repeat(32),password:'Correct!42'},true);try{await network.login();throw Error('Expected network rejection.');}catch(e){assert(e.message==='Connection failed.','Network failure was mistaken for an incorrect password.');}assert(network.dialogs.length===0&&network.record,'Network failure discarded saved credentials or replayed login.');
 for(const h of [cached,stale,switched])for(const call of h.calls.filter(c=>c.remote))assert(!JSON.stringify(call.data).includes('Correct!42'),'Plaintext account password reached the remote protocol.');
 return {cached_login_without_dialog:true,stale_cache_silent_prompt:true,manual_wrong_password_error:true,successful_password_replaced:true,switch_deletes_old_secret:true,network_failure_not_replayed:true,remote_protocol_has_no_plaintext_password:true};
};
