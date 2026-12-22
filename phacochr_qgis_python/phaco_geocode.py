"""PhacochR batch geocoding engine.

Section numbering and names follow the original R function. Python uses
hash joins and sorted numeric indexes instead of materialising dplyr joins.
Original source: https://github.com/phacochr/phacochr/blob/24e3bf14ca3825bfbca3edba441de4fd64ece738/R/phaco_geocode.R
"""
from .i18n import tr
from bisect import bisect_left
from collections import defaultdict
from functools import lru_cache
import math
from pathlib import Path
import numpy as np

from .rds import read_frame
from .rules import format_address, correction, pattern
from .stringdist import distance, jw, bit_count

STREET = 'belgium_street_abv_PREPROCESSED.rds'
ADMIN_PATH = Path('STATBEL/secteurs_statistiques/table_secteurs_prov_commune_quartier.rds')
ADMIN = ['cd_sector2024_x_31370','cd_sector2024_y_31370','tx_sector_descr_fr','tx_sector_descr_nl','cd_sub_munty','tx_sub_munty_fr','tx_sub_munty_nl','cd_munty_refnis','tx_munty_descr_fr','tx_munty_descr_nl','cd_dstr_refnis','cd_prov_refnis','tx_prov_descr_fr','tx_prov_descr_nl','cd_rgn_refnis','tx_rgn_descr_fr','tx_rgn_descr_nl','quartier_code','quartier_nom_fr','quartier_nom_nl']
OUT = ['phaco_id_adress','rue_to_geocode','num_rue_clean','code_postal_to_geocode',
       'rue_recoded','recode','street_detected','street_id_phaco','langue_detected','postal_detected','dist_fuzzy',
       'nom_propre_abv','ancien_nom_rue','mid_num','mid_x_31370','mid_y_31370','mid_cd_sector2024',
       'house_number_sans_lettre','approx_num','type_geocoding','x_31370','y_31370',
       'cd_sector2024','cd_sector2025','Region','phaco_statut'] + ADMIN

def clean(v):
    if v is None or str(v) in ('nan','-2147483648'): return ''
    return str(v)

def strip_special(s):
    chars='àâãäåèéêëìíîïòóôõöøùúûüýÿñç-'
    repl='aaaaaeeeeiiiioooooouuuuyync '
    return s.translate(str.maketrans(chars+chars.upper(),repl+repl))

def normal(s, accents=True):
    return strip_special(s).strip().lower() if accents else s.strip().lower()

def _check(cancelled):
    if cancelled():raise RuntimeError(tr('Annulé'))

def _progress(status,label,i,total):
    if i==total or i%1000==0:
        status(f'{tr(label)} — {i:,}/{total:,}')

class Engine:
    """One geocoding run; no address-file LRU and no per-row disk access."""
    def __init__(self,home,opts):
        self.home=Path(home)
        self.base=self.home/'BeST'/'PREPROCESSED'
        self.o=dict(opts)
        # 0.3 Detection des regions/arrondissements
        d=read_frame(self.base/'table_postal_arrond.rds')
        self.arrond={clean(p):str(int(a)) for p,a in zip(d['postcode'],d['arrond'])}
        self.region=dict(zip(d['postcode'],d['Region']))
        self.arrond_reads=0

    # 0. FORMATAGE DES DONNEES ------------------------------------------------
    def formatage_des_donnees(self,rows,fields,status,cancelled):
        status(tr('0 — Formatage des données, codes postaux et numéros'))
        formatted=[];arronds=set();any_street=any_num=False
        for i,row in enumerate(rows,1):
            _check(cancelled)
            original,n,postal,_,_=format_address(row,fields)
            formatted.append((original,n,postal))
            any_street|=bool(original)
            any_num|=n is not None
            if postal in self.arrond:arronds.add(self.arrond[postal])
            if i%10000==0:status(tr('0 — Formatage : {0:,} lignes').format(i))
        if not any_street:raise ValueError(tr('La colonne contenant la rue ne contient que des valeurs manquantes.'))
        if not arronds:raise ValueError(tr('Il n’y a aucun code postal belge dans le fichier (ou erreur d’encodage).'))
        return formatted,arronds,any_num

    # I. REGEX ADRESSES (CORRECTIONS) ----------------------------------------
    def corrections_adresses(self,formatted,fields,status,cancelled):
        status(tr('I — Correction orthographique des adresses'))
        integrated=any(k in fields for k in ('colonne_rue_code_postal','colonne_num_rue_code_postal'))
        forced=integrated or 'colonne_num_rue' in fields
        commune=None
        if integrated:
            names=read_frame(self.base/'table_postal_com_name.rds')['CP_NAME']
            commune=pattern(r'\b(?<!-)(%s)\b(?!-)'%'|'.join(names))
        # R applies the same sequence of correction rules to the full column.
        # Memoisation avoids repeating that sequence for identical input strings.
        @lru_cache(maxsize=100000)
        def recode(original):
            street,flags=correction(original,integrated,commune) if self.o['corrections_REGEX'] or forced else (original,'')
            recoded=strip_special(street) if self.o['special_char_insensitive'] else street
            return recoded,flags,recoded.strip().lower()
        res=[]
        for i,(original,n,p) in enumerate(formatted,1):
            _check(cancelled)
            street,flags,address_join=recode(original)
            res.append((original,n,p,street,flags,(address_join,p)))
            _progress(status,'I — Correction',i,len(formatted))
        return res

    # II. GEOCODAGE ----------------------------------------------------------
    # II.1.i Preparation des fichiers rues (BeST)
    def preparation_rues(self,status,cancelled):
        status(tr('II.1 — Chargement du référentiel des rues'))
        self.postals=defaultdict(list);self.exact={};self.full_names={}
        d=read_frame(self.base/STREET)
        for i,row in enumerate(zip(*d.values())):
            if i%1024==0:_check(cancelled)
            r=dict(zip(d,row));r['_source_order']=i
            if r['langue_detected'] not in self.o['lang_encoded'] or not r['street_detected']:continue
            sid=int(r['street_id_phaco']);lang=r['langue_detected']
            if not clean(r['nom_propre_abv']) and not clean(r['ancien_nom_rue']):
                self.full_names.setdefault((sid,lang),r['street_detected'])
            key=normal(r['street_detected'],self.o['special_char_insensitive'])
            p=clean(r['postal_id'])
            self.postals[p].append((key,r))
            self.exact.setdefault((key,p),r)

    def fuzzystring_left_join(self,key,candidates,limit,cancelled):
        """Minimum stringdist, then Jaro-Winkler and alphabetical tie-break."""
        method=self.o['method_stringdist']
        if method=='soundex':limit=0.5
        if not key:return None
        # The LCS formula is symmetric. Build the query masks once, not for
        # every candidate. Exact same bit-parallel recurrence as stringdist.py.
        masks=defaultdict(int)
        if method=='lcs':
            for i,c in enumerate(key):masks[c]|=1<<i
        best_dist=math.inf;ties=[]
        for i,(k,r) in enumerate(candidates):
            if i%256==0:_check(cancelled)
            if method in ('lcs','lv','osa','dl','hamming') and abs(len(k)-len(key))>min(limit,best_dist):continue
            if method=='lcs':
                state=0
                for c in k:
                    x=masks.get(c,0)|state
                    state=x&~(x-((state<<1)|1))
                dist=len(k)+len(key)-2*bit_count(state)
            else:dist=distance(key,k,method)
            if not math.isfinite(dist) or dist>limit or dist>best_dist:continue
            if dist<best_dist:best_dist=dist;ties=[]
            ties.append((k,r))
        if not ties:return None
        if len(ties)==1:return ties[0][1],best_dist
        def tie(v):
            k,r=v
            return (jw(key,k,.1),strip_special(r['street_detected']) if self.o['special_char_insensitive'] else r['street_detected'],r['_source_order'])
        return min(ties,key=tie)[1],best_dist

    # II.1.ii Boucle de jointure par commune: aggregation, exact, inexact.
    def jointure_rues(self,data_to_geocode,status,cancelled):
        self.preparation_rues(status,cancelled)
        data_to_geocode_agreg=dict.fromkeys(row[5] for row in data_to_geocode)
        status(tr('II.1 — Matching exact : {0:,} rues / codes postaux distincts').format(len(data_to_geocode_agreg)))
        res_exact={};data_to_geocode_inexact=defaultdict(list)
        for key,p in data_to_geocode_agreg:
            _check(cancelled)
            r=self.exact.get((key,p)) if key else None
            if r is not None:res_exact[(key,p)]=(r,0,False)
            else:data_to_geocode_inexact[p].append(key)
        res={};last=defaultdict(list)
        total=sum(map(len,data_to_geocode_inexact.values()));i=0
        status(tr('II.1 — Matching inexact : {0:,} rues restantes').format(total))
        for p,keys in data_to_geocode_inexact.items():
            candidates=self.postals.get(p,())
            for key in keys:
                _check(cancelled)
                found=self.fuzzystring_left_join(key,candidates,self.o['error_max'],cancelled)
                if found:res[(key,p)]=(found[0],found[1],False)
                else:last[p].append(key)
                i+=1;_progress(status,'II.1 — Matching inexact',i,total)
        # II.1.iii Elargissement aux communes adjacentes, uniquement les échecs.
        if self.o['elargissement_com_adj'] and last:
            d=read_frame(self.base/'table_INS_recod_code_postal.rds')
            ins=dict(zip(d['code_postal'],d['Refnis code']))
            d=read_frame(self.base/'table_commune_adjacentes.rds')
            adj=defaultdict(set)
            for a,b in zip(*d.values()):adj[clean(a)].add(clean(b))
            postal_by_ins=defaultdict(list)
            for p in self.postals:postal_by_ins[clean(ins.get(p))].append(p)
            ADDRESS_last_tentative=defaultdict(list)
            for p,keys in last.items():
                ADDRESS_last_tentative[clean(ins.get(p))].extend((key,p) for key in keys)
            total=sum(map(len,ADDRESS_last_tentative.values()));i=0
            status(tr('II.1 — Communes adjacentes : {0:,} rues restantes').format(total))
            for code,keys in ADDRESS_last_tentative.items():
                _check(cancelled)
                # Preserve R's join behavior for missing INS codes as well.
                candidates=[v for c in sorted(adj[code]|{code}) for p in postal_by_ins[c] for v in self.postals[p]]
                for key,p in keys:
                    _check(cancelled)
                    found=self.fuzzystring_left_join(key,candidates,self.o['error_max_adj'],cancelled)
                    if found:res[(key,p)]=(found[0],found[1],True)
                    i+=1;_progress(status,'II.1 — Communes adjacentes',i,total)
        res.update(res_exact)
        return res

    # II.2.i Preparation des fichiers adresses (BeST)
    def preparation_adresses(self,arronds,street_ids,status,cancelled):
        """Read each detected arrondissement once; retain only matched streets."""
        openaddress_be=defaultdict(list)
        if not street_ids:return openaddress_be
        wanted=np.array(sorted(street_ids),dtype=np.int64)
        for i,arr in enumerate(sorted(arronds),1):
            _check(cancelled)
            status(tr('II.2 — Lecture BeST : arrondissement {0} ({1}/{2})').format(arr, i, len(arronds)))
            d=read_frame(self.base/f'data_arrond_PREPROCESSED_{arr}.rds')
            self.arrond_reads+=1
            indices=np.flatnonzero(np.isin(d['street_id_phaco'],wanted))
            for j,k in enumerate(indices):
                if j%1024==0:_check(cancelled)
                n=d['house_number_sans_lettre'][k]
                x,y=d['x_31370'][k],d['y_31370'][k]
                if not n or not math.isfinite(float(x)) or not math.isfinite(float(y)):continue
                try:n=int(n)
                except (ValueError,TypeError):continue
                sid=int(d['street_id_phaco'][k])
                openaddress_be[sid].append((n,float(x),float(y),d['cd_sector2024'][k],d['cd_sector2025'][k]))
            del d,indices
        return openaddress_be

    # II.2.ii Jointure avec les adresses / II.2.iii approximation numero
    def jointure_adresses(self,data_to_geocode,res,arronds,status,cancelled):
        # Original R only loads arrondissements identified in the input.
        # Each unique (street id, house number, tie breaker) is resolved once.
        requests=defaultdict(set)
        for row in data_to_geocode:
            _check(cancelled)
            _,n,_,_,_,key=row
            if n is not None and key in res:
                r=res[key][0]
                requests[int(r['street_id_phaco'])].add((n,int(r['street_detected_utf8'])%2))
        openaddress_be=self.preparation_adresses(arronds,requests,status,cancelled)
        FULL_GEOCODING={}
        missing=defaultdict(set)
        total=sum(map(len,requests.values()));i=0
        status(tr('II.2 — Jointure exacte des numéros : {0:,} adresses distinctes').format(total))
        for sid,number_keys in requests.items():
            _check(cancelled)
            exact={}
            for point in openaddress_be.get(sid,()):exact.setdefault(point[0],point)
            for n,parity in number_keys:
                _check(cancelled)
                if n in exact:FULL_GEOCODING[(sid,n,parity)]=exact[n]
                elif self.o['approx_num_max']>0:missing[sid].add((n,parity))
                i+=1;_progress(status,'II.2 — Numéros exacts',i,total)
            if sid not in missing:openaddress_be.pop(sid,None)
        # R APPROX_1: same side of street; APPROX_2: any side if not resolved.
        total=sum(map(len,missing.values()));i=0
        status(tr('II.2 — Approximation des numéros : {0:,} adresses restantes').format(total))
        for sid,number_keys in missing.items():
            _check(cancelled)
            by_number=defaultdict(list)
            for point in dict.fromkeys(openaddress_be.pop(sid,())):by_number[point[0]].append(point)
            numbers=sorted(by_number)
            sides=([n for n in numbers if n%2==0],[n for n in numbers if n%2==1])
            def nearest(n,parity,nums):
                if not nums:return None
                pos=bisect_left(nums,n)
                near=nums[max(0,pos-1):pos+1]
                delta=min(abs(n-a) for a in near)
                points=[p for a in near if abs(n-a)==delta for p in by_number[a]]
                if len(points)==1:return points[0]
                if len(points)==2:
                    preferred=[p for p in points if (n-p[0]>0)==(parity==0)]
                    if len(preferred)==1:return preferred[0]
                return None
            for n,parity in number_keys:
                _check(cancelled)
                candidate=nearest(n,parity,sides[n%2]) or nearest(n,parity,numbers)
                if candidate and abs(n-candidate[0])<=2*self.o['approx_num_max']:
                    FULL_GEOCODING[(sid,n,parity)]=candidate
                i+=1;_progress(status,'II.2 — Approximation',i,total)
        return FULL_GEOCODING

    # II.3 Geocodage sans numero
    def geocodage_sans_numero(self,out,r,adj):
        x,y=r['mid_x_31370'],r['mid_y_31370']
        if clean(x) and clean(y) and math.isfinite(float(x)) and math.isfinite(float(y)):
            out.update(x_31370=float(x),y_31370=float(y),cd_sector2024=r['mid_cd_sector2024'],phaco_statut='Milieu de rue',type_geocoding=('elargissement_adj ; ' if adj else '')+'mid_street')

    # III. FICHIER FINAL: jointure, desaggregation, ordre d'origine.
    # Summary, anonymisation and QGIS layer creation are handled by callers.
    def fichier_final(self,data_to_geocode,res,FULL_GEOCODING,fields,any_num,status,cancelled):
        status(tr('III — Jointure finale : secteurs et communes'))
        admin=read_frame(self.home/ADMIN_PATH)
        table_secteurs={row[0]:dict(zip(ADMIN,map(clean,row[1:]))) for row in zip(*(admin[k] for k in ['cd_sector2024']+ADMIN))}
        mid=self.o['mid_street'] or not any_num or not any(k in fields for k in ('colonne_num','colonne_num_rue','colonne_num_rue_code_postal'))
        for i,(original,n,p,street,recode,key) in enumerate(data_to_geocode,1):
            _check(cancelled)
            out=dict.fromkeys(OUT,'')
            out.update(phaco_id_adress=i,rue_to_geocode=original,rue_recoded=street,recode=recode,num_rue_clean=n,code_postal_to_geocode=p,Region=self.region.get(p,''),phaco_statut='Non géocodée')
            if key in res:
                r,dist,adj=res[key];sid=int(r['street_id_phaco']);pp=clean(r['postal_id'])
                out.update({k:clean(r[k]) for k in ('nom_propre_abv','ancien_nom_rue','mid_num','mid_x_31370','mid_y_31370','mid_cd_sector2024')})
                out.update(street_detected=self.full_names.get((sid,r['langue_detected']),r['street_detected']),street_id_phaco=sid,langue_detected=r['langue_detected'],postal_detected=pp,code_postal_to_geocode=pp,dist_fuzzy=dist,type_geocoding='elargissement_adj' if adj else '',phaco_statut='Rue détectée, numéro introuvable')
                point=FULL_GEOCODING.get((sid,n,int(r['street_detected_utf8'])%2)) if n is not None else None
                if point:
                    hn,x,y,c24,c25=point
                    out.update(house_number_sans_lettre=hn,approx_num=abs(n-hn),x_31370=x,y_31370=y,cd_sector2024=c24,cd_sector2025=c25,phaco_statut='Numéro exact' if hn==n else 'Numéro voisin')
                elif mid:self.geocodage_sans_numero(out,r,adj)
                out.update(table_secteurs.get(out['cd_sector2024'],{}))
            _progress(status,'III — Résultats',i,len(data_to_geocode))
            yield out

    def geocode_batch(self,rows,fields,status=lambda _:None,cancelled=lambda:False):
        """Run R's stages in order, yield one result per input row."""
        self.arrond_reads=0
        formatted,arronds,any_num=self.formatage_des_donnees(rows,fields,status,cancelled)
        corrected=self.corrections_adresses(formatted,fields,status,cancelled)
        del formatted
        res=self.jointure_rues(corrected,status,cancelled)
        points=self.jointure_adresses(corrected,res,arronds,status,cancelled)
        yield from self.fichier_final(corrected,res,points,fields,any_num,status,cancelled)

def phaco_geocode(rows,fields,path_data,options,status=lambda _:None,cancelled=lambda:False):
    """Batch interface mirroring the stages of the R phaco_geocode function."""
    yield from Engine(path_data,options).geocode_batch(rows,fields,status,cancelled)
