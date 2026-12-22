from .i18n import tr
import csv, json, shutil, tempfile, urllib.request, zipfile, re
from collections import Counter
from pathlib import Path
from qgis.PyQt.QtCore import QThread, pyqtSignal
from .phaco_geocode import phaco_geocode, OUT, STREET, ADMIN_PATH
from .summary import Summary, COLUMNS
from .rds import read_frame
from .spatial import complete, prepare_layer, canonical

URL='https://raw.githubusercontent.com/phacochr/phacochr_data/main/data_phacochr/phacochr_data_autre.zip'
URL_ADMIN=URL.replace('phacochr_data_autre.zip','phacochr_data_statbel_secteurs.zip')
REQUIRED=[STREET,'table_postal_arrond.rds','table_INS_recod_code_postal.rds','table_commune_adjacentes.rds','table_postal_com_name.rds']
def ready(home):
    p=Path(home)/'BeST'/'PREPROCESSED'
    try:
        if not (Path(home)/ADMIN_PATH).is_file() or not all((p/n).is_file() for n in REQUIRED):return False
        d=read_frame(p/'table_postal_arrond.rds')
        return all((p/f'data_arrond_PREPROCESSED_{int(a)}.rds').is_file() for a in set(d['arrond']))
    except Exception:return False

def download(home, status, cancelled):
    """Retain the complete official archive contents, not only geocoding files."""
    from pathlib import PurePosixPath
    import stat, filecmp
    home=Path(home); home.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=home,prefix='.download-') as td:
        root=Path(td)/'data';root.mkdir()
        zpath=Path(td)/'refs.zip'
        for url,label in [(URL,tr('Référentiels')),(URL_ADMIN,tr('Secteurs STATBEL'))]:
            with urllib.request.urlopen(url,timeout=60) as r,zpath.open('wb') as f:
                n=0
                while True:
                    if cancelled():raise RuntimeError(tr('Installation annulée'))
                    b=r.read(1024*1024)
                    if not b:break
                    f.write(b);n+=len(b);status(tr('{0} : {1:.0f} Mio téléchargés').format(label, n/1024**2))
            with zipfile.ZipFile(zpath) as z:
                for info in z.infolist():
                    name=info.filename.replace('\\','/')
                    p=PurePosixPath(name)
                    if p.is_absolute() or '..' in p.parts or any(':' in part for part in p.parts) or stat.S_ISLNK(info.external_attr>>16):
                        raise ValueError(tr('Chemin inattendu dans l’archive officielle'))
                    if not p.parts or p.parts[0] not in ('BeST','STATBEL','IBSA','OBSS','CHARLEROI'):
                        raise ValueError(tr('Dossier inattendu dans l’archive officielle : ')+name)
                    if cancelled():raise RuntimeError(tr('Installation annulée'))
                    dest=root.joinpath(*p.parts)
                    if info.is_dir():dest.mkdir(parents=True,exist_ok=True);continue
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    status(tr('Extraction : ')+name)
                    with z.open(info) as src,dest.open('wb') as dst:shutil.copyfileobj(src,dst)
            zpath.unlink()
        if not ready(root) or not complete(root):raise RuntimeError(tr('Référentiel officiel incomplet ou format modifié'))
        # Download and validate before replacing original files; leave project caches/results intact.
        for file in root.rglob('*'):
            if file.is_file():
                dest=home/file.relative_to(root)
                dest.parent.mkdir(parents=True,exist_ok=True)
                # Preserve the source timestamp (and the corresponding GeoPackage)
                # when the official file has not changed.
                if not dest.is_file() or not filecmp.cmp(file,dest,shallow=False):
                    file.replace(dest)

def write_csv(path,columns,rows):
    with open(path,'w',encoding='utf-8',newline='') as f:
        w=csv.writer(f);w.writerow(columns);w.writerows(rows)

def xlsx_rows(path, header=True):
    # GDAL's existing XLSX driver; no extra Python libraries required.
    from osgeo import gdal
    ds=gdal.OpenEx(str(path),gdal.OF_VECTOR,open_options=['HEADERS=FORCE' if header else 'HEADERS=DISABLE'])
    if ds is None:raise ValueError(tr('Impossible de lire le fichier Excel'))
    lyr=ds.GetLayer(0)
    if lyr is None:raise ValueError(tr('Classeur Excel vide'))
    definition=lyr.GetLayerDefn()
    names=[definition.GetFieldDefn(i).GetName() for i in range(definition.GetFieldCount())]
    yield names
    for feature in lyr:
        yield [feature.GetFieldAsString(i) if feature.IsFieldSetAndNotNull(i) else '' for i in range(len(names))]

def do_import(work,cfg,cancelled):
    # Reject multiple files even if the worker is called outside the dialog.
    if len(cfg['files']) != 1:
        raise ValueError(tr('Sélectionnez un seul fichier à géocoder.'))
    path=cfg['files'][0]
    n=0;preview=[];src=None
    with (work/'input.csv').open('w',newline='',encoding='utf-8') as out:
        writer=csv.writer(out)
        try:
            if cfg['type']=='xlsx':
                rows=iter(xlsx_rows(path,cfg['header']))
            else:
                enc={'UTF-8-BOM':'utf-8-sig','UTF-8':'utf-8-sig'}.get(cfg['encoding'],cfg['encoding'])
                src=open(path,newline='',encoding=enc)
                rows=csv.reader(src,delimiter=cfg['sep'],quotechar=cfg['quote'] or None,quoting=csv.QUOTE_MINIMAL if cfg['quote'] else csv.QUOTE_NONE)
            first=next(rows,None)
            if first is None:raise ValueError(tr('Fichier vide : ')+str(path))
            if cfg['header'] or cfg['type']=='xlsx': header=first
            else:
                import itertools
                header=['V'+str(i+1) for i in range(len(first))];rows=itertools.chain([first],rows)
            if not all(header) or len(set(header))!=len(header):raise ValueError(tr('Noms de colonnes vides ou en double'))
            writer.writerow(header)
            for row in rows:
                if cancelled():raise RuntimeError(tr('Annulé'))
                if len(row)!=len(header):raise ValueError(tr('Nombre de champs incorrect, ligne {0}').format(n+2))
                writer.writerow(row);n+=1
                if len(preview)<50:preview.append(row)
        finally:
            if src:src.close()
    if not n:raise ValueError(tr('Aucune ligne de données'))
    write_csv(work/'preview.csv',header,preview)
    (work/'input.json').write_text(json.dumps({'n':n}),encoding='utf-8')

def anonymised_columns(names,fields):
    # Match the R option: discard supplied street / house-number fields
    # and replace coordinates by the centroid of the 2024 statistical sector.
    # Other input fields are retained, so this is not a privacy guarantee.
    remove={v for k,v in fields.items() if k!='colonne_code_postal'}
    remove.update(('rue_to_geocode','rue_recoded','recode','street_detected','num_rue_clean',
                   'street_id_phaco','langue_detected','nom_propre_abv','mid_num','mid_x_31370',
                   'mid_y_31370','mid_cd_sector2024','house_number_sans_lettre',
                   'cd_sector2024_x_31370','cd_sector2024_y_31370'))
    return [k for k in names if k not in remove]+['phaco_anonymous']

def anonymised_row(row):
    row=dict(row)
    row['x_31370']=row['cd_sector2024_x_31370']
    row['y_31370']=row['cd_sector2024_y_31370']
    row['phaco_anonymous']=1 if row['cd_sector2024'] else ''
    return row

def do_geocode(home,work,cfg,status,cancelled):
    status(tr('0 — Préparation du géocodage'))
    dest=Path(cfg['output']);dest.mkdir(parents=True,exist_ok=False)
    summary=Summary()
    try:
        # Keep the original data on disk. The batch engine retains only the
        # address fields and lookup keys; original attributes are streamed
        # back in exactly the input order for the final join.
        with (work/'input.csv').open(newline='',encoding='utf-8') as f, (work/'input.csv').open(newline='',encoding='utf-8') as original, (dest/'resultats.csv').open('w',newline='',encoding='utf-8') as out:
            reader=csv.DictReader(f);names=reader.fieldnames
            if set(names)&set(OUT):raise ValueError(tr('Colonnes réservées déjà présentes : ')+', '.join(set(names)&set(OUT)))
            anon=cfg['options'].get('anonymous',False)
            colnames=anonymised_columns(names+OUT,cfg['fields']) if anon else names+OUT
            writer=csv.DictWriter(out,fieldnames=colnames,extrasaction='ignore');writer.writeheader()
            results=phaco_geocode(reader,cfg['fields'],home,cfg['options'],status,cancelled)
            for row,r in zip(csv.DictReader(original),results):
                if cancelled():raise RuntimeError(tr('Annulé'))
                summary.add(r)
                writer.writerow(anonymised_row(dict(row,**r)) if anon else dict(row,**r))
        write_csv(work/'summary.csv',COLUMNS,summary.rows())
    except Exception:
        shutil.rmtree(dest)
        raise

class Worker(QThread):
    status=pyqtSignal(str)
    success=pyqtSignal()
    failure=pyqtSignal(str)
    def __init__(self,op,home,work,cfg,parent=None):
        super().__init__(parent);self.op=op;self.home=home;self.work=work;self.cfg=cfg
    def run(self):
        try:
            if self.op=='setup':
                if self.cfg.get('force_download') or not (ready(self.home) and complete(self.home)):
                    download(self.home,self.status.emit,self.isInterruptionRequested)
            elif self.op=='import':do_import(self.work,self.cfg,self.isInterruptionRequested)
            elif self.op=='geocode':do_geocode(self.home,self.work,self.cfg,self.status.emit,self.isInterruptionRequested)
            elif self.op=='reference':
                self.layer_paths=[]
                datasets=self.cfg['datasets']
                for i,k in enumerate(datasets,1):
                    if self.isInterruptionRequested():raise RuntimeError(tr('Annulé'))
                    key=canonical(k)
                    prefix=tr('Référentiel {0}/{1} — ').format(i, len(datasets))
                    self.status.emit(prefix+key)
                    path=prepare_layer(self.home,key,lambda msg:self.status.emit(prefix+msg),self.isInterruptionRequested)
                    self.layer_paths.append((key,str(path)))
            self.success.emit()
        except Exception as e:
            import traceback
            self.failure.emit(str(e)+'\n'+traceback.format_exc())
