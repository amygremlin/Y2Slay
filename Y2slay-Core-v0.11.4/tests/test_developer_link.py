import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from test_shell import BASE, HARNESS
import test_library

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

import sys
sys.path.insert(0, str(BASE/'overlay/usr/share/y2slay'))
dev = load('dev', BASE/'overlay/usr/share/y2slay/developer-link.py')
client = load('client', BASE/'tools/y2dev.py')

class DeveloperTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)/'Y2slay'; self.root.mkdir()
        self.box=self.root/'DeveloperLink'; self.box.mkdir(); self.control=Path(self.tmp.name)/'control';self.control.mkdir()
        self.token='a'*32;self.rid='b'*32
        self.req=self.box/('request-'+self.token+'-'+self.rid+'.json')
        self.result=self.box/('result-'+self.token+'-'+self.rid+'.json')
        self.data={'version':1,'session':self.token,'id':self.rid,'action':'system'}
        dev.atomic_json(self.box/'session.json',{'session':self.token,'active':True})
    def tearDown(self):self.tmp.cleanup()
    def test_validation(self):
        self.req.write_text(json.dumps(self.data));self.assertEqual(dev.validate_request(self.req,self.token),self.data)
        for bad in ({'action':'sh -c id'},{'action':'../../etc/passwd'},{'session':'c'*32},{'id':'../../x'},{'extra':'x'},{'action':{'cmd':'id'}}):
            self.req.write_text(json.dumps(dict(self.data,**bad)));self.assertIsNone(dev.validate_request(self.req,self.token))
        self.req.write_text('{');self.assertIsNone(dev.validate_request(self.req,self.token))
        self.req.write_text('x'*2049);self.assertIsNone(dev.validate_request(self.req,self.token))
        self.req.unlink();self.req.symlink_to('/etc/passwd');self.assertIsNone(dev.validate_request(self.req,self.token))
    def test_owner_identity(self):
        self.assertTrue(dev.owner_identity(os.getpid()));self.assertIsNone(dev.owner_identity(99999999))
    def test_serve_once_and_close(self):
        self.req.write_text(json.dumps(self.data));self.assertTrue(dev.owner_identity(os.getpid()))
        def stop(_): (self.control/'stop').touch()
        with patch.object(dev.time,'sleep',side_effect=stop), patch.object(dev,'diagnostics',return_value={'test':1}) as d:
            dev.serve(self.root,self.control,os.getpid(),dev.owner_identity(os.getpid()),self.token)
        self.assertEqual(d.call_count,1);self.assertEqual(json.loads(self.result.read_text())['data'],{'test':1});self.assertFalse(self.control.exists());self.assertFalse(json.loads((self.box/'session.json').read_text())['active'])
    def test_dead_owner_blocks_work(self):
        self.req.write_text(json.dumps(self.data))
        with patch.object(dev,'diagnostics',side_effect=AssertionError('must not run')):
            dev.serve(self.root,self.control,os.getpid(),'wrong',self.token)
        self.assertFalse(self.result.exists())
    def test_snapshot_does_not_collect_save(self):
        (self.root/'PetData').mkdir();(self.root/'PetData'/'save').write_text('PRIVATE-SAVE')
        (self.root/'game-result.txt').write_text('x'*40000);data=dev.diagnostics(self.root,'snapshot')
        self.assertNotIn('PRIVATE-SAVE',json.dumps(data));self.assertIn('cpu_policy',data);self.assertIn('battery_sample',data);self.assertEqual(len(data['logs']['game-result.txt']),32768)
    def test_client_roundtrip_fake_transport(self):
        state={'version':1,'session':self.token,'active':True};sent={}
        def fake(binary,mode,remote,local):
            if remote=='session.json': local.write_text(json.dumps(state));return 0
            if mode=='put':sent.update(json.loads(local.read_text()));self.assertEqual(remote,'request-'+self.token+'-'+sent['id']+'.json');return 0
            self.assertEqual(remote,'result-'+self.token+'-'+sent['id']+'.json');local.write_text(json.dumps(dict(sent,ok=True,data={'test':1})));return 0
        with patch.object(client,'transfer',side_effect=fake):self.assertEqual(client.request(Path('fake'),'usb')['data'],{'test':1})
    def test_client_rejects_inactive(self):
        def fake(binary,mode,remote,local):local.write_text(json.dumps({'version':1,'session':self.token,'active':False}));return 0
        with patch.object(client,'transfer',side_effect=fake), self.assertRaises(RuntimeError):client.request(Path('fake'),'usb')
    def test_no_boot_service_or_session_worker(self):
        self.assertNotIn('developer-link.py',(BASE/'overlay/usr/sbin/y2slay-session').read_text())
        self.assertFalse(any('dev' in p.name for p in (BASE/'overlay/etc/init.d').iterdir()))
    def test_ui_explicit_start_and_close(self):
        t=test_library.LibraryTests();t.setUp()
        try:
            events='{{800,276},{1000,306},{1600,276},{1800,306},{1900,274},{2000,306},{2700,306},{3100,280},{3500,304},{4200,27,12}}'
            h=HARNESS.replace('package.preload.ffi=function() return {','package.preload.ffi=function() return {C={getpid=function()return 123 end},')
            h=h.replace("dofile('software.lua')", "local calls={};os.execute=function(s) calls[#calls+1]=s;return true end;dofile('software.lua');assert(#calls==2 and calls[1]:match('developer%-link.py start') and calls[2]:match('developer%-link.py stop'))")
            t.lua('local scenario="unavailable";local events='+events+'\n'+h)
        finally:t.tearDown()
