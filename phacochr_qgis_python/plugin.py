"""PhacochR QGIS interface."""
from .i18n import tr, install_translator, remove_translator, display_decimal
import csv
import json
import shutil
import tempfile
from time import perf_counter
from pathlib import Path
from datetime import datetime
from uuid import uuid4

from qgis.PyQt.QtCore import QSettings, QStandardPaths, QUrl, QUrlQuery, Qt, QTimer
from qgis.PyQt.QtGui import QIcon, QPixmap
from qgis.PyQt.QtWidgets import (
    QAction, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QAbstractItemView, QMenu, QMessageBox, QPlainTextEdit, QProgressBar,
    QPushButton, QScrollArea, QSpinBox, QSplitter, QTabWidget, QTableWidget,
    QTableWidgetItem, QToolButton, QVBoxLayout, QWidget,
)
from qgis.core import QgsApplication, QgsMapLayerProxyModel, QgsProject, QgsVectorLayer, QgsVariantUtils
from qgis.gui import QgsMapLayerComboBox
from .tasks import Worker, ready
from .spatial import CATALOG, complete, is_cached, catalog_label

HERE = Path(__file__).parent
KEY = "PhacochR_QGIS_Python/"
GEOCODE_DEFAULTS = dict(
    method_stringdist="lcs", error_max=4, elargissement_com_adj=True,
    error_max_adj=2, approx_num_max=50, mid_street=True,
    corrections_REGEX=True, special_char_insensitive=True,
    anonymous=False, lang_encoded=("FR","NL","DE"),
)
# Same selection and order as the console table in phaco_geocode.R.
CONSOLE_SUMMARY_COLUMNS = ["Region", "n", "Valid rue(%)", "Rue detect.(%valid)",
                           "Approx.(n)", "Elarg.(n)", "Mid.(n)", "Geocode(%valid)",
                           "Geocode(%tot)"]
FIELD_LABELS = [
    ("colonne_num", "Numéro"),
    ("colonne_rue", "Rue"),
    ("colonne_code_postal", "Code postal"),
    ("colonne_num_rue", "Numéro + Rue"),
    ("colonne_rue_code_postal", "Rue + Code postal"),
    ("colonne_num_rue_code_postal", "Numéro + Rue + Code postal"),
]
VALID = [set(x) for x in [
    ("colonne_num", "colonne_rue", "colonne_code_postal"),
    ("colonne_num_rue", "colonne_code_postal"),
    ("colonne_num_rue_code_postal",),
    ("colonne_rue", "colonne_code_postal"),
    ("colonne_rue_code_postal",),
]]


def combo(items):
    c = QComboBox()
    for label, value in items:
        c.addItem(label, value)
    return c


def checkbox(label, checked=True):
    c = QCheckBox(label)
    c.setChecked(checked)
    return c


def button(label, fn):
    b = QPushButton(label)
    b.clicked.connect(fn)
    return b


def note(text):
    label = QLabel(text)
    label.setWordWrap(True)
    return label


def table():
    t = QTableWidget()
    t.setEditTriggers(QTableWidget.NoEditTriggers)
    t.setAlternatingRowColors(True)
    return t


def fill_table(t, path, columns=None, omit_original=False, summary=False):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = next(reader, [])
        rows = list(reader)
    if omit_original:
        rows = [r for r in rows if r and r[0] != "Total (original)"]
    if columns is not None:
        indices = [header.index(name) for name in columns]
        rows = [[r[i] for i in indices] for r in rows]
        header = list(columns)
    t.clear()
    t.setColumnCount(len(header))
    t.setRowCount(len(rows))
    t.setHorizontalHeaderLabels([tr(h) for h in header] if summary else header)
    for i, row in enumerate(rows):
        for j, value in enumerate(row[:len(header)]):
            t.setItem(i, j, QTableWidgetItem(tr(value) if summary and j == 0 else value))
    t.resizeColumnsToContents()
    for j in range(len(header)):
        t.setColumnWidth(j, min(320, max(80, t.columnWidth(j))))
    return header


class Plugin:
    def __init__(self, iface):
        self.iface = iface
        self.dialog = None
        self.action = None
        self.references_action = None
        self.toolbar_action = None

    def initGui(self):
        install_translator()
        brand = QIcon(str(HERE / "logo.png"))
        self.action = QAction(QIcon(str(HERE / "geocode.svg")), tr('Géocode'), self.iface.mainWindow())
        self.action.setIconVisibleInMenu(True)
        self.action.setToolTip(tr('PhacochR — Géocode'))
        self.action.triggered.connect(self.open)
        self.iface.addPluginToVectorMenu("PhacochR", self.action)
        self.iface.addPluginToMenu("PhacochR", self.action)
        self.references_action = QAction(QIcon(str(HERE / "data.svg")), tr('Data'), self.iface.mainWindow())
        self.references_action.setIconVisibleInMenu(True)
        self.references_action.triggered.connect(self.open_references)
        self.iface.addPluginToVectorMenu("PhacochR", self.references_action)
        self.iface.addPluginToMenu("PhacochR", self.references_action)

        # QGIS creates the submenus. Decorate their own menu actions without
        # replacing the menus or inserting extra entries.
        for widget in self.action.associatedWidgets():
            if isinstance(widget, QMenu) and widget.title().replace("&", "") == "PhacochR":
                widget.setIcon(brand)
                widget.menuAction().setIconVisibleInMenu(True)

        # Keep the original PhacochR logo in the main toolbar.
        self.toolbar_action = QAction(brand, tr('Géocode'), self.iface.mainWindow())
        self.toolbar_action.setToolTip(tr('PhacochR — Géocode'))
        self.toolbar_action.triggered.connect(self.open)
        self.iface.addToolBarIcon(self.toolbar_action)

    def open(self):
        if self.dialog is None:
            self.dialog = Dialog(self.iface)
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

    def open_references(self):
        if self.dialog is None:self.dialog=Dialog(self.iface)
        if not self.dialog.ready_info:
            self.open()
            return
        self.dialog.open_references()

    def unload(self):
        if self.references_action:
            self.iface.removePluginVectorMenu("PhacochR",self.references_action)
            self.iface.removePluginMenu("PhacochR",self.references_action)
            self.references_action.deleteLater()
            self.references_action=None
        if self.dialog:
            self.dialog.shutdown()
            self.dialog.deleteLater()
            self.dialog = None
        if self.action:
            self.iface.removePluginVectorMenu("PhacochR", self.action)
            self.iface.removePluginMenu("PhacochR", self.action)
            self.action.deleteLater()
            self.action = None
        if self.toolbar_action:
            self.iface.removeToolBarIcon(self.toolbar_action)
            self.toolbar_action.deleteLater()
            self.toolbar_action = None
        remove_translator()


class Dialog(QDialog):
    def __init__(self, iface):
        super().__init__(iface.mainWindow())
        self.iface = iface
        self.setWindowTitle(tr('PhacochR — Géocode'))
        self.resize(1060, 670)
        self.settings = QSettings()
        root = QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation)
        self.default_home = Path(root) / "phacochr-python"
        self.home = Path(str(self.settings.value(KEY+"home", str(self.default_home))))
        
        self.tmp = tempfile.TemporaryDirectory(prefix="phacochr-")
        self.work = Path(self.tmp.name)
        self.process = None
        self.reference_dialog = None
        self.settings_dialog = None
        self.ready_info = ready(self.home) and complete(self.home)
        self.loaded = False
        self.loaded_example = False
        self.pending_example = False
        self.example_auto_attempted = False
        self.reference_log = ""
        self.files = []
        self.pending_output = None
        self.geocode_started = None
        self.op = None
        self.outer = QVBoxLayout(self)
        top = QHBoxLayout()
        title = QLabel(tr('<b>PhacochR</b> — Géocodage des adresses belges'))
        brand = QLabel()
        brand.setPixmap(QPixmap(str(HERE / "logo.png")).scaled(48, 56, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        top.addWidget(brand)
        top.addWidget(title)
        top.addStretch()
        self.config_btn = QToolButton()
        self.config_btn.setIcon(QgsApplication.getThemeIcon("/mActionOptions.svg"))
        if self.config_btn.icon().isNull():self.config_btn.setText("⚙")
        self.config_btn.setToolTip(tr('Paramètres de PhacochR'))
        self.config_btn.setAccessibleName(tr('Paramètres de PhacochR'))
        self.config_btn.clicked.connect(self.configure)
        self.config_btn.setAutoRaise(True)
        top.addWidget(self.config_btn)
        self.outer.addLayout(top)
        self.setup_panel = QGroupBox(tr('Première installation'))
        setup_lay = QVBoxLayout(self.setup_panel)
        setup_lay.addWidget(note(tr('Télécharge les données nécessaires (environ 153 Mio installés). Le géocodage et toutes les données seront accessibles hors ligne.')))
        setup_lay.addWidget(QLabel(tr('Dossier d’installation de PhacochR')))
        location_row = QHBoxLayout()
        self.location = QLineEdit(str(self.home))
        self.location.setPlaceholderText(tr('Chemin absolu du dossier PhacochR'))
        self.location_button = button(tr('Parcourir…'), self.choose_location)
        location_row.addWidget(self.location, 1)
        location_row.addWidget(self.location_button)
        setup_lay.addLayout(location_row)
        self.space_label = note("")
        setup_lay.addWidget(self.space_label)
        self.location.textChanged.connect(self.refresh_space)
        self.refresh_space()
        setup_row = QHBoxLayout()
        self.setup_btn = button(tr('Installer / préparer PhacochR'), self.prepare)
        self.setup_btn.setMinimumHeight(36)
        setup_row.addWidget(self.setup_btn)
        self.cancel_btn = button(tr('Annuler'), self.cancel_setup)
        self.cancel_btn.hide()
        setup_lay.addLayout(setup_row)
        self.outer.addWidget(self.setup_panel)
        self.tabs = QTabWidget()
        self.outer.addWidget(self.tabs, 1)
        self.build_import()
        self.build_geocode()
        status = QHBoxLayout()
        self.status = QLabel(tr('Préparez PhacochR pour commencer.'))
        self.status.setWordWrap(True)
        status.addWidget(self.status, 1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setMaximumWidth(170)
        self.progress.hide()
        status.addWidget(self.progress)
        status.addWidget(self.cancel_btn)
        self.outer.addLayout(status)
        self.log_toggle = QToolButton()
        self.log_toggle.setText(tr('Journal technique'))
        self.log_toggle.setCheckable(True)
        self.log_toggle.clicked.connect(lambda b: self.log.setVisible(b))
        self.outer.addWidget(self.log_toggle)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(120)
        self.log.document().setMaximumBlockCount(0)
        self.log.hide()
        self.outer.addWidget(self.log)
        self.update_source()
        self.refresh_ready()

    def refresh_ready(self):
        ready = bool(self.ready_info)
        self.setup_panel.setVisible(not ready)
        self.tabs.setEnabled(ready)
        self.tabs.setVisible(ready)
        self.resize(1060, 670) if ready else self.resize(710, 370)
        self.record_status(tr('PhacochR prêt — géocodage et données accessibles hors ligne.') if ready else tr('Préparez PhacochR pour commencer.'))

    def record_status(self,message):
        self.status.setText(message)
        self.log.appendPlainText(message)

    def maybe_import_example(self):
        # The default preview is loaded once, without starting geocoding.
        if (self.isVisible() and self.ready_info and not self.process and not self.loaded
                and self.source.currentData()=="example" and not self.example_auto_attempted):
            self.example_auto_attempted=True
            self.import_data()

    def showEvent(self,event):
        super().showEvent(event)
        QTimer.singleShot(0,self.maybe_import_example)

    def choose_location(self):
        selected = QFileDialog.getExistingDirectory(self, tr('Choisir le dossier des données'), self.location.text())
        if selected:
            self.location.setText(selected)

    def refresh_space(self):
        try:
            path=Path(self.location.text()).expanduser()
            while not path.exists() and path!=path.parent:path=path.parent
            free=shutil.disk_usage(path).free
            self.space_label.setText(tr('Espace disponible : {0:.0f} Mio. Prévoir environ 300 Mio libres pour le téléchargement et l’extraction. Les GeoPackages ne sont créés qu’à la demande.').format(free/1024**2))
        except OSError:
            self.space_label.setText(tr('Dossier inaccessible'))

    def prepare(self):
        if self.process:return
        p=Path(self.location.text()).expanduser()
        if not p.is_absolute() or p==p.parent:return self.warn(tr('Choisissez un sous-dossier absolu.'))
        try:p.mkdir(parents=True,exist_ok=True)
        except OSError as e:return self.warn(str(e))
        self.home=p
        self.settings.setValue(KEY+"home",str(p))
        if ready(p) and complete(p):
            self.ready_info=True
            self.refresh_ready()
            self.maybe_import_example()
        else:
            self.ready_info=False
            self.run("setup",{})

    def cancel_setup(self):
        if self.process:
            self.record_status(tr('Annulation demandée…'))
            self.process.requestInterruption()

    def activate_home(self,path):
        """Switch only to a verified installation; preserve existing results."""
        path=Path(path)
        if not (ready(path) and complete(path)):
            raise ValueError(tr('Le dossier ne contient pas tous les référentiels.'))
        self.home=path
        self.settings.setValue(KEY+"home",str(path))
        self.location.setText(str(path))
        self.ready_info=True
        self.refresh_ready()

    def configure(self):
        if self.process or self.settings_dialog:return
        self.settings_dialog=SettingsDialog(self)
        try:
            self.settings_dialog.exec_()
        finally:
            self.settings_dialog.shutdown()
            self.settings_dialog.deleteLater()
            self.settings_dialog=None
        self.maybe_import_example()

    def split_tab(self, label):
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        splitter = QSplitter(Qt.Horizontal)
        lay.addWidget(splitter)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        left = QWidget()
        left_lay = QVBoxLayout(left)
        sc.setWidget(left)
        right = QWidget()
        right_lay = QVBoxLayout(right)
        splitter.addWidget(sc)
        splitter.addWidget(right)
        splitter.setSizes([480, 560])
        self.tabs.addTab(page, label)
        return left_lay, right_lay

    def build_import(self):
        left, right = self.split_tab(tr('Importation des données'))
        self.source = combo([(tr('Données d’exemple — snacks (Bruxelles, 2022)'), "example"),
                             (tr('Fichier CSV'), "csv"), (tr('Fichier Excel (.xlsx)'), "xlsx"),
                             (tr('Couche QGIS'), "layer")])
        left.addWidget(QLabel(tr('Type de données à géocoder')))
        left.addWidget(self.source)
        self.file_box = QWidget()
        fl = QVBoxLayout(self.file_box)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.addWidget(button(tr('Sélectionner un fichier…'), self.choose_files))
        self.file_names = note(tr('Aucun fichier sélectionné.'))
        fl.addWidget(self.file_names)
        self.header = checkbox(tr('Entête (header)'))
        fl.addWidget(self.header)
        self.csv_box = QWidget()
        cf = QFormLayout(self.csv_box)
        self.sep = combo([(x, x) for x in [",", ";", "|", "~"]] + [(tr('Tabulation'), "\t")])
        self.sep.setCurrentIndex(1)
        self.quote = combo([(tr('Pas de guillemets'), ""), (tr('Doubles guillemets'), '"'), (tr('Simples guillemets'), "'")])
        self.encoding = combo([("UTF-8", "UTF-8"), (tr('UTF-8 avec BOM'), "UTF-8-BOM"),
                               ("Windows-1252", "CP1252"), ("ISO-8859-1", "latin1")])
        cf.addRow(tr('Séparateur de champs'), self.sep)
        cf.addRow(tr('Guillemets'), self.quote)
        cf.addRow(tr('Encodage'), self.encoding)
        fl.addWidget(self.csv_box)
        fl.addWidget(note(tr('Pour Excel, seule la première feuille est utilisée.')))
        left.addWidget(self.file_box)
        self.layer_box = QWidget()
        ll = QVBoxLayout(self.layer_box)
        ll.setContentsMargins(0, 0, 0, 0)
        self.layers = QgsMapLayerComboBox()
        self.layers.setFilters(QgsMapLayerProxyModel.VectorLayer)
        self.selected = checkbox(tr('Uniquement les entités sélectionnées'), False)
        ll.addWidget(QLabel(tr('Couche à géocoder')))
        ll.addWidget(self.layers)
        ll.addWidget(self.selected)
        ll.addWidget(note(tr("Les attributs sont importés ; la géométrie d'origine n'est pas utilisée.")))
        left.addWidget(self.layer_box)
        left.addWidget(button(tr('Importer les données'), self.import_data))
        left.addStretch()
        right.addWidget(QLabel(tr('<b>Aperçu des données à géocoder</b>')))
        self.count = note(tr('Aucune donnée importée'))
        right.addWidget(self.count)
        self.import_instruction = note(tr('Vérifiez la bonne importation des données et identifiez les champs à utiliser pour le géocodage'))
        self.import_instruction.hide()
        right.addWidget(self.import_instruction)
        self.preview = table()
        right.addWidget(self.preview, 1)
        self.source.currentIndexChanged.connect(self.update_source)

    def update_source(self, *_):
        src = self.source.currentData()
        self.file_box.setVisible(src in ("csv","xlsx"))
        self.csv_box.setVisible(src == "csv")
        self.layer_box.setVisible(src == "layer")
        self.files = [str(HERE/"examples"/"snacks.csv")] if src=="example" else []
        self.file_names.setText(tr('Données d’exemple — snacks (484 adresses)') if src=="example" else tr('Aucun fichier sélectionné.'))
        self.invalidate_import()
        if src=="example":
            self.count.setText(tr('Données d’exemple — snacks (484 adresses)'))

    def invalidate_import(self):
        self.loaded=False
        self.loaded_example=False
        self.go.setEnabled(False)
        for t in (self.preview, self.geocode_preview):
            t.clear()
            t.setRowCount(0)
            t.setColumnCount(0)
        self.geocode_preview_count.setText(tr('Aucune donnée importée'))
        for w in self.fields.values():
            w.clear()
            w.addItem(tr('— Non renseigné —'), "")
        self.clear_summary()
        self.import_instruction.hide()
        self.count.setText(tr('Aucune donnée importée'))
        self.geocode_source.hide()

    def build_geocode(self):
        left, right = self.split_tab(tr('Géocodage'))
        left.addWidget(QLabel(tr('<b>Champs adresse</b>')))
        self.geocode_source=note(tr('Données d’exemple — snacks (Bruxelles, 2022)'))
        self.geocode_source.hide()
        left.addWidget(self.geocode_source)
        left.addWidget(note(tr('Sélectionnez les champs contenant les adresses.')))
        self.fields = {}
        forms = QHBoxLayout()
        for subset in (FIELD_LABELS[:3], FIELD_LABELS[3:]):
            cont = QWidget()
            form = QVBoxLayout(cont)
            form.setContentsMargins(0, 0, 0, 0)
            for key, label in subset:
                form.addWidget(QLabel(tr(label)))
                self.fields[key] = combo([(tr('— Non renseigné —'), "")])
                form.addWidget(self.fields[key])
            forms.addWidget(cont, 1)
        left.addLayout(forms)
        left.addWidget(note(tr('Toutes les options ne doivent pas être remplies. Préférez les champs séparés. Une même information ne peut pas figurer dans plusieurs champs.')))
        self.go = button(tr('Lancer le géocodage'), self.geocode)
        self.go.setMinimumHeight(40)
        self.go.setStyleSheet("QPushButton { font-weight: bold; font-size: 15px; }")
        self.go.setEnabled(False)
        left.addWidget(self.go)
        self.adv_toggle = QToolButton()
        self.adv_toggle.setText(tr('Options avancées'))
        self.adv_toggle.setCheckable(True)
        self.adv_toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.adv_toggle.setArrowType(Qt.RightArrow)
        left.addWidget(self.adv_toggle)
        self.advanced = QGroupBox()
        adv = QVBoxLayout(self.advanced)
        self.method = combo([(x + (tr(' (par défaut)') if x=="lcs" else ""), x)
                             for x in ["lcs","osa","lv","dl","hamming","qgram","cosine","jaccard","jw","soundex"]])
        adv.addWidget(QLabel(tr('Méthode pour la jointure inexacte')))
        adv.addWidget(self.method)
        self.method.setToolTip(tr('Soundex : la distance maximale est fixée à 0,5.'))
        def number(label, default, maximum, decimal=False):
            adv.addWidget(note(label))
            w = QDoubleSpinBox() if decimal else QSpinBox()
            if decimal:w.setDecimals(4)
            w.setRange(0, maximum)
            w.setValue(default)
            adv.addWidget(w)
            return w
        self.err = number(tr("Nombre maximal d'erreurs (conseillé : 2–4)"), GEOCODE_DEFAULTS["error_max"], 1000, True)
        self.adj = checkbox(tr('Élargir aux communes adjacentes'),GEOCODE_DEFAULTS["elargissement_com_adj"])
        adv.addWidget(self.adj)
        self.err_adj = number(tr("Nombre maximal d'erreurs lors de l'élargissement (conseillé : 2)"), GEOCODE_DEFAULTS["error_max_adj"], 1000, True)
        self.adj.toggled.connect(self.err_adj.setEnabled)
        self.approx = number(tr('Approximation du numéro (numéros voisins)'), GEOCODE_DEFAULTS["approx_num_max"], 1000000, True)
        self.mid = checkbox(tr('Prendre le numéro médian de la rue'),GEOCODE_DEFAULTS["mid_street"])
        self.regex = checkbox(tr('Correction orthographique des adresses'),GEOCODE_DEFAULTS["corrections_REGEX"])
        self.special = checkbox(tr('Ignorer les accents, cédilles, etc.'),GEOCODE_DEFAULTS["special_char_insensitive"])
        self.anonymous = checkbox(tr('Centroïde du secteur (anonymisation)'), GEOCODE_DEFAULTS["anonymous"])
        self.anonymous.setToolTip(tr('Les champs de rue et numéro sélectionnés sont retirés. Vérifiez les autres attributs avant diffusion.'))
        for w in [self.mid, self.regex, self.special, self.anonymous]:
            adv.addWidget(w)
        adv.addWidget(QLabel(tr('Langues des adresses')))
        langs = QHBoxLayout()
        self.languages = {}
        for lan in ["FR", "NL", "DE"]:
            self.languages[lan] = checkbox(lan,lan in GEOCODE_DEFAULTS["lang_encoded"])
            langs.addWidget(self.languages[lan])
        langs.addStretch()
        adv.addLayout(langs)
        self.reset_btn=button(tr('Rétablir les paramètres par défaut'),self.reset_advanced_options)
        adv.addWidget(self.reset_btn)
        self.reset_advanced_options()
        left.addWidget(self.advanced)
        self.advanced.hide()
        self.adv_toggle.toggled.connect(self.advanced.setVisible)
        self.adv_toggle.toggled.connect(lambda b: self.adv_toggle.setArrowType(Qt.DownArrow if b else Qt.RightArrow))
        left.addStretch()
        # Keep the source preview next to the address field selectors.
        # The result tab opens automatically only after a successful run.
        self.geocode_views = QTabWidget()
        right.addWidget(self.geocode_views, 1)
        self.geocode_preview_page = QWidget()
        preview_layout = QVBoxLayout(self.geocode_preview_page)
        self.geocode_preview_count = note(tr('Aucune donnée importée'))
        preview_layout.addWidget(self.geocode_preview_count)
        self.geocode_preview = table()
        preview_layout.addWidget(self.geocode_preview, 1)
        self.geocode_views.addTab(self.geocode_preview_page, tr('Aperçu des données'))

        self.summary_page = QWidget()
        summary_layout = QVBoxLayout(self.summary_page)
        self.summary_index = self.geocode_views.addTab(self.summary_page, tr('Synthèse du géocodage'))
        self.geocode_views.setTabEnabled(self.summary_index, False)
        self.summary_rate = note("")
        self.summary_rate.hide()
        summary_layout.addWidget(self.summary_rate)
        self.summary_duration = note("")
        self.summary_duration.hide()
        summary_layout.addWidget(self.summary_duration)
        self.summary_compact = table()
        self.summary_compact.verticalHeader().hide()
        summary_layout.addWidget(self.summary_compact, 1)
        self.summary = table()
        self.summary.verticalHeader().hide()
        self.summary.hide()
        summary_layout.addWidget(self.summary, 1)
        self.summary_detail = checkbox(tr('Afficher le tableau détaillé'), False)
        self.summary_detail.hide()
        self.summary_detail.toggled.connect(self.toggle_summary_detail)
        summary_layout.addWidget(self.summary_detail)
        summary_layout.addWidget(note(tr('Les points et la table complète seront ajoutés au projet QGIS. Les fichiers de résultat sont stockés localement. Enregistrez ou exportez vos couches avec QGIS.')))

    def toggle_summary_detail(self, detailed):
        self.summary_compact.setVisible(not detailed)
        self.summary.setVisible(detailed)

    def clear_summary(self):
        for t in (self.summary, self.summary_compact):
            t.clear()
            t.setRowCount(0)
            t.setColumnCount(0)
        self.summary_detail.setChecked(False)
        self.summary_detail.hide()
        self.summary_rate.clear()
        self.summary_rate.hide()
        self.summary_duration.clear()
        self.summary_duration.hide()
        self.geocode_views.setCurrentWidget(self.geocode_preview_page)
        self.geocode_views.setTabEnabled(self.summary_index, False)

    def show_summary(self):
        path = self.work/"summary.csv"
        fill_table(self.summary,path,summary=True)
        fill_table(self.summary_compact,path,CONSOLE_SUMMARY_COLUMNS,omit_original=True,summary=True)
        with path.open(newline="",encoding="utf-8-sig") as f:
            total = next(r for r in csv.DictReader(f) if r["Region"] == "Total")
        rate = display_decimal(total["Geocode(%tot)"])
        self.summary_rate.setText(tr('<b>Taux de réussite du géocodage : {0} %</b>').format(rate))
        self.summary_rate.show()
        self.summary_detail.setChecked(False)
        self.toggle_summary_detail(False)
        self.summary_detail.show()
        self.geocode_views.setTabEnabled(self.summary_index, True)
        self.geocode_views.setCurrentWidget(self.summary_page)

    def reset_advanced_options(self):
        defaults=GEOCODE_DEFAULTS
        self.method.setCurrentIndex(self.method.findData(defaults["method_stringdist"]))
        self.err.setValue(defaults["error_max"])
        self.adj.setChecked(defaults["elargissement_com_adj"])
        self.err_adj.setValue(defaults["error_max_adj"])
        self.err_adj.setEnabled(defaults["elargissement_com_adj"])
        self.approx.setValue(defaults["approx_num_max"])
        self.mid.setChecked(defaults["mid_street"])
        self.regex.setChecked(defaults["corrections_REGEX"])
        self.special.setChecked(defaults["special_char_insensitive"])
        self.anonymous.setChecked(defaults["anonymous"])
        for lang,w in self.languages.items():w.setChecked(lang in defaults["lang_encoded"])

    def open_references(self):
        if self.process:
            return self.warn(tr('Terminez d’abord le traitement en cours.'))
        if not (ready(self.home) and complete(self.home)):
            return self.warn(tr('Terminez d’abord l’installation des référentiels.'))
        if self.reference_dialog is not None:
            self.reference_dialog.raise_()
            return
        # A separate window, accessible directly from the QGIS extension menu.
        # Window modality prevents concurrent updates to the same data folder.
        self.reference_dialog=ReferenceDialog(self.iface,self.home,self.reference_log,self.log.appendPlainText)
        try:
            self.reference_dialog.exec_()
        finally:
            self.reference_dialog.shutdown()
            self.reference_log=self.reference_dialog.log.toPlainText()
            self.reference_dialog.deleteLater()
            self.reference_dialog=None

    def import_example(self):
        if self.process:return
        self.source.setCurrentIndex(self.source.findData("example"))
        self.import_data()

    def choose_files(self):
        ext = tr('Fichiers Excel (*.xlsx)') if self.source.currentData()=="xlsx" else tr('Fichiers CSV (*.csv *.txt)')
        path, _ = QFileDialog.getOpenFileName(self, tr('Fichier à géocoder'), "", ext)
        if path:
            self.invalidate_import()
            self.files = [path]
            self.file_names.setText(Path(path).name)

    def import_data(self):
        if self.process:return
        src = self.source.currentData()
        cfg = {"type": src, "files": self.files, "header": self.header.isChecked(),
               "sep": self.sep.currentData(), "quote": self.quote.currentData(),
               "encoding": self.encoding.currentData()}
        if src == "example":
            cfg.update(type="csv",files=[str(HERE/"examples"/"snacks.csv")],header=True,sep=";",quote='"',encoding="UTF-8")
        elif src == "layer":
            lyr = self.layers.currentLayer()
            if not lyr or not lyr.isValid():
                return self.warn(tr('Sélectionnez une couche vectorielle ou une table.'))
            if self.selected.isChecked() and lyr.selectedFeatureCount() == 0:
                return self.warn(tr('Aucune entité sélectionnée.'))
            path = self.work / "layer.csv"
            features = lyr.getSelectedFeatures() if self.selected.isChecked() else lyr.getFeatures()
            try:
                with path.open("w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow([fld.name() for fld in lyr.fields()])
                    for feat in features:
                        writer.writerow(["" if QgsVariantUtils.isNull(x) else str(x) for x in feat.attributes()])
            except Exception as e:
                return self.warn(str(e))
            cfg.update(type="csv", files=[str(path)], header=True, sep=",", quote='"', encoding="UTF-8")
        elif len(self.files) != 1:
            return self.warn(tr('Sélectionnez un seul fichier à géocoder.'))
        self.invalidate_import()
        self.pending_example=(src=="example")
        self.count.setText(tr('Importation des données d’exemple…') if self.pending_example else tr('Importation en cours…'))
        self.run("import", cfg)

    def geocode(self):
        if self.process:return
        if not self.loaded:return self.warn(tr('Importez d’abord les données.'))
        fields = {k:w.currentData() for k,w in self.fields.items() if w.currentData()}
        if set(fields) not in VALID or len(set(fields.values())) != len(fields):
            return self.warn(tr('Combinaison de champs invalide. Renseignez une seule fois rue, code postal et, éventuellement, numéro.'))
        langs = [x for x,w in self.languages.items() if w.isChecked()]
        if not langs:
            return self.warn(tr('Sélectionnez au moins une langue.'))
        options = dict(method_stringdist=self.method.currentData(), error_max=self.err.value(),
                       elargissement_com_adj=self.adj.isChecked(), error_max_adj=self.err_adj.value(),
                       approx_num_max=self.approx.value(), mid_street=self.mid.isChecked(),
                       corrections_REGEX=self.regex.isChecked(),
                       special_char_insensitive=self.special.isChecked(), lang_encoded=langs, anonymous=self.anonymous.isChecked())
        root = Path(str(self.settings.value(KEY+"results", str(self.home/"results"))))
        self.pending_output = root / (datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+uuid4().hex[:8])
        self.clear_summary()
        self.run("geocode", {"fields":fields,"options":options,"output":str(self.pending_output)})

    def warn(self, message):
        QMessageBox.warning(self, "PhacochR", message)

    def run(self, op, cfg):
        if self.process:return
        self.op=op
        self.process=Worker(op,self.home,self.work,cfg,self)
        self.process.status.connect(self.record_status)
        self.process.success.connect(self.completed)
        self.process.failure.connect(self.failed)
        self.process.finished.connect(self.worker_finished)
        self.progress.show()
        label={"setup":tr('Installation des référentiels'),"import":tr('Importation des données d’exemple — snacks') if self.pending_example else tr('Importation des données'),"geocode":tr('Géocodage des données d’exemple — snacks') if self.loaded_example else tr('Géocodage')}[op]
        self.record_status(label+"…")
        self.tabs.setEnabled(False)
        self.config_btn.setEnabled(False)
        self.setup_btn.setEnabled(False)
        self.location.setEnabled(False)
        self.location_button.setEnabled(False)
        self.cancel_btn.show()
        if op == "geocode":
            self.geocode_started = perf_counter()
        self.process.start()

    def completed(self):
        try:
            if self.op=="setup":
                self.ready_info=ready(self.home) and complete(self.home)
                if not self.ready_info:raise RuntimeError(tr('Données incomplètes'))
                self.refresh_ready()
            elif self.op=="import":
                fields=fill_table(self.preview,self.work/"preview.csv")
                fill_table(self.geocode_preview,self.work/"preview.csv")
                meta=json.loads((self.work/"input.json").read_text(encoding="utf-8"))
                for w in self.fields.values():
                    w.clear(); w.addItem(tr('— Non renseigné —'), "")
                    for name in fields:w.addItem(name,name)
                self.loaded_example=self.pending_example
                prefix=tr('Données d’exemple — snacks (Bruxelles, 2022) — ') if self.loaded_example else ""
                self.count.setText(tr('{0}{1} observations — aperçu de 50 lignes maximum').format(prefix, meta['n']))
                self.geocode_preview_count.setText(self.count.text())
                self.record_status(tr('{0} observations importées.').format(meta['n']))
                self.geocode_source.setVisible(self.loaded_example)
                if self.loaded_example:
                    for key,name in (("colonne_num","num"),("colonne_rue","rue"),("colonne_code_postal","code_postal")):
                        self.fields[key].setCurrentIndex(self.fields[key].findData(name))
                self.loaded=True;self.go.setEnabled(True);self.tabs.setCurrentIndex(0)
                self.import_instruction.show()
            elif self.op=="geocode":
                self.add_results()
                self.show_summary()
                elapsed = perf_counter() - self.geocode_started
                seconds = display_decimal(f"{elapsed:.1f}")
                duration = tr('Temps total du géocodage : {0} s').format(seconds)
                if elapsed >= 60:
                    minutes, remainder = divmod(round(elapsed), 60)
                    duration += f" ({minutes} min {remainder:02d} s)"
                self.summary_duration.setText(duration)
                self.summary_duration.show()
                self.tabs.setCurrentIndex(1)
                self.record_status(duration)
            if self.op!="setup":self.record_status(tr('Traitement terminé.'))
        except Exception as e:self.failed(str(e))

    def failed(self,error):
        self.record_status(tr('Échec du traitement — voir le journal technique.'))
        self.log.appendPlainText(error);self.log_toggle.setChecked(True);self.log.show()
        if self.op=="import":self.count.setText(tr('Importation échouée.'))
        if self.op=="geocode":self.clear_summary()
        if self.op=="setup":
            self.ready_info=ready(self.home) and complete(self.home)
            self.refresh_ready()
            self.record_status(tr('Installation interrompue ou échouée — relancez pour reprendre.'))

    def worker_finished(self):
        self.process.deleteLater();self.process=None
        self.progress.hide();self.cancel_btn.hide()
        self.tabs.setEnabled(bool(self.ready_info));self.config_btn.setEnabled(True)
        self.setup_btn.setEnabled(True)
        self.location.setEnabled(True);self.location_button.setEnabled(True)
        if self.op=="setup":self.maybe_import_example()

    def add_results(self):
        folder = self.pending_output
        url = QUrl.fromLocalFile(str(folder/"resultats.csv"))
        query = QUrlQuery()
        for k,v in [("type","csv"),("geomType","none"),("detectTypes","no"),("encoding","UTF-8"),("watchFile","no")]:
            query.addQueryItem(k,v)
        url.setQuery(query)
        full = QgsVectorLayer(url.toString(), tr('Résultats complets'), "delimitedtext")
        if not full.isValid():
            raise RuntimeError(tr('Impossible de charger la table : ')+str(folder))
        pointurl=QUrl.fromLocalFile(str(folder/"resultats.csv"))
        q=QUrlQuery()
        for k,v in [("type","csv"),("xField","x_31370"),("yField","y_31370"),("crs","EPSG:31370"),("detectTypes","yes"),("encoding","UTF-8"),("watchFile","no")]:q.addQueryItem(k,v)
        pointurl.setQuery(q)
        points=QgsVectorLayer(pointurl.toString(),tr('Adresses géocodées'),"delimitedtext")
        if not points.isValid():points=None
        elif not points.setSubsetString('"x_31370" IS NOT NULL AND "y_31370" IS NOT NULL'):
            raise RuntimeError(tr('Impossible de filtrer les points géocodés'))
        project = QgsProject.instance()
        group = project.layerTreeRoot().addGroup((tr('PhacochR — Exemple snacks — ') if self.loaded_example else "PhacochR — ")+folder.name)
        for layer in [points, full]:
            if layer:
                project.addMapLayer(layer, False)
                group.addLayer(layer)
        self.log.appendPlainText(tr('Résultats : ')+str(folder))
        if points:
            self.iface.setActiveLayer(points)
            self.iface.zoomToActiveLayer()

    def closeEvent(self, event):
        if self.process is not None:
            self.hide()
            event.ignore()
        else:
            super().closeEvent(event)

    def shutdown(self):
        if self.settings_dialog:
            self.settings_dialog.shutdown()
            self.settings_dialog.done(0)
        if self.reference_dialog:
            self.reference_dialog.shutdown()
            self.reference_dialog.done(0)
        if self.process:
            self.process.blockSignals(True)
            self.process.requestInterruption()
            self.process.wait()
        self.tmp.cleanup()
        self.close()



class SettingsDialog(QDialog):
    """Installation directory and reference maintenance, separate from geocoding."""
    def __init__(self,geocoder):
        super().__init__(geocoder)
        self.geocoder=geocoder
        self.setWindowTitle(tr('PhacochR — Paramètres'))
        self.setWindowIcon(QIcon(str(HERE/"logo.png")))
        self.resize(620,300)
        self.process=None
        self.target=None
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel(tr('Dossier d’installation de PhacochR')))
        row=QHBoxLayout()
        self.folder=QLineEdit(str(geocoder.home))
        self.folder.setPlaceholderText(tr('Chemin absolu du dossier PhacochR'))
        self.browse_btn=button(tr('Parcourir…'),self.choose_folder)
        row.addWidget(self.folder,1)
        row.addWidget(self.browse_btn)
        layout.addLayout(row)
        self.info=note("")
        layout.addWidget(self.info)
        layout.addWidget(note(tr('Un nouveau dossier sera utilisé après vérification ou installation des données. L’ancien dossier et les résultats ne seront ni déplacés ni supprimés.')))
        self.apply_btn=button(tr('Utiliser ce dossier'),self.apply_folder)
        layout.addWidget(self.apply_btn)
        self.update_btn=button(tr('Mettre à jour les référentiels'),self.update_references)
        layout.addWidget(self.update_btn)
        self.status=note("")
        layout.addWidget(self.status)
        self.progress=QProgressBar()
        self.progress.setRange(0,0)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.log_toggle=QToolButton()
        self.log_toggle.setText(tr('Journal technique'))
        self.log_toggle.setCheckable(True)
        self.log_toggle.clicked.connect(lambda b:self.log.setVisible(b))
        layout.addWidget(self.log_toggle)
        self.log=QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(120)
        self.log.hide()
        layout.addWidget(self.log)
        controls=QHBoxLayout()
        self.cancel=button(tr('Annuler le traitement'),self.cancel_loading)
        self.cancel.hide()
        self.close_btn=button(tr('Fermer'),self.close)
        controls.addWidget(self.cancel)
        controls.addStretch()
        controls.addWidget(self.close_btn)
        layout.addLayout(controls)
        self.folder.textChanged.connect(self.refresh)
        self.refresh()

    def path(self):
        return Path(self.folder.text().strip()).expanduser()

    def valid_path(self,p):
        return bool(self.folder.text().strip()) and p.is_absolute() and p!=p.parent and (not p.exists() or p.is_dir())

    def refresh(self):
        p=self.path()
        valid=self.valid_path(p)
        installed=valid and ready(p) and complete(p)
        active=valid and p==self.geocoder.home
        status=tr('Référentiels installés') if installed else tr('Référentiels à installer')
        if active:status+=tr(' — dossier actif')
        if not valid:status=tr('Choisissez un sous-dossier absolu.')
        else:
            try:
                parent=p
                while not parent.exists() and parent!=parent.parent:parent=parent.parent
                status+=tr(' · {0:.0f} Mio libres').format(shutil.disk_usage(parent).free/1024**2)
            except OSError:pass
        self.info.setText(status)
        self.apply_btn.setText(tr('Utiliser ce dossier') if installed else tr('Installer dans ce dossier'))
        self.apply_btn.setEnabled(self.process is None and valid and not (active and installed))
        self.update_btn.setEnabled(self.process is None and installed and active)
        self.update_btn.setToolTip(tr('Actualise les données du dossier actif. Appliquez d’abord un nouveau dossier.'))

    def choose_folder(self):
        selected=QFileDialog.getExistingDirectory(self,tr('Choisir le dossier d’installation'),self.folder.text())
        if selected:self.folder.setText(selected)

    def append_log(self,message):
        self.log.appendPlainText(message)
        self.geocoder.log.appendPlainText(tr('[Paramètres] ')+message)

    def record_status(self,message):
        self.status.setText(message)
        self.append_log(message)

    def apply_folder(self):
        if self.process:return
        p=self.path()
        if not self.valid_path(p):
            self.record_status(tr('Choisissez un dossier absolu valide.'))
            return
        if ready(p) and complete(p):
            self.geocoder.activate_home(p)
            self.record_status(tr('Dossier d’installation modifié : ')+str(p))
            self.refresh()
        else:
            self.start_setup(p,False)

    def update_references(self):
        if self.process:return
        p=self.path()
        if p!=self.geocoder.home or not (ready(p) and complete(p)):return
        if QMessageBox.question(self,tr('Référentiels'),tr('Mettre à jour les référentiels officiels ? Les résultats et les anciennes couches ne seront pas supprimés.'))==QMessageBox.Yes:
            self.start_setup(p,True)

    def start_setup(self,path,force_download):
        if self.process:return
        try:path.mkdir(parents=True,exist_ok=True)
        except OSError as exc:
            self.record_status(tr('Dossier inaccessible : ')+str(exc))
            return
        self.target=path
        self.process=Worker("setup",path,None,{"force_download":force_download},self)
        self.process.status.connect(self.record_status)
        self.process.success.connect(self.completed)
        self.process.failure.connect(self.failed)
        self.process.finished.connect(self.finished_loading)
        self.folder.setEnabled(False)
        self.browse_btn.setEnabled(False)
        self.apply_btn.setEnabled(False)
        self.update_btn.setEnabled(False)
        self.close_btn.setEnabled(False)
        self.cancel.show()
        self.progress.show()
        self.record_status(tr('Mise à jour des référentiels…') if force_download else tr('Installation des référentiels dans le nouveau dossier…'))
        self.process.start()

    def completed(self):
        try:
            self.geocoder.activate_home(self.target)
            self.record_status(tr('Référentiels disponibles hors ligne : ')+str(self.target))
        except Exception as exc:self.failed(str(exc))

    def failed(self,error):
        self.record_status(tr('Installation ou mise à jour interrompue ou échouée.'))
        self.append_log(error)
        self.log_toggle.setChecked(True)
        self.log.show()
        # A failed switch must not change the active path.
        self.geocoder.ready_info=ready(self.geocoder.home) and complete(self.geocoder.home)
        self.geocoder.refresh_ready()

    def finished_loading(self):
        self.process.deleteLater()
        self.process=None
        self.progress.hide()
        self.cancel.hide()
        self.folder.setEnabled(True)
        self.browse_btn.setEnabled(True)
        self.close_btn.setEnabled(True)
        self.refresh()

    def cancel_loading(self):
        if self.process:
            self.record_status(tr('Annulation demandée…'))
            self.process.requestInterruption()

    def reject(self):
        if self.process:self.cancel_loading()
        else:super().reject()

    def closeEvent(self,event):
        if self.process:
            self.cancel_loading()
            event.ignore()
        else:super().closeEvent(event)

    def shutdown(self):
        if self.process:
            self.process.blockSignals(True)
            self.process.requestInterruption()
            self.process.wait()

class ReferenceDialog(QDialog):
    """Dedicated phaco_data window, separate from the geocoder."""
    def __init__(self,iface,home,previous_log="",log_sink=None):
        super().__init__(iface.mainWindow())
        self.setWindowTitle(tr('PhacochR — Data'))
        self.setWindowIcon(QIcon(str(HERE/"logo.png")))
        self.resize(690,620)
        self.home=Path(home)
        self.log_sink=log_sink
        self.process=None
        layout=QVBoxLayout(self)
        layout.addWidget(note(tr('Référentiels — 23 couches spatiales et 4 tables de données.')))
        self.refs_list=QListWidget()
        self.refs_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        for key,(label,_,_,_) in CATALOG.items():
            item=QListWidgetItem(catalog_label(key))
            item.setData(Qt.UserRole,key)
            self.refs_list.addItem(item)
        self.refs_list.itemSelectionChanged.connect(self.refresh)
        layout.addWidget(self.refs_list,1)
        layout.addWidget(note(tr('Le premier chargement convertit uniquement les jeux sélectionnés en GeoPackage local. Les chargements suivants réutilisent ces fichiers, sans téléchargement.')))
        self.refs_load=button(tr('Charger la sélection dans QGIS'),self.load_references)
        self.refs_load.setMinimumHeight(36)
        layout.addWidget(self.refs_load)
        self.status=note(tr('Sélectionnez les jeux à charger.'))
        layout.addWidget(self.status)
        self.progress=QProgressBar()
        self.progress.setRange(0,0)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.log_toggle=QToolButton()
        self.log_toggle.setText(tr('Journal technique'))
        self.log_toggle.setCheckable(True)
        self.log_toggle.clicked.connect(lambda b:self.log.setVisible(b))
        layout.addWidget(self.log_toggle)
        self.log=QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(120)
        self.log.document().setMaximumBlockCount(0)
        self.log.setPlainText(previous_log)
        self.log.hide()
        layout.addWidget(self.log)
        row=QHBoxLayout()
        self.cancel=button(tr('Annuler'),self.cancel_loading)
        self.cancel.hide()
        self.close_btn=button(tr('Fermer'),self.close)
        row.addWidget(self.cancel)
        row.addStretch()
        row.addWidget(self.close_btn)
        layout.addLayout(row)
        self.refresh()

    def append_log(self,message):
        self.log.appendPlainText(message)
        if self.log_sink:self.log_sink(tr('[Data] ')+message)

    def record_status(self,message):
        self.status.setText(message)
        self.append_log(message)

    def refresh(self):
        installed=complete(self.home)
        self.refs_load.setEnabled(installed and bool(self.refs_list.selectedItems()) and self.process is None)
        for i in range(self.refs_list.count()):
            item=self.refs_list.item(i)
            key=item.data(Qt.UserRole)
            cached=installed and is_cached(self.home,key)
            state=tr('GeoPackage déjà disponible') if cached else tr('GeoPackage créé au premier chargement')
            item.setToolTip(f'phaco_data("{key}") — {state}')

    def load_references(self):
        if self.process:return
        datasets=[item.data(Qt.UserRole) for item in self.refs_list.selectedItems()]
        if not datasets:return
        if not complete(self.home):
            QMessageBox.warning(self,"PhacochR",tr('Terminez d’abord l’installation des référentiels.'))
            return
        if 'adresses' in datasets and not is_cached(self.home,'adresses'):
            if QMessageBox.question(self,tr('Adresses BeST'),tr('Le premier chargement de la table nationale crée un GeoPackage d’environ 218 Mio. Continuer ?'))!=QMessageBox.Yes:return
        self.process=Worker("reference",self.home,None,{"datasets":datasets},self)
        self.process.status.connect(self.record_status)
        self.process.success.connect(self.completed)
        self.process.failure.connect(self.failed)
        self.process.finished.connect(self.finished_loading)
        self.record_status(tr('Chargement…'))
        self.progress.show()
        self.cancel.show()
        self.close_btn.setEnabled(False)
        self.refs_list.setEnabled(False)
        self.refs_load.setEnabled(False)
        self.process.start()

    def completed(self):
        try:
            layers=[]
            for key,path in self.process.layer_paths:
                layer=QgsVectorLayer(path+"|layername="+key,catalog_label(key),"ogr")
                if not layer.isValid():raise RuntimeError(tr('Couche illisible : ')+key)
                layers.append(layer)
            project=QgsProject.instance()
            group=project.layerTreeRoot().findGroup(tr('Référentiels PhacochR'))
            if group is None:group=project.layerTreeRoot().addGroup(tr('Référentiels PhacochR'))
            for layer in layers:
                project.addMapLayer(layer,False)
                group.addLayer(layer)
            self.record_status(tr('{0} jeu(x) ajouté(s) au projet QGIS.').format(len(layers)))
        except Exception as exc:self.failed(str(exc))

    def failed(self,error):
        self.record_status(tr('Chargement interrompu ou échoué.'))
        self.append_log(error)
        self.log_toggle.setChecked(True)
        self.log.show()

    def finished_loading(self):
        self.process.deleteLater()
        self.process=None
        self.progress.hide()
        self.cancel.hide()
        self.close_btn.setEnabled(True)
        self.refs_list.setEnabled(True)
        self.refresh()

    def cancel_loading(self):
        if self.process:
            self.record_status(tr('Annulation demandée…'))
            self.process.requestInterruption()

    def reject(self):
        if self.process:self.cancel_loading()
        else:super().reject()

    def closeEvent(self,event):
        if self.process:
            self.cancel_loading()
            event.ignore()
        else:super().closeEvent(event)

    def shutdown(self):
        if self.process:
            self.process.blockSignals(True)
            self.process.requestInterruption()
            self.process.wait()
