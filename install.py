#!/usr/bin/env python3
"""Install an experimental native Steam integration for an existing owned game."""
import argparse
import datetime
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile

REPO=Path(__file__).resolve().parent
APP='MacLauncherSteam.app'
LABEL='com.codex.drunkenreflux.maintenance'
DEFAULT_SUPPORT=Path.home()/'Library/Application Support/DrunkenRefluxMaintenance'

def stopped():
    result=subprocess.run(['/usr/bin/pgrep','-x','steam_osx'],capture_output=True)
    if result.stderr or result.returncode not in (0,1):
        raise RuntimeError('Cannot verify Steam process state; no Steam files changed')
    return result.returncode==1

def install(args):
    support=args.support.expanduser().absolute()
    game=args.game.expanduser().resolve(strict=True)
    prefix=args.prefix.expanduser().resolve(strict=True)
    mac=args.maclauncher.expanduser().resolve(strict=True)
    steam=args.steam.expanduser().resolve(strict=True)
    if not game.is_file() or game.name!='PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe':
        raise ValueError('--game must point to this game\'s existing Win64 Shipping.exe')
    game_dir=game.parents[3]
    if not (game_dir/'Engine').is_dir(): raise ValueError('Unexpected Unreal installation layout')
    if support.is_relative_to(Path.home()/'Documents') or support.is_relative_to(Path.home()/'Desktop'):
        raise ValueError('Choose Application Support, outside privacy-protected Documents/Desktop')
    wine_user=args.wine_user or Path.home().name
    save_root=prefix/'drive_c/users'/wine_user/'AppData/LocalLow'
    save_root.relative_to(Path.home())
    if not save_root.is_dir(): raise ValueError('Wine LocalLow folder not found; check --prefix/--wine-user')
    if not (mac/'Contents/Resources/app.asar').exists(): raise ValueError('MacLauncher installation missing')
    if not args.maintenance_only and not stopped():
        raise RuntimeError('Quit Steam normally before installation. Do not interrupt a game or download.')
    native=steam/'steamapps/common/PUKEY_GODDESS_SHOT_TRICK'
    manifest=steam/'steamapps/appmanifest_4150720.acf'
    manifest_text=None
    if native.is_symlink(): raise ValueError('Native common/game directory must be a real directory')
    if args.maintenance_only and not native.is_dir(): raise ValueError('Existing native Steam install directory missing')
    if not args.maintenance_only:
        if not manifest.exists():
            if not args.manifest: raise ValueError('Supply --manifest from your legitimate existing Steam installation')
            manifest_text=args.manifest.expanduser().read_text()
            for k,v in [('appid','4150720'),('installdir','PUKEY_GODDESS_SHOT_TRICK'),('StateFlags','4')]:
                if not re.search(r'"'+k+r'"\s*"'+v+r'"',manifest_text,re.I):
                    raise ValueError('Manifest must describe a complete installation of this game')
        for item in game_dir.iterdir():
            if item.name==APP: continue
            dest=native/item.name
            if os.path.lexists(dest) and dest.resolve()!=item.resolve():
                raise ValueError('Conflicting native game file: '+str(dest))
    support.mkdir(parents=True,exist_ok=True)
    (support/'backups').mkdir(exist_ok=True)
    old_config=support/'config.json'
    if old_config.exists(): shutil.copy2(old_config,support/'config.previous.json')
    config=dict(steam_dir=str(steam),cloud_addpath=str(save_root.relative_to(Path.home())),
                legacy_launcher=str(game_dir/APP))
    # Build before replacing the existing launcher; no prebuilt/proprietary runtime shipped.
    with tempfile.TemporaryDirectory(prefix='reflux-build-') as temp:
        build=Path(temp); bundle=build/APP; binaries=bundle/'Contents/MacOS';binaries.mkdir(parents=True)
        values=dict(SUPPORT_DIR=str(support),MACLAUNCHER_BINARY=str(mac/'Contents/MacOS/MacLauncher'),
                    MACLAUNCHER_CLI=str(mac/'Contents/Resources/app.asar/src/core/game-cli.js'),
                    GAME_EXE=str(game),MACLAUNCHER_USER_DATA=str(args.user_data.expanduser().absolute()))
        (build/'local_config.h').write_text('\n'.join('#define '+k+' '+json.dumps(v,ensure_ascii=False) for k,v in values.items())+'\n')
        for source,target in [('steam_entry.c','Launcher'),('steam_stats_probe.c','SteamStatsProbe')]:
            subprocess.run(['/usr/bin/xcrun','clang','-arch','arm64','-O2','-Wall','-Wextra','-I',str(build),
                str(REPO/'src'/source),'-o',str(binaries/target)],check=True)
        info=dict(CFBundleIdentifier='com.codex.drunkenreflux.steam-entry',CFBundleName='Drunken Goddess Reflux',
                  CFBundleExecutable='Launcher',CFBundlePackageType='APPL',CFBundleShortVersionString='0.1.0',
                  LSMinimumSystemVersion='13.0',LSUIElement=True,NSHighResolutionCapable=True)
        (bundle/'Contents/Info.plist').write_bytes(plistlib.dumps(info))
        subprocess.run(['/usr/bin/codesign','--force','--deep','--sign','-',str(bundle)],check=True)
        subprocess.run(['/usr/bin/codesign','--verify','--deep','--strict',str(bundle)],check=True)
        live=support/APP
        if live.exists():
            previous=support/'MacLauncherSteam.previous.app'
            if previous.exists(): shutil.rmtree(previous)
            live.rename(previous)
        shutil.copytree(bundle,live)
    for name in ['maintenance.py','appinfo.py']: shutil.copy2(REPO/'src'/name,support/name)
    old_config.write_text(json.dumps(config,indent=2))
    if not args.maintenance_only:
        if not stopped(): raise RuntimeError('Steam started during setup; no Steam files changed')
        if manifest_text is not None and not manifest.exists(): manifest.write_text(manifest_text)
        native.mkdir(exist_ok=True)
        for item in game_dir.iterdir():
            if item.name==APP: continue
            dest=native/item.name
            if not os.path.lexists(dest): dest.symlink_to(item,target_is_directory=item.is_dir())
            elif dest.resolve()!=item.resolve(): raise ValueError('Conflicting native game file: '+str(dest))
        subprocess.run(['/usr/bin/python3',str(support/'maintenance.py'),'--apply'],check=True)
    if not native.is_dir() or native.is_symlink(): raise ValueError('Existing native Steam install directory missing')
    agent=Path.home()/'Library/LaunchAgents'/f'{LABEL}.plist'
    agent.parent.mkdir(exist_ok=True)
    plist=dict(Label=LABEL,ProgramArguments=['/usr/bin/python3',str(support/'maintenance.py'),'--apply'],
               StartInterval=30,RunAtLoad=True,ProcessType='Background',
               StandardOutPath=str(support/'maintenance.log'),StandardErrorPath=str(support/'maintenance-error.log'))
    agent.write_bytes(plistlib.dumps(plist))
    domain='gui/'+str(os.getuid()); service=domain+'/'+LABEL
    subprocess.run(['/bin/launchctl','bootout',service],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    loaded=subprocess.run(['/bin/launchctl','bootstrap',domain,str(agent)],capture_output=True,text=True)
    receipt=dict(installedAt=datetime.datetime.now().astimezone().isoformat(),launchAgentLoaded=loaded.returncode==0,
                 launchAgentError=loaded.stderr.strip(),gameFilesCopied=False,saveFilesModified=False)
    (support/'installation.json').write_text(json.dumps(receipt,indent=2))
    print(json.dumps(receipt,indent=2))
    if loaded.returncode:
        print('Background activation not confirmed. Run the documented launchctl command in Terminal.',file=sys.stderr)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game',type=Path,required=True)
    p.add_argument('--prefix',type=Path,required=True)
    p.add_argument('--wine-user')
    p.add_argument('--maclauncher',type=Path,default=Path.home()/'Applications/MacLauncher.app')
    p.add_argument('--user-data',type=Path,default=Path.home()/'Library/Application Support/maclauncher')
    p.add_argument('--steam',type=Path,default=Path.home()/'Library/Application Support/Steam')
    p.add_argument('--support',type=Path,default=DEFAULT_SUPPORT)
    p.add_argument('--manifest',type=Path)
    p.add_argument('--maintenance-only',action='store_true',help='Migrate an already working integration; leave live Steam files alone')
    args=p.parse_args()
    if sys.platform!='darwin': p.error('This experimental integration requires Apple silicon macOS')
    install(args)

if __name__=='__main__': main()
