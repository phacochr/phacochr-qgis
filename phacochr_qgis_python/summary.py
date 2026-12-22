"""PhacochR 1.0.2 regional summary, including original row count."""
from collections import Counter, defaultdict

COLUMNS=['Region','n','Valid rue(%)','Rue detect.(%valid)','stringdist (moy)','Geocode(%tot)','Geocode(%valid)','Approx.(n)','Elarg.(n)','Mid.(n)','Abrev.(n)','Rue FR','Rue NL','Rue DE','Coord non valides','Dupliques']
class Summary:
    def __init__(self):
        self.buckets=defaultdict(Counter)
    def add(self,r):
        for region in ('Total',r['Region'] or ''):
            c=self.buckets[region]
            c['n']+=1;c['valid']+=bool(r['rue_to_geocode']);c['street']+=bool(r['street_detected'])
            if r['dist_fuzzy']!='':c['dist']+=float(r['dist_fuzzy']);c['ndist']+=1
            c['geo']+=r['x_31370']!=''
            c['approx']+=r['approx_num'] not in ('',None,0)
            c['adj']+='elargissement_adj' in r['type_geocoding']
            c['mid']+='mid_street' in r['type_geocoding']
            c['abv']+=r['nom_propre_abv'] in ('1','1.0')
            c['lang']+=bool(r['langue_detected']);c[r['langue_detected']]+=1
            c['zero']+=r['x_31370'] in (0,'0.00000')
    def rows(self):
        n=self.buckets['Total']['n']
        row=['Total (original)',n]+['']*(len(COLUMNS)-3)+[0];row[COLUMNS.index('Approx.(n)')]=0;yield row
        for region in ('Bruxelles','Flandre','Wallonie','','Total'):
            c=self.buckets.get(region)
            if not c:
                continue
            def ratio(a,b,rounded=True):
                if not c[b]:return ''
                x=c[a]/c[b]*100
                return round(x,1) if rounded else x
            yield [region,c['n'],ratio('valid','n'),ratio('street','valid'),c['dist']/c['ndist'] if c['ndist'] else '',ratio('geo','n'),ratio('geo','valid'),c['approx'],c['adj'],c['mid'],c['abv'],ratio('FR','lang',False),ratio('NL','lang',False),ratio('DE','lang',False),c['zero'],0]
