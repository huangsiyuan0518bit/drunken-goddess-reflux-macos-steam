"""Steam appinfo v29 parser. Fails closed on unsupported formats."""
import struct

def read_appinfo(data):
    magic, universe, table = struct.unpack_from('<IIQ', data)
    assert magic == 0x07564429, hex(magic)
    count, = struct.unpack_from('<I', data, table)
    strings = data[table+4:].split(b'\0')
    assert strings[-1] == b'' and len(strings)-1 == count
    strings = [s.decode('utf-8') for s in strings[:-1]]
    entries = {}; pos = 16
    while True:
        aid, = struct.unpack_from('<I', data, pos)
        if not aid: break
        size, = struct.unpack_from('<I', data, pos+4)
        end = pos+8+size
        assert end <= table and aid not in entries
        entries[aid] = (pos,end)
        pos=end
    assert pos+4 == table
    return strings, entries, table

def parse_nodes(data, strings, pos=0):
    nodes=[]
    while True:
        start=pos; typ=data[pos]; pos+=1
        if typ == 8: return nodes, pos
        idx, = struct.unpack_from('<I', data, pos); pos+=4
        key=strings[idx]
        if typ == 0: value,pos=parse_nodes(data,strings,pos)
        elif typ == 1:
            end=data.index(0,pos); value=data[pos:end].decode('utf-8');pos=end+1
        elif typ == 2: value,=struct.unpack_from('<i',data,pos);pos+=4
        elif typ == 7: value,=struct.unpack_from('<Q',data,pos);pos+=8
        else: raise ValueError(f'Unsupported VDF type {typ} at {start}')
        nodes.append(dict(type=typ,key=key,value=value,start=start,end=pos))

def plain(nodes): return {n['key']:plain(n['value']) if n['type']==0 else n['value'] for n in nodes}

def text_format(nodes, depth=0):
    result=''; indent='\t'*depth
    for n in nodes:
        if n['type']==0:
            result += f'{indent}"{n["key"]}"\n{indent}{{\n'+text_format(n['value'],depth+1)+f'{indent}}}\n'
        else: result += f'{indent}"{n["key"]}"\t\t"{n["value"]}"\n'
    return result
