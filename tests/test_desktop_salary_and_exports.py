"""Synthetic coverage of protected Desktop salary and export operations."""
from copy import deepcopy
import csv
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import unittest
from unittest.mock import patch

from desktop_broker import Broker
from desktop_salary_vault import PATH, SalaryVault
from desktop_vault import VaultError
from diagnostics import LocalActionFailure
from desktop_local import test_wallet_password as check_wallet_password

SERVER='a'*64
SCOPE=SERVER+'/'+'b'*32
FIXTURE='fixture-12!'
NEXT='fixture-34?'
AMOUNT='11324.25'


class SalaryFixture:
    def __init__(self,legacy=None):
        self.record={'version':1,'server_id':SERVER,'revision':0,'envelope':None,
                     'legacy_revision':legacy,'recovery_required':False}
        self.wire=[]
        self.mode=None

    def __call__(self,path,data):
        self.wire.append((path,deepcopy(data)))
        if self.mode=='outage':
            return 503,{}
        if path==PATH+'/migrate':
            return 200,{'version':1,'server_id':SERVER,'legacy_revision':self.record['legacy_revision'],
                        'inputs':{'other_income':AMOUNT}}
        if data is None:
            return 200,deepcopy(self.record)
        if data['expected_revision']!=self.record['revision'] or self.mode=='conflict':
            return 409,{}
        self.record.update(revision=self.record['revision']+1,envelope=deepcopy(data['envelope']),
                           recovery_required=False,legacy_revision=None)
        if self.mode=='lost':
            self.mode=None
            raise OSError('Fixture reply lost')
        return 200,deepcopy(self.record)


class SalaryTests(unittest.TestCase):
    def test_migration_cross_device_atomic_wrap_and_recovery(self):
        fixture=SalaryFixture(7)
        first=SalaryVault(SCOPE,fixture)
        first.activate(FIXTURE)
        self.assertEqual(first.load()['inputs']['other_income'],AMOUNT)
        self.assertEqual(sum(path.endswith('/migrate') for path,_ in fixture.wire),1)
        second=SalaryVault(SCOPE,fixture)
        second.activate(FIXTURE)
        self.assertEqual(second.load()['inputs']['other_income'],AMOUNT)
        original=deepcopy(fixture.record['envelope'])
        plan,future=first.password_change(NEXT)
        self.assertIsNone(future)
        self.assertEqual(plan['expected_revision'],1)
        fixture.record['envelope']['wrap']=plan['wrap']
        fixture.record['revision']+=1
        first.password_changed(plan,future)
        self.assertEqual(first.load()['inputs']['other_income'],AMOUNT)
        self.assertEqual(original['data'],fixture.record['envelope']['data'])
        fixture.record.update(recovery_required=True)
        reset=SalaryVault(SCOPE,fixture)
        reset.activate(FIXTURE)
        self.assertTrue(reset.load()['can_replace'])
        saved=deepcopy(fixture.record)
        with self.assertRaisesRegex(VaultError,'previous password'):
            reset.recover(saved['revision'],'incorrect')
        self.assertEqual(fixture.record,saved)
        reset.recover(saved['revision'],NEXT)
        self.assertEqual(reset.load()['inputs']['other_income'],AMOUNT)
        self.assertEqual(fixture.record['envelope']['data'],original['data'])
        self.assertNotIn(AMOUNT,json.dumps(fixture.wire))

    def test_lost_reply_is_reconciled_without_repeat_and_conflict_does_not_replace(self):
        fixture=SalaryFixture()
        vault=SalaryVault(SCOPE,fixture)
        vault.activate(FIXTURE)
        fixture.mode='lost'
        self.assertEqual(vault.save('start',0,{'other_income':AMOUNT})['revision'],1)
        self.assertEqual(sum(data is not None for _,data in fixture.wire),1)
        saved=deepcopy(fixture.record)
        fixture.mode='conflict'
        with self.assertRaisesRegex(VaultError,'changed'):
            vault.save('save',1,{})
        fixture.mode='outage'
        with self.assertRaises(VaultError):
            vault.load()
        self.assertEqual(fixture.record,saved)

    def test_other_profile_cannot_decrypt_and_replacement_is_explicit(self):
        fixture=SalaryFixture()
        vault=SalaryVault(SCOPE,fixture)
        vault.activate(FIXTURE)
        vault.save('start',0,{'other_income':AMOUNT})
        alien=SalaryVault(SERVER+'/'+'c'*32,fixture)
        alien.activate(FIXTURE)
        with self.assertRaises(VaultError):
            alien.load()
        with self.assertRaises(VaultError):
            alien.recover(1,replace=True)
        fixture.record['recovery_required']=True
        reset=SalaryVault(SCOPE,fixture)
        reset.activate(NEXT)
        self.assertTrue(reset.load()['can_replace'])
        self.assertFalse(reset.recover(1,replace=True)['started'])
        self.assertNotEqual(vault.envelope['vault_id'],reset.envelope['vault_id'])

    def test_pure_salary_calculation(self):
        from desktop_salary_calculate import calculate
        user={'id':'b'*32,'name':'Fixture user','date_of_birth':'01/01/1980'}
        context={'user':user,'users':[user],'start':'2027-07-01','end':'2028-06-30',
                 'financial_year':'2027-28','wallets':[],'tax_tables':{},'price_aud':'100000'}
        def no_funding(_):
            self.fail('No funding RPC should be attempted for an incomplete plan.')
        result=calculate({'frequency':'monthly','price_aud':'100000'},context,{},no_funding)
        self.assertEqual(result['payday_count'],12)
        self.assertFalse(result['funding_template']['ready'])

    def test_funded_payday_calculates_tax_and_reserves_local_preview_fee(self):
        from desktop_salary_calculate import calculate
        user={'id':'b'*32,'name':'Fixture user','date_of_birth':'01/01/1980'}
        wallet={'id':'funding','name':'Fixture funds','kind':'descriptor','owner_id':user['id'],
                'btc':'1','cash_aud':'0','smsf':False,'cost_basis_aud':'10000',
                'planning_lots':[{'quantity_btc':'1','cost_aud':'10000','acquired':'2025-01-01'}]}
        context={'user':user,'users':[user],'start':'2027-07-01','end':'2028-06-30',
                 'financial_year':'2027-28','wallets':[wallet,{'id':'distributor','kind':'descriptor'}],
                 'tax_tables':{'data':{'tables':[{'year':2027,'until':2027,'source':'fixture',
                     'brackets':[{'upper':'18000','rate':'0'},{'upper':None,'rate':'.3'}]}]}},
                 'price_aud':'100000'}
        inputs={'frequency':'monthly','price_aud':'100000','schedule_set':True,'include_lito':False,
                'distribution_id':'distributor','sources':[{'id':'funding','mode':'lifetime'}],
                'people':[{'id':user['id'],'target':'1000'}],
                'fee_edges':[{'from':'funding','rate':'2'}]}
        def preview(value):
            self.assertEqual(value['receivers'],{'distributor':'synthetic address'})
            return {'state':'ready','wallet_fees_sats':{'funding':500},'fee_sats':500}
        result=calculate(inputs,context,{'distributor':'synthetic address'},preview)
        self.assertTrue(result['tax_complete'])
        self.assertTrue(result['funding_template']['ready'])
        self.assertEqual(result['funding_template']['annual_fee_aud'],'6.00')
        self.assertEqual(result['network_fees_aud'],'6.00')


class LocalActions(unittest.TestCase):
    def test_mempool_tracking_is_profile_scoped_and_confirmation_only_removes_match(self):
        with TemporaryDirectory() as path, patch('desktop_broker.data_root',return_value=Path(path)):
            broker=Broker()
            broker.dispatch('mempool.pending',{'scope':SCOPE,'txid':'1'*64})
            broker.dispatch('mempool.confirmed',{'scope':SCOPE,'txid':'2'*64})
            self.assertEqual(Broker().dispatch('mempool.read',{'scope':SCOPE}),{'txid':'1'*64})
            self.assertEqual(broker.dispatch('mempool.read',{'scope':SERVER+'/'+'c'*32}),{'txid':None})
            broker.dispatch('mempool.confirmed',{'scope':SCOPE,'txid':'1'*64})
            self.assertEqual(Broker().dispatch('mempool.read',{'scope':SCOPE}),{'txid':None})

    def test_local_password_test_uses_zero_timeout_and_distinguishes_password_from_rpc(self):
        calls=[]
        failure=[None]
        def rpc(core,method,args=None,wallet=None,**kwargs):
            calls.append((method,args,wallet))
            if method=='listwallets':
                return ['fixture']
            if method=='getwalletinfo':
                return {'unlocked_until':0,'private_keys_enabled':True}
            if method=='walletpassphrase' and failure[0]:
                raise failure[0]
        workspace=SimpleNamespace(ops=SimpleNamespace(core=None),rename_guard=lambda:None,environment={})
        with patch('desktop_local.rpc',side_effect=rpc), patch('wallet_setup.secret_dialog',return_value='synthetic'), patch('activity_log.event'):
            self.assertEqual(check_wallet_password(workspace,'fixture',None),{'result':'correct'})
            self.assertEqual(calls[-2:],[('walletpassphrase',['synthetic',0],'fixture'),('walletlock',[],'fixture')])
            failure[0]=LocalActionFailure('wallet_passphrase_incorrect','Fixture')
            self.assertEqual(check_wallet_password(workspace,'fixture',None),{'result':'incorrect'})
            failure[0]=OSError('RPC unavailable')
            with self.assertRaises(OSError):
                check_wallet_password(workspace,'fixture',None)
