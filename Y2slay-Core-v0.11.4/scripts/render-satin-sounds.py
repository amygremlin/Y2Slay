"""Capture the actual worker's generated PCM with a mock LOVE audio sink."""
from pathlib import Path
import sys, wave, struct
base=Path(__file__).resolve().parents[1];sys.path.insert(0,str(base/'tests'))
import test_audiobooks
fixture=test_audiobooks.AudiobookTests();fixture.setUp()
try:
    fixture.lua(r'''local idx=0
love={timer={sleep=function()end},sound={newSoundData=function(n,r,b,c)
 idx=idx+1;local f=assert(io.open('chirp'..idx,'w'))
 return {setSample=function(_,i,v)f:write(string.format('%.9f\n',v))end,release=function()f:close()end}
end},audio={newSource=function()return {stop=function()end,setVolume=function()end,play=function()end}end},filesystem={},event={quit=function()end}}
dofile('main.lua');love.load();local f=assert(io.open('commands','a'));f:write('ui_sound move 0.16\nui_sound accept 0.16\nui_sound back 0.16\n');f:close();love.update(.1);assert(idx==3)''')
    samples=[]
    for i in range(1,4):
        # Raw sample waveforms, normalized only by the actual configured UI gain.
        vals=[float(v) for v in (fixture.d/f'chirp{i}').read_text().splitlines()]
        samples.extend(round(v*.16*32767) for v in vals);samples.extend([0]*4800)
    with wave.open(str(base/'preview-satin-sounds.wav'),'wb') as out:
        out.setparams((1,2,16000,0,'NONE','not compressed'));out.writeframes(struct.pack('<'+'h'*len(samples),*samples))
finally:fixture.tearDown()
