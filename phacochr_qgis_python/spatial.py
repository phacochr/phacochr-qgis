"""Load PhacochR's official RDS reference layers into QGIS, without R.

The catalog and filters follow phaco_data.R from PhacochR 1.0.2
(Joël Gires, Hugo Perilleux, GPL-3-or-later). RDS originals are retained;
requested layers are constructed in memory without persistent copies.
"""
from .i18n import tr
from pathlib import Path
import datetime
import math
import struct
import numpy as np
from .rds import read_frame

CATALOG={}
def _add(key,label,path,brussels=False,spatial=True):
    CATALOG[key]=(label,path,brussels,spatial)

for year,filename in [(2011,'sh_statbel_statistical_sectors_31370_2011_2017.rds'),(2024,'sh_statbel_statistical_sectors_31370_20240101.rds'),(2025,'sh_statbel_statistical_sectors_31370_20250101.rds')]:
    p='STATBEL/secteurs_statistiques/'+filename
    _add(f'sec{year}',f'Statbel — Secteurs statistiques {year} — Belgique',p)
    _add(f'sec_bxl{year}',f'Statbel — Secteurs statistiques {year} — Bruxelles',p,True)
for year in (2011,2024,2025):
    p=f'STATBEL/communes/communes{year}.rds'
    _add(f'communes{year}',f'Statbel — Communes {year} — Belgique',p)
    _add(f'communes_bxl{year}',f'Statbel — Communes {year} — Bruxelles',p,True)
    _add(f'quartiers{year}',f'IBSA — Quartiers du monitoring {year}',f'IBSA/quartiers{year}.rds')
for year in (2024,2025):
    _add(f'couronnes{year}',f'IBSA — Couronnes {year}',f'IBSA/couronnes{year}.rds')
_add('qss','Vivalis — Quartiers social-santé 2024','OBSS/QSS_2024.rds')
_add('bassins','Vivalis — Bassins 2024','OBSS/Bassins_2024.rds')
for key,label in [('provinces','Provinces'),('regions','Régions'),('belgique','Belgique'),('rbc','Région de Bruxelles-Capitale')]:
    _add(key,'Statbel — '+label,f'STATBEL/autres/{key}.rds')
_add('conv_sec2024_2025','Table — Conversion secteurs 2024/2025','STATBEL/secteurs_statistiques/Statsect2025_2024.rds',spatial=False)
_add('conv_postal_communes2024','Table — Conversion codes postaux / communes 2024','STATBEL/code_postaux/Conversion Postal code_Refnis code_va01012019.rds',spatial=False)
_add('rues','Table — Rues BeST','BeST/PREPROCESSED/belgium_street_abv_PREPROCESSED.rds',spatial=False)
_add('adresses','Table — Adresses BeST (ensemble national, volumineux)','BeST/PREPROCESSED/data_arrond_PREPROCESSED_*.rds',spatial=False)
ALIASES={'sec':'sec2024','sec_bxl':'sec_bxl2024','communes':'communes2024','communes_bxl':'communes_bxl2024','quartiers':'quartiers2024','couronnes':'couronnes2024'}
# Additional original RDS files installed by phaco_setup_data.
EXTRAS=['STATBEL/secteurs_statistiques/table_secteurs_prov_commune_quartier.rds',
        'STATBEL/prenoms/TA_POP_2018_F.rds','STATBEL/prenoms/TA_POP_2018_M.rds',
        'CHARLEROI/Rues-Nouveaux-noms_2024-01-17.rds']

def catalog_label(key):
    """Localized display name, independent of the persistent dataset key."""
    return tr(CATALOG[canonical(key)][0])

def complete(home):
    home=Path(home)
    return all((home/p).is_file() for p in set([v[1] for v in CATALOG.values() if '*' not in v[1]]+EXTRAS))

def canonical(key):
    key=ALIASES.get(key,key)
    if key not in CATALOG:raise ValueError(tr('Jeu de données PhacochR inconnu : ')+str(key))
    return key

def sources(home,key):
    home=Path(home);key=canonical(key);path=CATALOG[key][1]
    if key=='adresses':
        arr=read_frame(home/'BeST/PREPROCESSED/table_postal_arrond.rds')['arrond']
        expected={int(a) for a in arr}
        result=sorted(home/'BeST/PREPROCESSED'/f'data_arrond_PREPROCESSED_{a}.rds' for a in expected)
    else:result=[home/path]
    if not result or any(not p.is_file() for p in result):raise FileNotFoundError(tr('Référentiel non installé : ')+path)
    return result

def _attrs(x):return getattr(x,'attrs',{})
def _classes(x):return _attrs(x).get('class',[])
def _wkb_polygon(rings):
    chunks=[struct.pack('<BII',1,3,len(rings))]
    for ring in rings:
        dims=_attrs(ring).get('dim')
        if dims is None or list(dims)[1:]!=[2]:raise ValueError(tr('Anneau RDS non XY'))
        coords=np.asarray(ring).reshape(tuple(dims),order='F')
        chunks.extend((struct.pack('<I',len(coords)),coords.astype('<f8',order='C',copy=False).tobytes(order='C')))
    return b''.join(chunks)

def _wkb(g,multi):
    cls=_classes(g)
    if 'MULTIPOLYGON' in cls:
        polygons=g
    elif 'POLYGON' in cls:
        if not multi:return _wkb_polygon(g)
        polygons=[g] if len(g) else []
    else:raise ValueError(tr('Type de géométrie RDS non pris en charge : ')+str(cls))
    return struct.pack('<BII',1,6,len(polygons))+b''.join(_wkb_polygon(p) for p in polygons)

def _field_type(values):
    from qgis.PyQt.QtCore import QVariant
    cls=_classes(values)
    if 'Date' in cls:return QVariant.Date
    if isinstance(values,np.ndarray):
        if values.dtype.kind in 'iu':return QVariant.Int
        if values.dtype.kind=='f':return QVariant.Double
    if isinstance(values,list) and all(v is None or isinstance(v,str) for v in values):return QVariant.String
    raise ValueError(tr('Type de champ RDS non pris en charge : ')+str(cls))

def _field_value(value,kind,QVariant,QDate):
    if value is None:return None
    if isinstance(value,(float,np.floating)) and math.isnan(float(value)):return None
    if kind==QVariant.Int:
        n=int(value)
        return None if n==-2147483648 else n
    if kind==QVariant.Double:return float(value)
    if kind==QVariant.Date:
        date=datetime.date(1970,1,1)+datetime.timedelta(days=int(value))
        return QDate(date.year,date.month,date.day)
    return str(value)

def prepare_layer(home,key,status=lambda s:None,cancelled=lambda:False):
    """Build a temporary memory layer from original RDS files.

    Create and use the layer in the calling thread. The caller must transfer
    ownership to the GUI thread before adding it to a QGIS project.
    """
    from qgis.core import (QgsCoordinateReferenceSystem,QgsFeature,QgsField,
        QgsFields,QgsGeometry,QgsMemoryProviderUtils,QgsWkbTypes)
    from qgis.PyQt.QtCore import QVariant,QDate
    key=canonical(key);_,_,bxl,spatial=CATALOG[key]
    label=catalog_label(key)
    paths=sources(home,key)
    layer=None;provider=None;names=None;kinds=None;multi=False;count=0
    batch=[]
    def flush():
        if not batch:return
        if cancelled():raise RuntimeError(tr('Annulé'))
        ok,_=provider.addFeatures(batch)
        if not ok:raise RuntimeError(tr('Impossible d’ajouter les entités à la couche temporaire'))
        batch.clear()
    for path in paths:
        if cancelled():raise RuntimeError(tr('Annulé'))
        status(tr('Lecture : ')+path.name)
        frame=read_frame(path,metadata=True)
        geomcol=_attrs(frame).get('sf_column',[None])[0] if spatial else None
        if spatial and geomcol not in frame:raise ValueError(tr('Objet sf attendu : ')+path.name)
        cur_names=[n for n in frame if n!=geomcol]
        cur_kinds=[_field_type(frame[n]) for n in cur_names]
        if layer is None:
            names,kinds=cur_names,cur_kinds
            fields=QgsFields()
            for name,kind in zip(names,kinds):
                if not fields.append(QgsField(name,kind)):
                    raise RuntimeError(tr('Champ non créé : ')+name)
            crs=QgsCoordinateReferenceSystem()
            geomtype=QgsWkbTypes.NoGeometry
            if spatial:
                g=frame[geomcol]
                if not crs.createFromWkt(_attrs(g).get('crs',{})['wkt'][0]):
                    raise ValueError(tr('SCR RDS invalide'))
                multi=any('MULTIPOLYGON' in _classes(v) for v in g)
                geomtype=QgsWkbTypes.MultiPolygon if multi else QgsWkbTypes.Polygon
            layer=QgsMemoryProviderUtils.createMemoryLayer(label,fields,geomtype,crs,False)
            if layer is None or not layer.isValid():raise RuntimeError(tr('Impossible de créer la couche'))
            provider=layer.dataProvider()
            if spatial:provider.createSpatialIndex()
        elif cur_names!=names or cur_kinds!=kinds:raise ValueError(tr('Schémas RDS différents'))
        columns=[frame[n] for n in names]
        for i in range(len(next(iter(frame.values())))):
            if cancelled():raise RuntimeError(tr('Annulé'))
            if bxl:
                try:
                    if int(frame['cd_rgn_refnis'][i])!=4000:continue
                except (ValueError,TypeError):continue
            feat=QgsFeature(fields)
            feat.setAttributes([_field_value(col[i],k,QVariant,QDate) for col,k in zip(columns,kinds)])
            if spatial:
                geom=QgsGeometry()
                # fromWkb is a mutating operation; it returns no value in PyQGIS.
                geom.fromWkb(_wkb(frame[geomcol][i],multi))
                if geom.isNull():raise ValueError(tr('Géométrie WKB invalide'))
                feat.setGeometry(geom)
            batch.append(feat);count+=1
            if len(batch)>=4096:flush()
            if count%1000==0:status(tr('{0} : {1:,} entités').format(label,count))
        flush()
        del columns,frame
    if layer is None or layer.featureCount()!=count:raise RuntimeError(tr('Couche temporaire incomplète'))
    if cancelled():raise RuntimeError(tr('Annulé'))
    layer.updateExtents()
    return layer

def phaco_data(data,path_data=None,add_to_project=False):
    """QGIS equivalent to R phaco_data(): return a temporary QgsVectorLayer.

    Call from the QGIS Python console, e.g.
    phaco_data('sec2024', add_to_project=True).
    """
    from qgis.core import QgsProject
    from qgis.PyQt.QtCore import QSettings,QStandardPaths
    if path_data is None:
        path_data=QSettings().value('PhacochR_QGIS_Python/home',str(Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))/'phacochr-python'))
    layer=prepare_layer(path_data,data)
    if add_to_project:QgsProject.instance().addMapLayer(layer)
    return layer
