#!/usr/bin/env python3
"""Patch only the exact 2022-09-22 rootfs used in the hardware-tested image."""
from pathlib import Path
import argparse, hashlib, json, shutil, stat
BASE=Path(__file__).resolve().parents[1]
LOCK=json.loads((BASE/'upstream-lock.json').read_text())
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()
def write(root,name,content,mode=0o755):
    p=root/name
    if p.is_symlink(): raise ValueError('Refusing symlink: '+name)
    p.parent.mkdir(parents=True,exist_ok=True); p.write_text(content);p.chmod(mode)
def replace_once(s,old,new):
    if s.count(old)!=1: raise ValueError('Expected exactly one upstream anchor: '+old[:80])
    return s.replace(old,new,1)
# Preserve stock start/stop loop, trap handling, service order, filesystem and power logic.
START='''SPLASH=`grep splash /proc/cmdline`
NB_START_SCRIPTS=`ls -1 /etc/init.d/S??* | wc -l `
PERCENT_INCR=`expr 100 / $NB_START_SCRIPTS`
PERCENT=0

if [ -n "$SPLASH" -a -x /usr/bin/psplash ] ; then
	/usr/sbin/start-stop-daemon -S -b -x /usr/bin/psplash
fi

psplash_write() {
	echo "$*"

	if [ -n "$SPLASH" -a -x /usr/bin/psplash ] ; then
		/usr/bin/psplash-write "MSG $*"
	fi
}'''
STOP=START.replace('PERCENT=0','PERCENT=100')
PROGRESS='''	 if [ -n "$SPLASH" -a -x /usr/bin/psplash ] ; then
		 /usr/bin/psplash-write "PROGRESS $PERCENT"
		 PERCENT=`expr $PERCENT + $PERCENT_INCR`
	 fi'''
FINISH='''if [ -n "$SPLASH" -a -x /usr/bin/psplash ] ; then
	/usr/bin/psplash-write "PROGRESS 100"
	/usr/sbin/start-stop-daemon -K -x /usr/bin/psplash
fi'''
HEADER='''# Y2slay Core: stock service ordering; no decorative sleep.
SPLASH=
if grep -qw splash /proc/cmdline; then SPLASH=1; fi
LOG=/var/run/y2slay-{kind}.log
mkdir -p /var/run
# Logs remain in RAM, not the SD card. Leave console output intact in debug mode.
if ! grep -qw y2slay.debug /proc/cmdline; then
    exec >"$LOG" 2>&1
else
    SPLASH=
fi
splash_drawn=0
splash_attempts=0
show_splash() {{
    [ "$splash_drawn" = 0 ] && [ "$splash_attempts" -lt 2 ] && [ -n "$SPLASH" ] && [ -c /dev/fb0 ] || return 0
    splash_attempts=$((splash_attempts + 1))
    if /usr/sbin/fbsplash /usr/share/y2slay/{kind}.png; then
        splash_drawn=1
        read -r stamp rest < /proc/uptime
        printf 'SPLASH_DRAWN %s %s\\n' '{kind}' "$stamp"
        {mark}
    else
        printf 'SPLASH_FAILED %s\\n' '{kind}'
    fi
}}
psplash_write() {{ printf '%s\\n' "$*"; }}
show_splash
'''
def patch(root):
    for name,expected in LOCK['files'].items():
        p=root/name
        if not p.is_file() or p.is_symlink() or digest(p)!=expected:
            raise ValueError('Unexpected upstream file: '+name)
    # uMTPrd 1.6.2 can stall every endpoint when macOS leaves its event
    # endpoint unread. Upstream workaround: issue #90, comment 1804794715.
    # Keep the stock gadget, service lifecycle and file operations unchanged.
    name='etc/umtprd/umtprd.conf'
    config=replace_once((root/name).read_text(),'# no_inotify 0x1',
                        '# macOS compatibility: refresh/reconnect after device-side changes.\nno_inotify 0x1')
    write(root,name,config,0o644)
    for kind,name,header,prog,finish in [
        ('boot','etc/init.d/rcS',START,PROGRESS,FINISH),
        ('shutdown','etc/init.d/rcK',STOP,PROGRESS.replace(' + ',' - '),FINISH.replace('PROGRESS 100','PROGRESS 0'))]:
        s=(root/name).read_text(); s=replace_once(s,header,HEADER.format(kind=kind,mark='touch /var/run/y2slay-boot-splash-drawn' if kind=='boot' else ':'))
        s=replace_once(s,prog,'\t show_splash\n\t read -r started rest < /proc/uptime\n\t printf "BEGIN %s %s\\n" "$started" "$i"')
        s=replace_once(s,'    esac\ndone','    esac\n    read -r ended rest < /proc/uptime\n    printf "END %s %s\\n" "$ended" "$i"\ndone')
        s=replace_once(s,finish,'show_splash\nprintf "Y2SLAY '+kind.upper()+' COMPLETE\\n"')
        write(root,name,s)
    # Keep stock framebuffer handoff and fbv flags, but report real success.
    # A skipped draw used to return success and incorrectly mark a splash visible.
    write(root,'usr/sbin/fbsplash',"""#!/bin/sh
[ "$#" -eq 1 ] && [ -r "$1" ] && [ -x /usr/bin/fbv ] && [ -c /dev/fb0 ] || exit 1
grep -qw splash /proc/cmdline || exit 1
grep -qw y2slay.debug /proc/cmdline && exit 1
# Keep stock unbind and framebuffer clear; dd to a framebuffer can end with ENOSPC.
printf '0\\n' > /sys/class/vtconsole/vtcon1/bind || exit 1
dd if=/dev/zero of=/dev/fb0 >/dev/null 2>&1
printf '\\n' | /usr/bin/fbv -reak "$1"
""")
    # No SSH setup, even on devices with an old opt-in marker. Keep stock
    # USB service lifecycle unchanged; do not delete any pre-existing keys or binaries.
    write(root,'etc/init.d/S49dropbear-keys.sh',
          '#!/bin/sh\n# Y2slay: SSH host-key generation disabled.\nexit 0\n')
    name='usr/sbin/frontend_start';s=(root/name).read_text()
    # Preserve the old reset and splash fallback unless the initial splash really
    # drew and the framebuffer console is already detached. Never skip in debug.
    s=replace_once(s,'# Reset the console\n/usr/bin/reset',"""# First boot: retain the already drawn splash instead of clearing it.
Y2SLAY_BOOT_HANDOFF=reset
if [ ! -f /var/tmp/.boot_complete ] && [ -f /var/run/y2slay-boot-splash-drawn ] &&
   [ ! -r /usr/local/share/opendingux/loading.png ] &&
   [ ! -e /media/data/local/home/.y2slay-recovery ] && [ ! -e /media/data/local/home/Y2slay/RECOVERY.txt ] &&
   read -r vt_bind < /sys/class/vtconsole/vtcon1/bind && [ "$vt_bind" = 0 ] &&
   ! grep -qw y2slay.debug /proc/cmdline; then
    Y2SLAY_BOOT_HANDOFF=retained
else
    /usr/bin/reset
fi
export Y2SLAY_BOOT_HANDOFF""")
    s=replace_once(s,'if [ `cat /sys/class/vtconsole/vtcon1/bind` -ne 0 -o ! -f /var/tmp/.boot_complete ] ; then',"""if [ "$Y2SLAY_BOOT_HANDOFF" = retained ]; then
    touch /var/tmp/.boot_complete
elif ! grep -qw y2slay.debug /proc/cmdline && { [ "$(cat /sys/class/vtconsole/vtcon1/bind 2>/dev/null)" != 0 ] || [ ! -f /var/tmp/.boot_complete ]; }; then""")

    s=replace_once(s,'''if [ -x ~/.autostart ]; then
	exec ~/.autostart
else
	exec /usr/bin/gmenu2x
fi''','''# Start the known SDL software shell; recovery is handled by the session wrapper.
exec /usr/sbin/y2slay-session'''); write(root,name,s)
    # Keep the stock fbv binary and frontend hardware handoff.
    for src in (BASE/'overlay').rglob('*'):
        if src.is_file() and '__pycache__' not in src.parts and src.suffix != '.pyc':
            dest=root/src.relative_to(BASE/'overlay'); dest.parent.mkdir(parents=True,exist_ok=True)
            if dest.exists() or dest.is_symlink(): raise ValueError('Overlay collision: '+str(dest))
            shutil.copyfile(src,dest);dest.chmod(stat.S_IMODE(src.stat().st_mode))
    for kind in ['boot','shutdown']:
        dest=root/'usr/share/y2slay'/f'{kind}.png';shutil.copyfile(BASE/'assets'/f'{kind}.png',dest);dest.chmod(0o644)
    shutil.copyfile(BASE/'assets/boot.png',root/'usr/share/opendingux/loading.png')
    # Return the real SDL exit code to the session wrapper (preserve all cleanup).
    p=root/'usr/share/y2slay/shell.sh';s=p.read_text()
    s=replace_once(s,"printf 'DISPLAY_SESSION_FINISHED\\n'; sync\nexit 0", "printf 'DISPLAY_SESSION_FINISHED\\n'; sync\nexit \"$rc\"");p.write_text(s)
    # Recovery/trust bootstrap stays outside the replaceable Core bind mount.
    immutable=root/'usr/lib/y2slay';immutable.mkdir(parents=True,exist_ok=True)
    for name in ('recovery.py','shell.sh'):
        shutil.copy2(root/'usr/share/y2slay'/name,immutable/name)
    shutil.copytree(root/'usr/share/y2slay/recovery-art',immutable/'recovery-art')
    identity=hashlib.sha256((root/'usr/share/y2slay/shell.sh').read_bytes()).hexdigest()+'\n'
    (root/'usr/share/y2slay/CODE-ID').write_text(identity)
    print('Patched exact upstream files; kernel and hardware binaries unchanged.')
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);ap.add_argument('--source',type=Path,required=True);a=ap.parse_args()
    if digest(a.source)!=LOCK['rootfs_sha256']: raise SystemExit('Wrong rootfs SHA-256; refusing to modify')
    patch(a.root)
