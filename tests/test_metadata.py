import copy
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import maintenance as m

def node(key,value):
    return dict(key=key,type=0 if isinstance(value,list) else 1,value=value)

def app():
    return [node('appinfo',[
        node('common',[node('oslist','windows'),node('osarch','64'),node('osextended','')]),
        node('config',[node('launch',[node('0',[node('executable','game.exe'),node('config',[node('oslist','windows')])])])]),
        node('ufs',[node('savefiles',[node('0',[node('root','WinAppDataLocalLow'),node('path','AllianceArts\\PUKEY_GODDESS_SHOT_TRICK\\'),node('pattern','*.sav')])])]),
        node('depots',[node('branches',[node('public',[node('buildid','new-server-build')])])]),
        node('unknown_future_field','must-survive')])]

def fixture(nodes):
    strings=[];indexes={}
    def encode(ns):
        out=bytearray()
        for n in ns:
            key=n['key']
            if key not in indexes:indexes[key]=len(strings);strings.append(key)
            out+=bytes([n['type']])+struct.pack('<I',indexes[key])
            out+=encode(n['value']) if n['type']==0 else n['value'].encode()+b'\0'
        return out+b'\x08'
    def record(aid,payload):
        h=bytearray(68);struct.pack_into('<II',h,0,aid,60+len(payload));h[48:68]=hashlib.sha1(payload).digest()
        return h+payload
    records=record(m.APP_ID,encode(nodes))+record(12345,encode([node('appinfo',[node('name','Other game')])]))+b'\0'*4
    return struct.pack('<IIQ',0x07564429,1,16+len(records))+records+struct.pack('<I',len(strings))+b''.join(s.encode()+b'\0' for s in strings)

def target(data):
    strings,entries,_=m.vdf.read_appinfo(data);a,b=entries[m.APP_ID]
    ns,_=m.vdf.parse_nodes(data[a+68:b],strings)
    return m.vdf.plain(ns)['appinfo']

class MetadataTests(unittest.TestCase):
    def setUp(self):
        self.override=copy.deepcopy(m.OVERRIDE)
        m.OVERRIDE['addpath']='Library/Application Support/ExamplePrefix/drive_c/users/player/AppData/LocalLow'
    def tearDown(self):m.OVERRIDE.clear();m.OVERRIDE.update(self.override)
    def test_refresh_repair_and_idempotence(self):
        data=fixture(app());fixed=m.patch(data);a=target(fixed)
        self.assertEqual(m.patch(fixed),fixed)
        self.assertEqual(a['depots'],target(data)['depots'])
        self.assertEqual(a['unknown_future_field'],'must-survive')
        self.assertEqual(a['config']['launch']['0'],target(data)['config']['launch']['0'])
        self.assertIn(m.OVERRIDE,a['ufs']['rootoverrides'].values())
        _,e,_=m.vdf.read_appinfo(data);_,f,_=m.vdf.read_appinfo(fixed)
        self.assertEqual(data[slice(*e[12345])],fixed[slice(*f[12345])])
    def test_remove_only_our_metadata(self):
        original=fixture(app());restored=m.patch(m.patch(original),remove=True)
        self.assertEqual(target(original),target(restored))
    def test_official_mac_entry_survives_uninstall(self):
        nodes=app(); launches=nodes[0]['value'][1]['value'][0]['value']
        launches.append(node('1',[node('executable','Official.app'),node('config',[node('oslist','macos')])]))
        fixed=m.patch(fixture(nodes));removed=target(m.patch(fixed,remove=True))
        self.assertIn('macos',removed['common']['oslist'])
        self.assertEqual(removed['config']['launch']['1']['executable'],'Official.app')
    def test_conflicting_cloud_override_fails_closed(self):
        nodes=app();ufs=nodes[0]['value'][2]['value']
        ufs.append(node('rootoverrides',[node('0',[node('root','WinAppDataLocalLow'),node('useinstead','SomeNewRoot')])]))
        with self.assertRaises(AssertionError):m.patch(fixture(nodes))
    def test_unsupported_and_corrupt_cache(self):
        for broken in [b'bad',fixture(app()).replace(struct.pack('<I',0x07564429),b'\0'*4,1)]:
            with self.assertRaises((AssertionError,struct.error)):m.patch(broken)
        data=bytearray(fixture(app()));data[16+48]^=1
        with self.assertRaises(AssertionError):m.patch(bytes(data))
    def test_live_steam_defers_writes_then_closed_repairs(self):
        with tempfile.TemporaryDirectory() as temp:
            here=Path(temp); steam=here/'Steam'; cache=steam/'appcache/appinfo.vdf'
            cache.parent.mkdir(parents=True);data=fixture(app());cache.write_bytes(data)
            (here/'backups').mkdir();(here/m.APP).mkdir()
            native=steam/'steamapps/common/PUKEY_GODDESS_SHOT_TRICK';native.mkdir(parents=True)
            with patch.object(m,'HERE',here),patch.object(m,'STEAM',steam),patch.object(m.time,'sleep'),patch.object(m,'steam_running',return_value=True):
                m.maintain();self.assertEqual(cache.read_bytes(),data);self.assertFalse((native/m.APP).exists())
            with patch.object(m,'HERE',here),patch.object(m,'STEAM',steam),patch.object(m.time,'sleep'),patch.object(m,'steam_running',return_value=False):
                m.maintain();fixed=cache.read_bytes();self.assertEqual(m.patch(fixed),fixed)
                self.assertEqual((native/m.APP).resolve(),(here/m.APP).resolve())
                self.assertEqual(len(list((here/'backups').glob('*.vdf'))),1)
                m.maintain();self.assertEqual(cache.read_bytes(),fixed)
                self.assertEqual(len(list((here/'backups').glob('*.vdf'))),1)
    def test_unknown_process_state_refuses(self):
        import subprocess
        failure=subprocess.CompletedProcess([],3,stdout=b'',stderr=b'Cannot get process list')
        with patch.object(m.subprocess,'run',return_value=failure):
            with self.assertRaises(RuntimeError):m.steam_running()

if __name__=='__main__':unittest.main()
