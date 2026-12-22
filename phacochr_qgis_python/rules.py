"""Apply the R rules in their original order with their original conditions."""
import re
from functools import lru_cache
from .rules_data import OPS, LABELS, NUMBER

# Expand ICU bounded negative lookbehinds into equivalent fixed-width assertions.
LB=r'(?<!(\sd(es|u) )|(Albert( |))|(L(e|é)opold( |))|(Baudouin( |)))'
FIXED=r'(?<!\sdes )(?<!\sdu )(?<!Albert)(?<!Albert )(?<!L[eé]opold)(?<!L[eé]opold )(?<!Baudouin)(?<!Baudouin )'
@lru_cache(maxsize=256)
def pattern(s):
    s=s.replace(LB[:-1]+r'|([a-z]{3,20}))',FIXED+r'(?<![a-z]{3})').replace(LB,FIXED)
    # Equivalent to possessive [0-9]++ even on Python 3.9/3.10.
    s=s.replace('[0-9]++','[0-9]+(?![0-9])').replace(r'\z',r'\Z')
    return re.compile(s,re.I)

POSTAL=pattern(r"([0-9]{4}\s[^\W\d_]+(?:[^\W\d_]|[-' ])*\Z)|([0-9]{4}(|\s)\Z)")
# Original class permits an initial hyphen, apostrophe or space too.
POSTAL=pattern(r"([0-9]{4}\s(?:[^\W\d_]|[-' ])+\Z)|([0-9]{4}(|\s)\Z)")
def squish(s):return ' '.join(s.split())

def correction(street,integrated=False,commune=None):
    if not street:return '', ''
    street += '   '
    flags={}
    if integrated:
        flags['commune']=bool(commune and commune.search(street))
        if flags['commune']:street=commune.sub(' ',street,count=1)
        flags['code_postal']=bool(POSTAL.search(street))
        street=POSTAL.sub(' ',street,count=1)
    for op in OPS:
        typ=op[0]
        if typ=='detect':flags[op[1]]=bool(pattern(op[2]).search(street))
        elif typ=='rue':flags['Rue']=not pattern(r'(laan|straat|plein|dreef|lei)').search(street) and bool(pattern(r"(^de\sla\s|^du\s|^des\s|^d[']|^de\s|^r\s|^de\sl(\s|)['])").search(street))
        elif typ=='replace':
            if flags.get(op[1]):street=pattern(op[2]).sub(op[3],street,count=op[4])
        elif typ=='squish':street=squish(street)
        elif typ=='ltrim':street=street.lstrip()
    # R 1.0.2 uses the first single-letter flag for both audit labels.
    flags['lettre_end2']=False
    return street,' ; '.join(LABELS[k] for k,v in flags.items() if v)

def format_address(row,fields):
    get=lambda k: str(row.get(fields.get('colonne_'+k,''),'') or '')
    street=squish(get('rue') or get('num_rue') or get('rue_code_postal') or get('num_rue_code_postal'))
    integrated=any(k in fields for k in ('colonne_rue_code_postal','colonne_num_rue_code_postal'))
    has_num=any(k in fields for k in ('colonne_num','colonne_num_rue','colonne_num_rue_code_postal'))
    p=POSTAL.search(street) if integrated else re.search('[0-9]+',get('code_postal'))
    postcode=re.search('[0-9]+',p.group()).group() if p else ''
    if integrated:postcode=postcode[:4]
    n=None
    if has_num:
        match=re.search('[0-9]+',get('num')) if 'colonne_num' in fields else None
        if not match:match=pattern(NUMBER).search(street)
        if match:n=int(match.group())
    forced=integrated or 'colonne_num_rue' in fields
    return street,n,postcode,integrated,forced

def extract(row,fields,corrections,commune=None):
    street,n,postcode,integrated,forced=format_address(row,fields)
    corrected,recode=correction(street,integrated,commune) if corrections or forced else (street,'')
    return corrected,n,postcode,street,recode
