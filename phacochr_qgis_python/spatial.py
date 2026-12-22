"""Load PhacochR's official RDS reference layers into QGIS, without R.

The catalog and filters follow phaco_data.R from PhacochR 1.0.2
(Joël Gires, Hugo Perilleux, GPL-3-or-later). RDS originals are retained;
persistent, indexed GeoPackages are built on demand and reused.
"""
from .i18n import tr
from pathlib import Path
import hashlib
import datetime
import math
import os
import struct
import uuid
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
# Additional official files installed by phaco_setup_data (not phaco_data choices).
EXTRAS=['STATBEL/secteurs_statistiques/table_secteurs_prov_commune_quartier.rds',
        'STATBEL/prenoms/TA_POP_2018_F.rds','STATBEL/prenoms/TA_POP_2018_M.rds',
        'IBSA/MQ_Communes_Quartiers_Secteurs.xlsx','IBSA/conversion_secteur_quartier_2025.csv',
        'CHARLEROI/Rues-Nouveaux-noms_2024-01-17.rds','CHARLEROI/Rues-Nouveaux-noms_2024-01-17.xlsx',
        'CHARLEROI/prenoms/Lien.txt','CHARLEROI/prenoms/TA_POP_2018_F.xlsx','CHARLEROI/prenoms/TA_POP_2018_M.xlsx',
        'BeST/openaddress/log.csv']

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

def _field_type(ogr,values):
    cls=_classes(values)
    if 'Date' in cls:return ogr.OFTDate
    if isinstance(values,np.ndarray):
        if values.dtype.kind in 'iu':
            return ogr.OFTInteger
        if values.dtype.kind=='f':return ogr.OFTReal
    if isinstance(values,list) and all(v is None or isinstance(v,str) for v in values):return ogr.OFTString
    raise ValueError(tr('Type de champ RDS non pris en charge : ')+str(cls))

def _set_field(feature,index,value,kind,ogr):
    if value is None:return
    if isinstance(value,(float,np.floating)) and math.isnan(float(value)):return
    if kind==ogr.OFTInteger:
        n=int(value)
        if n!=-2147483648:feature.SetField(index,n)
    elif kind==ogr.OFTReal:feature.SetField(index,float(value))
    elif kind==ogr.OFTDate:
        date=datetime.date(1970,1,1)+datetime.timedelta(days=int(value))
        feature.SetField(index,date.year,date.month,date.day,0,0,0,0)
    else:feature.SetField(index,str(value))

def layer_path(home,key,paths=None):
    """Stable filename tied to the exact installed source versions."""
    key=canonical(key)
    digest=hashlib.sha256()
    for p in (sources(home,key) if paths is None else paths):
        st=p.stat();digest.update(f'{p.name}:{st.st_size}:{st.st_mtime_ns}'.encode())
    return Path(home)/'qgis_layers'/f'{key}-{digest.hexdigest()[:12]}.gpkg'

def is_cached(home,key):
    """Check for a GeoPackage for the current source version without writing."""
    try:
        target=layer_path(home,key)
        return target.is_file() and target.stat().st_size>0
    except (OSError,ValueError):return False

def prepare_layer(home,key,status=lambda s:None,cancelled=lambda:False):
    """Build or reuse a stable GeoPackage for a requested dataset."""
    from osgeo import ogr,osr
    key=canonical(key);label,_,bxl,spatial=CATALOG[key]
    label=catalog_label(key)
    paths=sources(home,key)
    target=layer_path(home,key,paths)
    if target.is_file():
        ds=ogr.Open(str(target),0)
        if ds and ds.GetLayerByName(key):
            ds=None;return target
        ds=None
    target.parent.mkdir(parents=True,exist_ok=True)
    temporary=target.with_name('.'+target.stem+'-'+uuid.uuid4().hex+'.gpkg')
    ds=None;layer=None
    try:
        gdal_driver=ogr.GetDriverByName('GPKG')
        ds=gdal_driver.CreateDataSource(str(temporary))
        if ds is None:raise RuntimeError(tr('Impossible de créer le GeoPackage'))
        count=0;names=None;kinds=None;multi=False
        for path in paths:
            if cancelled():raise RuntimeError(tr('Annulé'))
            status(tr('Lecture : ')+path.name)
            frame=read_frame(path,metadata=True)
            geomcol=_attrs(frame).get('sf_column',[None])[0] if spatial else None
            if spatial and geomcol not in frame:raise ValueError(tr('Objet sf attendu : ')+path.name)
            cur_names=[n for n in frame if n!=geomcol]
            cur_kinds=[_field_type(ogr,frame[n]) for n in cur_names]
            if layer is None:
                names,kinds=cur_names,cur_kinds
                crs=None;geomtype=ogr.wkbNone
                if spatial:
                    g=frame[geomcol]
                    crsobj=_attrs(g).get('crs',{})
                    crs=osr.SpatialReference()
                    if crs.ImportFromWkt(crsobj['wkt'][0])!=0:raise ValueError(tr('SCR RDS invalide'))
                    crs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
                    multi=any('MULTIPOLYGON' in _classes(v) for v in g)
                    geomtype=ogr.wkbMultiPolygon if multi else ogr.wkbPolygon
                fid='_phaco_fid'
                while fid in names:fid+='_' 
                layer=ds.CreateLayer(key,srs=crs,geom_type=geomtype,options=['FID='+fid]+(['GEOMETRY_NAME='+geomcol,'SPATIAL_INDEX=YES'] if spatial else []))
                if layer is None:raise RuntimeError(tr('Impossible de créer la couche'))
                for name,kind in zip(names,kinds):
                    if layer.CreateField(ogr.FieldDefn(name,kind))!=0:raise RuntimeError(tr('Champ non créé : ')+name)
                if layer.StartTransaction()!=0:raise RuntimeError(tr('Transaction non démarrée'))
            elif cur_names!=names or cur_kinds!=kinds:raise ValueError(tr('Schémas RDS différents'))
            # Keep original coordinates, rings, attributes, and source row order.
            for i in range(len(next(iter(frame.values())))):
                if cancelled():raise RuntimeError(tr('Annulé'))
                if bxl:
                    try:
                        if int(frame['cd_rgn_refnis'][i])!=4000:continue
                    except (ValueError,TypeError):continue
                feat=ogr.Feature(layer.GetLayerDefn())
                for j,(n,k) in enumerate(zip(names,kinds)):_set_field(feat,j,frame[n][i],k,ogr)
                if spatial:
                    g=ogr.CreateGeometryFromWkb(_wkb(frame[geomcol][i],multi))
                    if g is None:raise ValueError(tr('Géométrie WKB invalide'))
                    feat.SetGeometry(g)
                if layer.CreateFeature(feat)!=0:raise RuntimeError(tr('Écriture GeoPackage échouée'))
                feat=None;count+=1
                if count%1000==0:status(tr('{0} : {1:,} entités').format(label, count))
        if layer.CommitTransaction()!=0:raise RuntimeError(tr('Écriture GeoPackage non validée'))
        layer=None;ds=None
        ds=ogr.Open(str(temporary),0)
        if ds is None or ds.GetLayerByName(key).GetFeatureCount()!=count:raise RuntimeError(tr('GeoPackage incomplet'))
        ds=None;temporary.replace(target)
        return target
    except Exception:
        layer=None;ds=None
        for suffix in ('','-wal','-shm','-journal'):
            try:Path(str(temporary)+suffix).unlink()
            except FileNotFoundError:pass
        raise

def phaco_data(data,path_data=None,add_to_project=False):
    """QGIS equivalent to R phaco_data(): return a QgsVectorLayer.

    Call from the QGIS Python console, e.g.
    phaco_data('sec2024', add_to_project=True).
    """
    from qgis.core import QgsVectorLayer,QgsProject
    from qgis.PyQt.QtCore import QSettings,QStandardPaths
    if path_data is None:
        path_data=QSettings().value('PhacochR_QGIS_Python/home',str(Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))/'phacochr-python'))
    key=canonical(data)
    path=prepare_layer(path_data,key)
    layer=QgsVectorLayer(str(path)+'|layername='+key,catalog_label(key),'ogr')
    if not layer.isValid():raise RuntimeError(tr('Impossible de charger ')+key)
    if add_to_project:QgsProject.instance().addMapLayer(layer)
    return layer
