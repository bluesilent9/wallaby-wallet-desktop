"""Opaque draft CAS alongside a deliberately independent, legacy web draft."""
import copy
import json
from datetime import datetime,timezone

from desktop_drafts import PATH, checked_record, revision_number
from fixture_template_vault_server import Fixture, SERVER, USER
from test_desktop_workflow import A as FLOW_A, B as FLOW_B
from desktop_workflow import DELETE_PENDING, PATH as WORKFLOW_PATH
from desktop_transaction_preview import PREVIEW_PATH
from test_desktop_preparation import PATH as PREPARATION_PATH, RemoteFixture, SOURCE as FUNDING, ADDRESS as PAYMENT_ADDRESS

SOURCE = 'fixture-source-resource'
DESTINATION = 'fixture-destination-resource'
ADDRESS = 'fixture-private-planning-address'
PLAN_NAME = 'Private encrypted fixture plan'
OTHER_USER = 'a1'*16
DISCOVERED = '4'*64
UNNAMED = '5'*64
AMBIGUOUS = ('6'*64,'7'*64)
DUPLICATE = '8'*64


def resource(kind, source):
    return json.dumps([kind,source],separators=(',',':'))


CATALOGUE_EXPECTED = [
    (resource('bitaroo',USER),'Bitaroo Exchange · Fixture User',False),
    (resource('bitaroo',OTHER_USER),'Bitaroo Exchange · Second Fixture User',False),
    (resource('bitaroo',USER+':smsf'),'Bitaroo SMSF Exchange · Fixture User',False),
    (resource('descriptor',DISCOVERED),'Confirmed fixture wallet · Fixture User',False),
    (resource('wallet','Recorded hardware wallet'),'Recorded hardware wallet · Someone else / external',False),
    (resource('descriptor',UNNAMED),'Wallet name unavailable · Fixture User',True),
    *((resource('descriptor',ident),'Unresolved pair · Fixture User · Name is ambiguous',True)
      for ident in AMBIGUOUS),
]
TEMPLATE_DIAGRAM = {
    'nodes':[{'id':'network-fee','x':400,'y':330},{'id':SOURCE,'x':70,'y':95},
             {'id':DESTINATION,'x':450,'y':110},{'id':'receive-fixture-unresolved','x':640,'y':100}],
    'edges':[{'from':SOURCE,'to':DESTINATION,'amount_sats':'1234567','fee_rate':'0'},
             {'from':SOURCE,'to':'network-fee','amount_sats':'0','fee_rate':'2.45'}],
}
WEB = {'workspace':{'id':'fixture-web-workspace','revision':3,'operations':[],
                    'draft':{'draftId':'fixture-web-payday','template':{'name':'Browser Payday'},
                             'nodes':[{'id':'network-fee','x':1,'y':2}],'edges':[]}}}


def preview_snapshot():
    wallets=[]
    for wallet,values,offset in ((FLOW_A,(90_000,64_000,18_000),1),(FLOW_B,(35_000,17_000),4)):
        wallets.append({'wallet_id':wallet,'status':'ready','available_sats':sum(values),'locked_sats':1_000,
                        'change_script_bytes':22,'change_dust_sats':294,
                        'coins':[{'id':f'{offset+i:032x}','sats':value,'weight':273,'witness':True}
                                 for i,value in enumerate(values)]})
    return {'version':1,'server_id':SERVER,'state':'ready',
            'observed_utc':datetime.now(timezone.utc).isoformat().replace('+00:00','Z'),
            'age_seconds':0,'max_age_seconds':60,'tip':{'height':100,'hash':'9'*64},'wallets':wallets}


class DraftFixture(Fixture):
    def __init__(self, opaque, password):
        super().__init__(opaque,password)
        self.users.append({'id':OTHER_USER,'name':'Second Fixture User'})
        self.draft_supported=True
        self.preparation_fixture=None
        self.workflow_fixture=None
        self.explorer_queries=[]
        self.explorer_confirmed=False
        self.explorer_delay_count=0
        self.salary_record=None
        self.workflow_conflict=None
        self.preview_supported=True
        self.preview_data=preview_snapshot()
        self.lose_cancel_reply=False
        self.hard_delete_supported=False
        self.hard_delete_refused=False
        self.hard_delete_ids=set()
        self.hard_delete_calls=[]
        self.workflow_node_ready=True
        self.workflow_node_connected=True
        self.draft_fault=None
        self.drafts={}
        self.owner_by_token={}
        self.web=copy.deepcopy(WEB)
        self.before_draft_write=None

    def family(self,user):
        value=super().family(user)
        if user:
            value['builders']['transaction']=copy.deepcopy(self.web)
            value['active_transaction']='legacy-browser-transaction'
            value['address_book']={'entries':[
                {'id':SOURCE,'name':'Synthetic source','owner_id':USER,'kind':'descriptor',
                 'status':'available','addresses':[{'address':'fixture-source-address'}]},
                {'id':DESTINATION,'name':'Synthetic destination','owner_id':USER,'kind':'descriptor',
                 'status':'available','addresses':[{'address':ADDRESS}]},
                *({'id':resource('bitaroo',source),'kind':'bitaroo','source':source,'owner_id':owner,'smsf':smsf}
                  for source,owner,smsf in ((USER,USER,False),(OTHER_USER,OTHER_USER,False),(USER+':smsf',USER,True))),
                *({'id':resource('descriptor',source),'kind':'descriptor','source':source,'owner_id':USER}
                  for source in (DISCOVERED,UNNAMED,*AMBIGUOUS,DUPLICATE,DUPLICATE)),
                {'id':resource('wallet','Recorded hardware wallet'),'source':'Recorded hardware wallet','kind':'wallet'},
            ]}
            value['ownership']=[
                {'id':resource('descriptor',DISCOVERED),'kind':'descriptor','confirmed':True,
                 'name':'Confirmed fixture wallet','owner_id':USER},
                {'id':resource('wallet','Recorded hardware wallet'),'kind':'wallet','confirmed':True,'external':True},
            ]
            value['descriptors']={'wallets':[
                {'id':DISCOVERED,'name':'Original fixture wallet','watch_only':True},
                {'id':UNNAMED,'name':UNNAMED},
                *({'id':ident,'name':'Unresolved pair'} for ident in AMBIGUOUS),
            ]}
            if self.preparation_fixture:
                value['address_book']['entries'].append(
                    {'id':FUNDING,'name':'Spendable fixture wallet','kind':'descriptor','owner_id':USER,
                     'source':json.loads(FUNDING)[1],'status':'available','addresses':[{'address':PAYMENT_ADDRESS}]})
                value['ownership'].append({'id':FUNDING,'kind':'descriptor','confirmed':True,
                                           'name':'Spendable fixture wallet','owner_id':USER})
            if self.workflow_fixture:
                value['balance_report']={'balances':{'wallets':[
                    {'resource_id':FLOW_A,'name':'Payday wallet A','owner_name':'Fixture User','btc':'1.24516685','aud':'124516.69'},
                    {'resource_id':FLOW_B,'name':'Payday wallet B','owner_name':'Second Fixture User','btc':'0.75','aud':'75000.00'},
                ]}}
                for ident,owner,name in ((FLOW_A,USER,'Payday wallet A'),(FLOW_B,OTHER_USER,'Payday wallet B')):
                    value['address_book']['entries'].append({'id':ident,'name':name,'kind':'descriptor','owner_id':owner,
                        'source':json.loads(ident)[1],'status':'available','addresses':[{'address':self.workflow_fixture.address}]})
                    value['ownership'].append({'id':ident,'kind':'descriptor','confirmed':True,'name':name,'owner_id':owner})
                for row in value['address_book']['entries']:
                    if row['id']==DESTINATION:row['addresses']=[{'address':self.workflow_fixture.address}]
        return value

    def dispatch(self,path,method,token,value):
        if self.salary_record is not None and self.sessions.get(token):
            if path=='/api/client/v1/salary-vault':
                if method=='POST':
                    assert set(value)=={'action','expected_revision','legacy_revision','envelope'}
                    if value['expected_revision']!=self.salary_record['revision']:
                        return 409,{'error':'Synthetic salary conflict'}
                    self.salary_record.update(revision=value['expected_revision']+1,envelope=copy.deepcopy(value['envelope']))
                return 200,copy.deepcopy(self.salary_record)
            if path=='/api/salary/context' and method=='GET':
                user={'id':USER,'name':'Fixture User','date_of_birth':'01/01/1980'}
                return 200,{'user':user,'users':[user],'start':'2027-07-01','end':'2028-06-30',
                           'timezone':'Australia/Sydney','financial_year':'2027–28','wallets':[],
                           'price_aud':'100000','tax_tables':{}}
        if self.workflow_fixture and self.sessions.get(token):
            if path=='/api/client/v1/capabilities':
                code,result=super().dispatch(path,method,token,value)
                return code,{**result,'node_connected':self.workflow_node_connected,'node_ready_for_builders':self.workflow_node_ready,
                             'transaction_workflow_version':2,'transaction_workflow_auto_send_version':1,
                             'pending_attempt_delete_v1':self.hard_delete_supported,
                             **({'transaction_preview_inputs_version':1} if self.preview_supported else {})}
            if path.startswith('/api/explorer?q='):
                txid=path.split('=',1)[1]
                self.explorer_queries.append(txid)
                if self.explorer_delay_count:
                    self.explorer_delay_count-=1
                    return 200,{'kind':'transaction','available':False,'query':txid,'status':'not_found',
                                'message':'Synthetic transaction not indexed yet.'}
                return 200,{'kind':'transaction','available':True,'query':txid,
                            'transaction':{'txid':txid,'fee':1000,'fee_rate':2,'vsize':500,
                            'size':500,'weight':2000,'version':2,'locktime':0,'vin':[],'vout':[],
                            'status':{'confirmed':self.explorer_confirmed,'confirmations':int(self.explorer_confirmed)}}}
            if path==PREVIEW_PATH and self.preview_supported and method=='GET':
                return 200,copy.deepcopy(self.preview_data)
            if path==DELETE_PENDING and self.hard_delete_supported:
                assert method=='POST' and set(value)=={'request_id'}
                ident=value['request_id']
                self.hard_delete_calls.append(ident)
                if self.hard_delete_refused:
                    return 409,{'code':'broadcast_complete'}
                if self.workflow_fixture.remote and ident==self.workflow_fixture.remote['request_id']:
                    self.workflow_fixture.remote=None
                    self.hard_delete_ids.add(ident)
                if ident in self.hard_delete_ids:
                    return 200,{'version':1,'deleted':ident}
                return 404,{'error':'Unavailable'}
            if path==WORKFLOW_PATH or path.startswith(WORKFLOW_PATH+'/'):
                if path==WORKFLOW_PATH and method=='POST' and self.workflow_conflict:
                    return 409,self.workflow_conflict
                if method=='GET' and self.workflow_fixture.remote is None:
                    return 404,{'error':'Submitted transaction not found.'}
                response=self.workflow_fixture.call(path,value)
                if path.endswith('/automatic-broadcast-nodes'):
                    return 200,response
                response['server_id']=SERVER
                for row in response['requirements']:row['owner_id']=USER if row['wallet_id']==FLOW_A else OTHER_USER
                if path.endswith('/cancel') and self.lose_cancel_reply:
                    self.lose_cancel_reply=False
                    return 503,{'error':'Fixture reply interrupted.'}
                if path.endswith('/send-automatic'):
                    response['state']='broadcast_pending'
                    response['broadcast_nodes']=[]
                    response['broadcast']={'node_id':value['node_id'],'state':'pending','txid':None}
                    self.workflow_fixture.remote.update(state=response['state'],broadcast=response['broadcast'],broadcast_nodes=[])
                return 200,response
        if self.preparation_fixture and self.sessions.get(token):
            if path=='/api/client/v1/capabilities':
                code,result=super().dispatch(path,method,token,value)
                return code,{**result,'transaction_preparation_version':1}
            if path==PREPARATION_PATH or path.startswith(PREPARATION_PATH+'/'):
                return 200,self.preparation_fixture(path,value)
        if path==PATH:
            if not self.sessions.get(token):
                return 403,{'error':'Session invalid.'}
            if self.draft_fault:
                return self.draft_fault
            if not self.draft_supported:
                return 404,{'error':'Unsupported client endpoint or protocol version.'}
            account=self.owner_by_token.get(token,USER)
            current=self.drafts.get(account,{'revision':0,'draft':None})
            if method=='POST':
                if self.before_draft_write:
                    hook,self.before_draft_write=self.before_draft_write,None
                    hook()
                    current=self.drafts.get(account,{'revision':0,'draft':None})
                if set(value)!={'expected_revision','draft'}:
                    raise ValueError('Unexpected opaque draft fields.')
                expected=revision_number(value['expected_revision'])
                if expected!=current['revision']:
                    return 409,{'error':'Draft revision conflict.'}
                current=checked_record({'revision':expected+1,'draft':value['draft']})
                self.drafts[account]=current
            return 200,{'version':1,'server_id':SERVER,**current}
        if path=='/api/builders/transaction':
            return (200,copy.deepcopy(self.web)) if self.sessions.get(token) else (403,{'error':'Session invalid.'})
        if path=='/api/builders/transaction/save':
            if not self.sessions.get(token):
                return 403,{'error':'Session invalid.'}
            self.web['workspace']['draft']=copy.deepcopy(value['draft'])
            self.web['workspace']['revision']+=1
            return 200,copy.deepcopy(self.web)
        return super().dispatch(path,method,token,value)
