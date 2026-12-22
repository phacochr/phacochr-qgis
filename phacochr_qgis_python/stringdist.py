"""String distances equivalent to the stringdist/fuzzystring methods used by PhacochR."""
import math
from collections import defaultdict, Counter

# Python < 3.10 does not have int.bit_count() (some QGIS macOS builds).
# Counting set bits produces exactly the same LCS distance on both paths.
def _bit_count_fallback(value):
    return bin(value).count('1')

bit_count = getattr(int, 'bit_count', _bit_count_fallback)

def jw(a,b,p=0):
    if a==b:return 0.
    if not a or not b:return 1.
    w=max(0,max(len(a),len(b))//2-1); aa=[]; bb=set()
    for i,c in enumerate(a):
        for j in range(max(0,i-w),min(len(b),i+w+1)):
            if j not in bb and c==b[j]:
                aa.append(c); bb.add(j); break
    m=len(aa)
    if not m:return 1.
    trans=sum(x!=y for x,y in zip(aa,[b[j] for j in sorted(bb)]))/2
    sim=(m/len(a)+m/len(b)+(m-trans)/m)/3
    k=0
    for x,y in zip(a,b):
        if x!=y or k==4:break
        k+=1
    return 1-(sim+k*p*(1-sim) if sim>0 else sim)

# Soundex implementation based on stringdist (Mark van der Loo, GPL-3+).
_SOUNDEX={c:str(i) for i,group in enumerate(('','bfpv','cgjkqsxz','dt','l','mn','r')) for c in group}
def soundex(s):
    if not s:return '0000'
    def code(c):
        if not 32<=ord(c)<=126:return '?'
        c=c.lower()
        if c in 'aeiouy':return 'a'
        return _SOUNDEX.get(c,'h')
    last=code(s[0]);out=s[0].upper() if last!='?' else s[0]
    for c in s[1:]:
        v=code(c)
        if v=='a':last=v
        elif v!='h' and v!=last:
            out+=v;last=v
            if len(out)==4:break
    return out.ljust(4,'0')

def damerau(a,b):
    # Unrestricted Damerau-Levenshtein, unlike OSA permits repeated edits.
    m,n=len(a),len(b);inf=m+n
    d=[[0]*(n+2) for _ in range(m+2)]
    d[0][0]=inf
    for i in range(m+1):d[i+1][0]=inf;d[i+1][1]=i
    for j in range(n+1):d[0][j+1]=inf;d[1][j+1]=j
    last={}
    for i,x in enumerate(a,1):
        db=0
        for j,y in enumerate(b,1):
            i1=last.get(y,0);j1=db;cost=int(x!=y)
            if not cost:db=j
            d[i+1][j+1]=min(d[i][j]+cost,d[i+1][j]+1,d[i][j+1]+1,d[i1][j1]+i-i1+j-j1-1)
        last[x]=i
    return d[m+1][n+1]

def distance(a,b,method):
    if a==b:return 0
    if method=='jw':return jw(a,b)
    if method=='dl':return damerau(a,b)
    if method=='soundex':return int(soundex(a)!=soundex(b))
    if method=='hamming':return sum(x!=y for x,y in zip(a,b)) if len(a)==len(b) else math.inf
    if method in ('qgram','cosine','jaccard'):
        x,y=Counter(a),Counter(b); keys=x.keys()|y.keys()
        if method=='qgram':return sum(abs(x[k]-y[k]) for k in keys)
        if method=='jaccard':return 1-len(x.keys()&y.keys())/len(keys)
        return 1-sum(x[k]*y[k] for k in keys)/math.sqrt(sum(v*v for v in x.values())*sum(v*v for v in y.values())) if x and y else math.nan
    if method=='lcs':
        # Bit-parallel longest common subsequence, same edit-distance definition.
        masks=defaultdict(int)
        for i,c in enumerate(b):masks[c]|=1<<i
        s=0
        for c in a:
            x=masks[c]|s; s=x&~(x-((s<<1)|1))
        return len(a)+len(b)-2*bit_count(s)
    if method not in ('lv','osa'):raise ValueError('Méthode non disponible : '+method)
    prev=list(range(len(b)+1)); older=None
    for i,x in enumerate(a,1):
        curr=[i]
        for j,y in enumerate(b,1):
            v=min(prev[j]+1,curr[-1]+1,prev[j-1]+(x!=y))
            if method=='osa' and i>1 and j>1 and x==b[j-2] and a[i-2]==y:v=min(v,older[j-2]+1)
            curr.append(v)
        older,prev=prev,curr
    return prev[-1]

