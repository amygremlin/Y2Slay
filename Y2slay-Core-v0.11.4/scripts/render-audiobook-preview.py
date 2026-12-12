"""Render the actual embedded Lua with mock SDL draw capture, not target screenshots."""
import os
import sys
import tempfile
from pathlib import Path
from PIL import Image

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'tests'))
from test_library import extract
from test_shell import run_lua, HARNESS

out = BASE / ('previews/device-polish/dark' if '--dark' in sys.argv else 'previews/device-polish/light') if '--shell' in sys.argv else BASE / 'previews/audiobooks'
if '--wallpapers' in sys.argv:out=BASE/'previews/v1-foundation/wallpapers'
if '--updates' in sys.argv:out=BASE/'previews/v1-foundation/updates'
if '--adam-battery' in sys.argv:out=BASE/'previews/v1-foundation/adam-battery'
if '--psx' in sys.argv:out=BASE/'previews/playstation'
out.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    os.chdir(root)
    os.environ['Y2SLAY_IPC'] = tmp
    extract(root)
    if '--dark' in sys.argv:(root/'appearance.txt').write_text('dark\n')
    (root / 'thumbs').mkdir()
    (root / 'commands').touch()
    if '--wallpapers' in sys.argv:
        (root/'wallpapers').write_text('wallpapers/Pink Dawn.png\nwallpapers/Moonlight.jpg\nwallpapers/Pixel Garden.png\n')
        (root/'wallpaper-selection').write_text('default\n')
    (root / 'games').write_text('')
    paths = ['Audiobooks/The Moonlit Library.m4b', 'Audiobooks/Quiet Journeys.m4b']
    (root / 'tracks').write_text('\n'.join(paths) + '\n')
    (root / 'metadata').write_text('1\tThe Moonlit Library\tA. Reader\tThe Moonlit Library\t\t1\t0\n2\tQuiet Journeys\tL. Reader\tQuiet Journeys\t\t1\t0\n')
    (root / 'status').write_text(f'true\n1420\n7200\n0.65\n{paths[0]}\n1800\n\nThe secret garden\n1.25\n\n\n')
    (root / 'audiobook-progress.tsv').write_text(f'Y2B1\n{paths[0]}\t1420\t7200\t3\t0\n{paths[1]}\t900\t3600\t2\t0\n')
    (root / 'audiobook-bookmarks.tsv').write_text(f'{paths[0]}\t1420\n')
    (root / 'audiobook-marks.tsv').write_text(f'Y2N1\n1\t{paths[0]}\t420\tA familiar voice\n2\t{paths[0]}\t1220\tThe secret garden\n')
    (root / 'chapters').write_text(paths[0] + '\n0\tAn unexpected letter\n900\tThe secret garden\n2400\tBeyond the library\n')
    events = '{{100,304},{700,280},{1400,306},{2100,308},{2400,274},{2700,306},{3400,308},{3600,274},{3800,274},{4100,306},{4700,308},{4900,280},{5100,308},{5300,275},{5500,306},{5700,304},{5900,304},{6100,304},{6300,304},{6500,304},{6700,304},{7500,0,12}}'
    if '--wallpapers' in sys.argv:events='{{200,275},{400,275},{600,275},{800,306},{1000,306},{1200,274},{1400,274},{1600,274},{1800,306},{2000,274},{2800,0,12}}'
    if '--updates' in sys.argv:
        (root/'firmware-catalog').write_text('version\t1.0.0\tcandidate\ncore\tY2slay-1.0.1-test.y2u\t1.0.1\ttest\npet\tPokemonPet.zip\t0.13.12\tOwner supplied\n')
        events='{{100,276},{200,306},{350,276},{500,306},{600,274},{700,274},{800,306},{1700,306},{2600,0,12}}'
    if '--shell' in sys.argv:events='{{400,280},{1200,274},{1800,308},{2400,0,12}}'
    if '--psx' in sys.argv:
        (root/'games').write_text('roms/PSX/Homebrew Demo.chd\n')
        events='{{200,306},{400,304},{600,304},{800,304},{1000,304},{1800,0,12}}'
    harness = HARNESS.replace('local flips=0', 'local flips=0;local f=assert(io.open("draw","w"));local count=0')
    harness = harness.replace('return 0 end\nfunction sd.SDL_CreateRGBSurfaceFrom', "f:write(string.format('%d %d %d %d %d\\n',v.x,v.y,v.w,v.h,c));return 0 end\nfunction sd.SDL_CreateRGBSurfaceFrom", 1)
    harness = harness.replace('return {w=w,h=h,depth=depth} end', "count=count+1;local p=assert(io.open('sprite'..count,'wb'));p:write(b.raw);p:close();return {id=count,w=w,h=h,depth=depth} end")
    harness = harness.replace('function sd.SDL_UpperBlit() return 0 end', "function sd.SDL_UpperBlit(s,_,_,r) f:write('ART '..r[0].x..' '..r[0].y..' '..s.id..' '..s.w..' '..s.h..' '..s.depth..' '..(s.alpha or 255)..'\\n');return 0 end\nfunction sd.SDL_SetClipRect(_,r) if r then local a=r[0];f:write('CLIP '..a.x..' '..a.y..' '..a.w..' '..a.h..'\\n')else f:write('CLIP 0 0 320 240\\n') end end")
    harness = harness.replace('function sd.SDL_SetAlpha() return 0 end','function sd.SDL_SetAlpha(s,_,a) s.alpha=a;return 0 end')
    harness = harness.replace('flips=flips+1; return 0 end', "flips=flips+1;f:write('FRAME '..ticks..'\\n');return 0 end")
    harness = harness.replace('assert(code==0 and flips>2);', 'assert(code==0 and flips>2);f:close();')
    if '--adam-battery' in sys.argv:
        events='{{200,276},{400,306},{700,0,12}}'
        harness=harness.replace('assert(code==0 and flips>2)','assert(code==0 and flips>=1)')
        harness=harness.replace("dofile('software.lua')", "local original=io.open;io.open=function(path,...) if path=='/run/y2slay/status' then return {lines=function()local rows={'schema=1','uptime=1000','battery_percent=66','battery_percent_estimated=1','battery_status=External power'};local i=0;return function()i=i+1;return rows[i]end end,close=function()end} elseif path=='/proc/uptime' then return {read=function()return '1000.00 1.00' end,close=function()end} end;return original(path,...)end;dofile('software.lua')")
    (root / 'test.lua').write_text('local scenario="unavailable";local events=' + events + '\n' + harness)
    run_lua(root / 'test.lua')
    screen = Image.new('RGB', (320, 240))
    clip = (0, 0, 320, 240)
    targets = {600: 'player', 1200: 'tools', 1900: 'name', 3200: 'bookmarks', 4500: 'chapters', 7200: 'resume'}
    if '--wallpapers' in sys.argv:targets={2400:'selector'}
    if '--updates' in sys.argv:targets={1400:'packages',2200:'confirm'}
    if '--shell' in sys.argv:targets={300:'home',900:'music-controls',1500:'music-volume'}
    if '--adam-battery' in sys.argv:targets={150:'home',650:'settings'}
    if '--psx' in sys.argv:targets={1500:'library'}
    seen = set()
    sprites = {}
    def paste(im, x, y):
        a, b = max(x, clip[0], 0), max(y, clip[1], 0)
        c, d = min(x+im.width, clip[2], 320), min(y+im.height, clip[3], 240)
        if a >= c or b >= d: return
        crop = im.crop((a-x, b-y, c-x, d-y))
        screen.paste(crop, (a,b), crop if crop.mode == 'RGBA' else None)
    for row in (root / 'draw').read_text().splitlines():
        if row.startswith('FRAME'):
            ticks = int(row.split()[1])
            for when, name in targets.items():
                if ticks <= when:
                    screen.save(out / (name + '.png'))
                    seen.add(name)
        elif row.startswith('CLIP'):
            x,y,w,h = map(int,row.split()[1:]); clip=(x,y,x+w,y+h)
        elif row.startswith('ART'):
            _,x,y,k,w,h,depth,alpha = row.split()
            if k not in sprites:
                sprites[k] = Image.frombytes('RGBA' if depth=='32' else 'RGB',(int(w),int(h)),(root/('sprite'+k)).read_bytes())
            art=sprites[k]
            if int(alpha)<255:
                art=art.convert('RGBA');art.putalpha(int(alpha))
            paste(art,int(x),int(y))
        else:
            x,y,w,h,c = map(int,row.split());paste(Image.new('RGB',(w,h),((c>>16)&255,(c>>8)&255,c&255)),x,y)
    assert len(seen) == len(targets)
print(out)
