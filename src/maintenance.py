"""Repair only AppID 4150720's local integration, while Steam is stopped.
Never restores old depot/build metadata, saves, achievements or game binaries.
"""
from pathlib import Path
import copy, datetime, fcntl, hashlib, json, os, shutil, struct, subprocess, sys, time
import appinfo as vdf

HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE/'config.json').read_text()) if (HERE/'config.json').exists() else {}
STEAM = Path(CONFIG.get('steam_dir', str(Path.home()/'Library/Application Support/Steam')))
APP = 'MacLauncherSteam.app'
APP_ID = 4150720
OVERRIDE = dict(root='WinAppDataLocalLow', os='MacOS', oscompare='=', useinstead='MacHome',
                addpath=CONFIG.get('cloud_addpath', ''))

def patch(data, remove=False):
    strings, entries, table = vdf.read_appinfo(data)
    start, end = entries[APP_ID]
    entry = data[start:end]
    assert hashlib.sha1(entry[68:]).digest() == entry[48:68], 'Invalid app payload checksum'
    nodes, used = vdf.parse_nodes(entry[68:], strings)
    assert used == len(entry)-68
    before = vdf.plain(nodes)['appinfo']
    changed = copy.deepcopy(nodes)
    root = next(n['value'] for n in changed if n['key']=='appinfo')
    assert OVERRIDE['addpath'], 'Save path is not configured'
    def section(ns, name):
        return next(n['value'] for n in ns if n['key'] == name and n['type'] == 0)
    def put(ns, name, value):
        n = next((n for n in ns if n['key'] == name), None)
        if n is None: ns.append(dict(key=name, type=1, value=value))
        else:
            assert n['type'] == 1
            n['value'] = value
    if remove:
        config=section(root,'config')
        launches=section(config,'launch')
        owned=lambda n: (vdf.plain(n['value']).get('executable')==APP and
            vdf.plain(n['value']).get('description')=='MacLauncher - local macOS compatibility')
        launches[:]=[n for n in launches if not owned(n)]
        has_mac=any('macos' in vdf.plain(n['value']).get('config',{}).get('oslist','').split(',') for n in launches)
        if not has_mac:
            common=section(root,'common')
            for name,flags in [('oslist',{'macos'}),('osextended',{'macos64','macosapplesilicon'})]:
                value=vdf.plain(common).get(name)
                if value is not None: put(common,name,','.join(v for v in value.split(',') if v not in flags))
        ufs=section(root,'ufs')
        overrides=next((n for n in ufs if n['key']=='rootoverrides'),None)
        if overrides:
            overrides['value'][:]=[n for n in overrides['value'] if vdf.plain(n['value'])!=OVERRIDE]
            if not overrides['value']: ufs.remove(overrides)
        return rebuild(data,strings,entries,table,entry,start,end,changed)
    common = section(root, 'common')
    for name, flags in [('oslist', ['macos']), ('osextended', ['macos64', 'macosapplesilicon'])]:
        values = [s for s in vdf.plain(common).get(name, '').split(',') if s]
        for flag in flags:
            if flag not in values: values.append(flag)
        put(common, name, ','.join(values))
    put(common, 'osarch', '64')
    launches = section(section(root, 'config'), 'launch')
    if not any(vdf.plain(n['value']).get('executable') == APP for n in launches):
        launches.append(dict(key=str(max([int(n['key']) for n in launches]+[-1])+1), type=0, value=[
            dict(key=k, type=1, value=v) for k,v in [('executable', APP), ('type', 'default'),
                ('description', 'MacLauncher - local macOS compatibility')]] + [
            dict(key='config', type=0, value=[dict(key='oslist', type=1, value='macos')])]))
    ufs = section(root, 'ufs')
    assert before['ufs']['savefiles']['0']['root'] == 'WinAppDataLocalLow', 'Cloud layout changed; review required'
    overrides = next((n for n in ufs if n['key']=='rootoverrides'), None)
    if overrides is None:
        overrides = dict(key='rootoverrides', type=0, value=[]); ufs.append(overrides)
    assert overrides['type']==0
    existing = vdf.plain(overrides['value'])
    if OVERRIDE not in existing.values():
        # Never override new upstream rules that might overlap our mapping.
        assert not existing, 'Upstream cloud overrides changed; review required'
        overrides['value'].append(dict(key='0', type=0, value=[
            dict(key=k, type=1, value=v) for k,v in OVERRIDE.items()]))
    after = vdf.plain(changed)['appinfo']
    if before == after: return data
    expected = copy.deepcopy(before)
    for k in ['oslist','osarch','osextended']: expected['common'][k]=after['common'][k]
    expected['config']['launch']=after['config']['launch']
    expected['ufs']['rootoverrides']=after['ufs']['rootoverrides']
    assert after == expected, 'Unexpected metadata edit'
    return rebuild(data,strings,entries,table,entry,start,end,changed)

def rebuild(data,strings,entries,table,entry,start,end,changed):
    indexes = {s:i for i,s in enumerate(strings)}
    def encode(ns):
        out = bytearray()
        for n in ns:
            k=n['key']; t=n['type']; value=n['value']
            if k not in indexes: indexes[k]=len(strings); strings.append(k)
            out += bytes([t])+struct.pack('<I', indexes[k])
            if t==0: out += encode(value)
            elif t==1: out += value.encode()+b'\0'
            elif t==2: out += struct.pack('<i',value)
            elif t==7: out += struct.pack('<Q',value)
            else: raise ValueError(t)
        return out+b'\x08'
    payload=encode(changed); new=bytearray(entry[:68])+payload
    struct.pack_into('<I',new,4,len(new)-8)
    new[24:44]=hashlib.sha1(vdf.text_format(changed).replace('\\','\\\\').encode()).digest()
    new[48:68]=hashlib.sha1(payload).digest()
    result=bytearray(data[:start])+new+data[end:table]
    struct.pack_into('<Q',result,8,len(result))
    result += struct.pack('<I',len(strings))+b''.join(s.encode()+b'\0' for s in strings)
    _, check, _=vdf.read_appinfo(result)
    assert set(check)==set(entries)
    for aid,(a,b) in entries.items():
        if aid != APP_ID:
            x,y=check[aid]; assert result[x:y]==data[a:b], 'Other game changed'
    return bytes(result)

def steam_running():
    p=subprocess.run(['/usr/bin/pgrep','-x','steam_osx'],capture_output=True)
    if p.stderr or p.returncode not in (0,1): raise RuntimeError('Cannot verify Steam process state')
    return p.returncode==0

def status(state, **details):
    path=HERE/'status.json'
    value=dict(state=state, **details)
    if path.exists():
        previous=json.loads(path.read_text()); previous.pop('checkedAt',None)
        if previous==value: return
    value['checkedAt']=datetime.datetime.now().astimezone().isoformat()
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2)); tmp.replace(path)
    print(json.dumps(value,ensure_ascii=False),flush=True)

def maintain():
    src=STEAM/'appcache/appinfo.vdf'
    if steam_running():
        # Do not write either Steam's cache or launch files during a live game/update.
        data = src.read_bytes()
        needed = patch(data) != data
        status('pending-steam-exit' if needed else 'healthy-steam-running', metadataRepairNeeded=needed)
        return
    data=src.read_bytes(); time.sleep(2)
    if steam_running() or src.read_bytes()!=data:
        status('waiting-for-stable-cache'); return
    result=patch(data)
    live=HERE/APP
    assert live.is_dir(), 'Protected launcher missing; rerun installer'
    native=STEAM/'steamapps/common/PUKEY_GODDESS_SHOT_TRICK'
    assert native.is_dir() and not native.is_symlink(), 'Native installation layout changed'
    link=native/APP
    if link.is_symlink() and os.readlink(link)==CONFIG.get('legacy_launcher'):
        link.unlink()
    if not os.path.lexists(link): link.symlink_to(live, target_is_directory=True)
    assert link.resolve()==live.resolve(), 'Steam launch path changed; review required'
    if result!=data:
        # Recheck immediately before the commit; never replace with an old whole-cache backup.
        if steam_running() or src.read_bytes()!=data:
            status('waiting-for-stable-cache'); return
        backup=HERE/'backups'/('appinfo-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.vdf')
        backup.write_bytes(data)
        temp=src.with_name('appinfo.reflux-repair.tmp')
        try:
            with temp.open('wb') as f:
                f.write(result); f.flush(); os.fsync(f.fileno())
            os.chmod(temp,src.stat().st_mode & 0o777)
            if steam_running() or src.read_bytes()!=data:
                status('waiting-for-stable-cache'); return
            os.replace(temp,src)
        finally:
            if temp.exists(): temp.unlink()
        for old in sorted((HERE/'backups').glob('appinfo-*.vdf'))[:-3]: old.unlink()
        status('repaired', metadataRepairNeeded=False)
    else: status('healthy-steam-stopped', metadataRepairNeeded=False)

if __name__=='__main__':
    with (HERE/'maintenance.lock').open('a') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: sys.exit(0)
        try:
            if '--apply' in sys.argv:
                maintain()
            else:
                data=(STEAM/'appcache/appinfo.vdf').read_bytes()
                print(json.dumps(dict(metadataRepairNeeded=patch(data)!=data, steamRunning=steam_running())))
        except Exception as e:
            status('needs-review', error=str(e)); sys.exit(1)
