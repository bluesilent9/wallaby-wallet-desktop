/* Exercise the production desktop poll/autologin scheduler with synthetic data. */
globalThis.runDesktopAutoLoginChecks=async function(fs,vm,root){
 const source=await fs.readFile(root+'/wallet/assets/desktop.js','utf8');
 let connected=true,saved='b'.repeat(32),calls=[],reads=0;
 const family={loaded:true,user:null,users:[{id:saved,name:'Alice'}]};
 const context={window:null,document:{querySelector:()=>null,addEventListener(){}},setInterval(){},setTimeout,console,location:{hash:'#/admin',origin:'http://local'},crypto:{getRandomValues:a=>a},URL};context.window=context;context.addEventListener=()=>{};
 context.fetch=async path=>{let value;
  if(path.endsWith('/state'))value={core:false,server:connected,logged_in:!!family.user,scope:family.user?'scope':null,settings:{server_enabled:connected,core_enabled:false,config:{hostname:'wallet.example',ssh_user:'test',ssh_port:22}}};
  else if(path.endsWith('/credentials')){reads++;value={user_id:saved};}
  else if(path.endsWith('/notices'))value={sidebar_counts:{},pending:[]};
  else value=null;
  return {ok:true,json:async()=>value};
 };
 vm.runInNewContext(source,context);
 context.WallabyDesktop.init({getFamily:()=>family,getReport:()=>null,getNotices:()=>({}),render(){},updateHeader(){},loadFamily:async()=>{},login:async id=>{calls.push(id);family.user={id};},toast:()=>{}});
 const pause=()=>new Promise(resolve=>setTimeout(resolve,0));await pause();await pause();
 if(calls.length!==1||calls[0]!==saved)throw Error('The saved account was not logged in automatically.');
 family.user=null;saved=null;await context.WallabyDesktop.poll(true);await pause();
 if(calls.length!==1)throw Error('Logging out retriggered automatic login.');
 connected=false;await context.WallabyDesktop.poll(true);connected=true;await context.WallabyDesktop.poll(true);await pause();
 if(calls.length!==1||reads!==2)throw Error('Reconnect did not recheck the deleted credential record.');
 return {server_connection_triggers_saved_account_login:true,logout_does_not_relogin:true,reconnect_rechecks_saved_credential:true};
};
