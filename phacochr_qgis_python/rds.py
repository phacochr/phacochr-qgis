"""Limited, fail-closed reader for the XDR RDS data frames shipped by PhacochR."""
from .i18n import tr
import gzip
import struct
import numpy as np

class RList(list):
    pass

class RDict(dict):
    pass

class RArray(np.ndarray):
    pass

class Reader:
    def __init__(self, path, metadata=False):
        self.metadata=metadata
        with gzip.open(path, 'rb') as f:
            self.data = f.read()
        self.pos = 0
        self.refs = []
    def take(self, n):
        if n < 0 or self.pos+n > len(self.data):
            raise ValueError(tr('RDS tronqué ou invalide'))
        a = self.data[self.pos:self.pos+n]
        self.pos += n
        return a
    def i(self):
        return struct.unpack('>i', self.take(4))[0]
    def obj(self):
        flags = self.i()
        t = flags & 255
        attr = flags & 512
        tag = flags & 1024
        if t in (254, 0): return None
        if t == 255:
            k = flags >> 8 or self.i()
            return self.refs[k-1]
        if t == 1:
            val = self.obj()
            self.refs.append(val)
            return val
        if t == 2:
            if attr: self.obj()
            name = self.obj() if tag else None
            value = self.obj()
            tail = self.obj()
            return [(name,value)] + (tail or [])
        if t == 9:
            n = self.i()
            if n == -1: return None
            b = self.take(n)
            return b.decode('latin1' if flags & (4<<12) else 'utf8')
        if t == 22:  # EXTPTRSXP: data.table .internal.selfref, no live pointer in a serialized file.
            self.refs.append(None)
            self.obj()  # protected object
            self.obj()  # tag
            if attr:self.obj()
            return None
        n = self.i()
        if n < 0 or n > 20000000: raise ValueError(tr('Longueur RDS non prise en charge'))
        if t in (10,13,14):
            dt = '>f8' if t == 14 else '>i4'
            val = np.frombuffer(self.take(n*(8 if t==14 else 4)), dtype=dt)
        elif t in (16,19):
            val = [self.obj() for _ in range(n)]
        else:
            raise ValueError(tr('Type RDS non pris en charge : {0} (position {1})').format(t, self.pos))
        attrs = dict(self.obj() or []) if attr else {}
        if t == 19 and 'names' in attrs:
            val=dict(zip(attrs['names'],val))
        if self.metadata:
            if isinstance(val,dict):val=RDict(val)
            elif isinstance(val,list):val=RList(val)
            elif isinstance(val,np.ndarray):val=val.view(RArray)
            val.attrs=attrs
        return val
    def read(self):
        if self.take(2)!=b'X\n': raise ValueError(tr('RDS XDR attendu'))
        v=self.i()
        self.i(); self.i()
        if v==3: self.take(self.i())
        elif v!=2: raise ValueError(tr('Version RDS non prise en charge'))
        return self.obj()

def read_frame(path, metadata=False):
    result=Reader(path,metadata=metadata).read()
    if not isinstance(result,dict): raise ValueError(tr('Table RDS attendue : {0}').format(path))
    if len(set(map(len,result.values())))!=1: raise ValueError(tr('Table RDS invalide : {0}').format(path))
    return result
