#!/usr/bin/env python3
"""Read-only compatibility and isolated lifecycle tests for supplied pet code.

The synthetic clock below belongs only to a temporary test state. It never
sets the console clock or advances/replaces the user's actual save.
"""
import argparse,hashlib,importlib.util,json,os,sys
from pathlib import Path

def validate(package,save,share=Path('/usr/share/y2slay')):
    spec=importlib.util.spec_from_file_location('pet_validation_core',share/'pet-service.py');core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
    before=core.read_save(save)
    if before is None and Path(str(save)+'.bak').exists():raise ValueError('Primary save is missing; recover it before updating')
    vm=core.Lua(package)
    try:
        if before is not None:vm.call('pet_validate',before)
        vm.call('pet_init',before,42,1796126400);vm.call('pet_accept')
        snapshot=json.loads(vm.call('pet_dispatch','snapshot',{},1796126400,False,0))
        vm.call('pet_dispatch','ui_open',{},1796126400,False,0)
        frame=json.loads(vm.call('pet_dispatch','ui_frame',{'key':'','operation_id':'installer-probe'},1796126400,False,0))
        for cmd in frame.get('commands',[]):
            if not isinstance(cmd,list) or not cmd or cmd[0] not in ('R','I','S','T'):raise ValueError('Unsupported native drawing command')
            if cmd[0] in ('I','S'):
                rel='art/runtime/'+cmd[1]+'.png' if cmd[0]=='I' else cmd[1]
                asset=(package/rel).resolve();asset.relative_to(package.resolve())
                if not asset.is_file():raise ValueError('Pet renderer asset is missing')
        vm.call('pet_dispatch','ui_close',{},1796126400,False,0)
        # Real journey actions, codec round trip, hatching and post-reopen age.
        blob=vm.eval("local J=require('pet.journey');local S=require('pet.store');local t=1796126400;local s=assert(J.action(J.new(42,t),'start_journey','install-start',{region_id='johto'},t,true));for i=0,2 do s=assert(J.action(s,'warm_egg','install-warm-'..i,{},t+i*60,true)) end;s=J.tick(s,t+600,true);assert(s.team[1].stage~='egg' and s.team[1].stage~='dead');assert(s.utc==t+600);local b=S.pack(s);local restored=assert(S.unpack(b));local id=restored.team[1].id;restored=J.tick(restored,t+660,true);assert(restored.utc==t+660 and restored.team[1].age>=60 and restored.team[1].id==id);return S.pack(restored)")
        reopened=core.Lua(package)
        try:reopened.call('pet_validate',blob);reopened.call('pet_init',blob,42,1796127060);reopened.call('pet_accept');json.loads(reopened.call('pet_dispatch','snapshot',{},1796127060,True,0))
        finally:reopened.l.lua_close(reopened.p)
        if core.read_save(save)!=before:raise ValueError('Save changed during read-only validation')
        return {'compatible':True,'existing_save_checked':before is not None,'existing_save_sha256':hashlib.sha256(before).hexdigest() if before else None,'fixture_hatched':True,'fixture_time_advanced':True,'fixture_save_reopened':True,'clock':'synthetic isolated lifecycle fixture; not a hardware RTC test','hardware_test':False}
    finally:vm.l.lua_close(vm.p)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('package',type=Path);p.add_argument('save',type=Path);p.add_argument('--core-share',type=Path,default=Path('/usr/share/y2slay'));a=p.parse_args()
    try:print(json.dumps(validate(a.package,a.save,a.core_share)))
    except Exception as e:print('PET_COMPATIBILITY_REJECTED '+str(e),file=sys.stderr);raise SystemExit(1)
