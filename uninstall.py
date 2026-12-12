#!/usr/bin/env python3
"""Disable maintenance, optionally remove only our Steam metadata and launcher link."""
import argparse
import datetime
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import time

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--support',type=Path,default=Path.home()/'Library/Application Support/DrunkenRefluxMaintenance')
    p.add_argument('--remove-integration',action='store_true')
    args=p.parse_args(); support=args.support.expanduser().resolve()
    sys.path.insert(0,str(support))
    spec=importlib.util.spec_from_file_location('maintenance',support/'maintenance.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    if args.remove_integration and m.steam_running():
        raise SystemExit('Quit Steam normally first; nothing changed.')
    label='com.codex.drunkenreflux.maintenance'; domain='gui/'+str(os.getuid())
    loaded=subprocess.run(['/bin/launchctl','print',domain+'/'+label],capture_output=True)
    if loaded.returncode==0:
        stopped=subprocess.run(['/bin/launchctl','bootout',domain+'/'+label],capture_output=True,text=True)
        if stopped.returncode: raise SystemExit('Cannot stop the maintenance task: '+stopped.stderr)
    agent=Path.home()/'Library/LaunchAgents'/f'{label}.plist'
    if agent.exists(): agent.unlink()
    if args.remove_integration:
        src=m.STEAM/'appcache/appinfo.vdf'; data=src.read_bytes(); result=m.patch(data,remove=True)
        time.sleep(2)
        if m.steam_running() or src.read_bytes()!=data: raise SystemExit('Steam cache changed; retry with Steam closed.')
        (support/'backups').mkdir(exist_ok=True)
        backup=support/'backups'/('before-uninstall-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.vdf')
        backup.write_bytes(data)
        temp=src.with_name('appinfo.reflux-uninstall.tmp')
        try:
            with temp.open('wb') as f: f.write(result); f.flush(); os.fsync(f.fileno())
            os.chmod(temp,src.stat().st_mode & 0o777)
            if m.steam_running() or src.read_bytes()!=data: raise SystemExit('Steam started; cache left untouched.')
            os.replace(temp,src)
        finally:
            if temp.exists(): temp.unlink()
        link=m.STEAM/'steamapps/common/PUKEY_GODDESS_SHOT_TRICK'/m.APP
        if link.is_symlink() and os.readlink(link) in [str(support/m.APP),m.CONFIG.get('legacy_launcher')]: link.unlink()
    print('Maintenance disabled. Game, saves, Steam manifest and support backups were preserved.')

if __name__=='__main__': main()
