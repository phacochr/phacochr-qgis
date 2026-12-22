# PhacochR — 1.0

PhacochR est un géocodeur pour la Belgique sous forme d’extension QGIS.
À partir d’une base de données d’adresses, il produit les informations
nécessaires à l’analyse spatiale : les coordonnées X-Y, ainsi que d’autres
informations utiles comme le secteur statistique ou le quartier du Monitoring
des quartiers pour Bruxelles. La précision visée est celle du bâtiment.

Auteurs : Joël Gires, Hugo Perilleux. Licence GPL >= 3.
Référence technique : [PhacochR 1.0.2](https://github.com/phacochr/phacochr/tree/24e3bf14ca3825bfbca3edba441de4fd64ece738).

## Langues de l’interface

L’interface, le journal technique, la synthèse et les noms affichés des
27 référentiels sont disponibles en français, anglais, néerlandais et allemand.
L’extension choisit automatiquement la langue configurée dans QGIS au
chargement ; l’anglais est utilisé si cette langue n’est pas prise en charge.
Redémarrez QGIS après avoir changé sa langue. Les langues des adresses
(FR, NL, DE) restent un paramètre indépendant du géocodage.

Les noms de champs, identifiants, fichiers de résultats, valeurs du géocodage
et référentiels restent inchangés. Les messages provenant du système
d’exploitation ou d’autres bibliothèques peuvent conserver leur langue
d’origine. Les traductions sont intégrées, sans téléchargement supplémentaire.

Validation : QGIS 3.40.6/Linux, interface hors écran, importation et géocodage
des 484 snacks dans les quatre langues, 27 libellés de référentiels,
paramètres et journal. Les CSV des résultats et de la synthèse sont
identiques octet pour octet entre les langues ; les 46 champs communs
des résultats concordent avec la référence R archivée (tolérance numérique
absolue de 1e-10). Cette version n’a pas encore été testée sur Windows/macOS.

### Maintenance des traductions

Dans le dépôt source, les fichiers Qt Linguist `i18n/phacochr_{en,nl,de}.ts` contiennent les
traductions des messages français. Après modification, régénérez les fichiers
`.qm` intégrés à l’extension avec Qt Linguist ou avec `lrelease`, par exemple :

```sh
lrelease i18n/phacochr_nl.ts -qm i18n/phacochr_nl.qm
```

Le moteur autonome (sans QGIS) continue à fournir les messages français.
Les fichiers `.qm` sont des ressources de traduction Qt, pas des exécutables.
Aucune dépendance supplémentaire n’est requise pour l’utilisateur.

## Compatibilité Python et validation LCS

Pour la compatibilité avec les versions Python antérieures à 3.10 :
le calcul LCS utilise le comptage des bits natif lorsqu'il est disponible,
sinon un comptage équivalent via la représentation binaire. Les distances,
les règles de géocodage et les référentiels sont inchangés.

Validation Linux : avec la branche de compatibilité forcée, les 511 distances
LCS du corpus de référence R concordent ; les 484 snacks et les 42 champs
communs (20 328 valeurs) concordent avec les résultats R archivés.
Les résultats des deux branches Python sont également identiques.
La correction a ensuite été testée avec succès sur Mac par un auteur du projet.

## English overview

PhacochR is a geocoder for Belgium available as a QGIS plugin. From an address database, it produces information needed for spatial analysis: X-Y coordinates as well as other useful information, such as statistical sectors and Neighbourhood Monitoring areas in Brussels. It is designed for building-level geocoding. Reference data must be downloaded once; geocoding then runs offline.

It supports CSV, XLSX and QGIS vector layer attributes, fuzzy matching, and
27 reference datasets. The interface is available in French, English, Dutch
and German. It follows the QGIS interface language, with English as the
fallback. Change the QGIS language and restart QGIS to switch languages.
The address language settings and all result column names and values are
independent of the interface language.

Requirements: QGIS 3.40–3.x with its Python environment, NumPy and GDAL/OGR
Python bindings (normally shipped with QGIS). No separate R, Conda, Docker or
pip installation is required. Internet access is required only to install or
refresh the public reference data. Your input addresses and geocoding results
remain local. The initial reference data occupy about 153 MiB; only requested
reference layers are converted to cached GeoPackages. Allow around 300 MiB
free for the first download and extraction and additional space for the
requested layers and results. Tested on QGIS 3.40.6 on Linux. The preceding
release was tested by a project author on macOS and Windows; the new
multilingual release has not yet been tested on those systems. QGIS 4
support has not been verified. This is an experimental release.

Install from ZIP in QGIS, open PhacochR, choose a writable data directory and
click **Installer / préparer PhacochR**. The official **Données d’exemple — snacks**
example is selected and its preview imported automatically on first opening once
reference data are installed. Check the preview and the preselected address fields
`num`, `rue`, `code_postal` in the **Géocodage** tab. Geocoding remains manual.
The CSV is exported directly from the original PhacochR R example `snacks.rda`
(Brussels snack restaurants, 2022; source: https://analytics.brussels).
To add boundary layers, open the separate **Data** window
from the PhacochR > Data menu in QGIS, select datasets and click
**Charger la sélection dans QGIS**. The first conversion runs in the background.

## Installation

QGIS 3.40 à 3.x : Extensions > Installer/Gérer les extensions > Installer depuis un ZIP.
Activer « PhacochR » (extension expérimentale). Choisir un dossier dédié et cliquer
sur Installer / préparer PhacochR. Le téléchargement est effectué avec urllib,
sans R, sans Conda, sans Docker, sans pip. Le plugin utilise Python, NumPy et
GDAL fournis par QGIS. Pour une installation déjà existante, choisir le dossier
qui contient directement BeST/ et STATBEL/ pour réutiliser les fichiers.

Sources des référentiels (URLs publiques utilisées par phaco_setup_data) :
- https://raw.githubusercontent.com/phacochr/phacochr_data/main/data_phacochr/phacochr_data_autre.zip
- https://raw.githubusercontent.com/phacochr/phacochr_data/main/data_phacochr/phacochr_data_statbel_secteurs.zip

Installation complète vérifiée le 19 décembre 2026 : 78 fichiers, 159 719 515
octets (152,32 Mio de contenu ; environ 153 Mio occupés sur disque).
Les deux archives sont supprimées après extraction. Tous leurs fichiers
sont conservés ; la comparaison SHA-256 avec une installation R des mêmes
archives est identique pour les 78 fichiers. Prévoir environ 300 Mio libres pour le téléchargement et l’extraction, puis de la place supplémentaire selon les couches sélectionnées et les résultats.
Le géocodage et le chargement des jeux de phaco_data() sont ensuite hors ligne.
« Mettre à jour les référentiels » récupère les archives publiques ; ce n'est
pas la reconstruction des données brutes par phaco_best_data_update.
Si vous utilisez une version antérieure, conservez le même dossier de données.
Si les archives sont intégralement installées, aucun téléchargement ni conversion
n’est nécessaire à la mise à jour. Les GeoPackages existants sont réutilisés ;
aucun fichier utilisé par un projet QGIS n’est supprimé automatiquement.
Si vous aviez une ancienne installation réduite, cliquez sur
« Installer / préparer PhacochR » pour compléter les données.

## Paramètres

Dans la fenêtre Géocode, la roue dentée ouvre une fenêtre indépendante.
Sélectionner un dossier d’installation : si les référentiels complets sont
déjà présents, cliquer sur « Utiliser ce dossier » ; sinon, cliquer sur
« Installer dans ce dossier ». Le nouveau dossier est activé seulement après
validation. L’ancien dossier, ses données et ses résultats sont conservés.
Les fichiers ne sont pas déplacés automatiquement.

« Mettre à jour les référentiels » télécharge les archives dans le dossier
actif. La progression, l’annulation et le journal technique sont accessibles
dans la fenêtre de paramètres.

Dans l’onglet Géocodage, les options avancées disposent du bouton
« Rétablir les paramètres par défaut ». Il restaure toutes les options
avancées sans modifier les données importées ni les champs d’adresse choisis.

Validation des paramètres sous QGIS 3.40.6/Linux : restauration des options, ouverture
des paramètres, installation dans un nouveau dossier, mise à jour,
échec d'installation sans changement de dossier actif, réutilisation d'un
dossier existant et géocodage des 484 lignes de snacks. Les téléchargements
de ce test sont simulés avec les archives locales officielles ; pas de
test du téléchargement Internet lors de cette validation.

## Charger les référentiels dans QGIS

Ouvrir la fenêtre indépendante « Data » (menu PhacochR > Data), sélectionner une ou plusieurs entrées
(Ctrl+clic), puis cliquer sur « Charger la sélection dans QGIS ».
Les couches sont ajoutées au groupe « Référentiels PhacochR ».

Le catalogue reprend les jeux de données de phaco_data() : secteurs et
communes 2011/2024/2025 (Belgique et Bruxelles), quartiers IBSA 2011/2024/2025,
couronnes 2024/2025, quartiers social-santé et bassins Vivalis, provinces,
régions, Belgique, RBC, deux tables de conversion, rues et adresses BeST.

Équivalent Python accessible depuis la console QGIS :

```python
from phacochr_qgis_python import phaco_data
layer = phaco_data("sec2024", add_to_project=True)
# Le chemin d'installation peut aussi être donné explicitement :
# layer = phaco_data("quartiers2025", path_data="/mnt/data/phacochr")
```

Les alias R sans millésime (sec, sec_bxl, communes, communes_bxl,
quartiers, couronnes) utilisent les versions 2024, comme en R.
Le résultat est une QgsVectorLayer, et non un objet R sf.
Les 27 jeux sont sélectionnables dès que les RDS sont installés.

Les RDS restent intacts. Seuls les jeux demandés sont convertis en GeoPackage
local dans le sous-dossier `qgis_layers`, avec un index spatial pour les
couches. Les conversions de l’interface se font en arrière-plan, peuvent être
interrompues et sont réutilisées lors des chargements suivants. L’appel
Python `phaco_data()` est synchrone. Les projets QGIS peuvent retrouver les
couches après redémarrage. Les champs et leurs types utiles, les coordonnées
et le SCR EPSG:31370 sont conservés ; une clé technique GeoPackage est ajoutée,
et les couches mixtes Polygon/MultiPolygon sont harmonisées en MultiPolygon.
Les tables R non spatiales restent des tables.

### Occupation du disque

| Fichier ou jeu | Taille approximative mesurée |
| --- | ---: |
| Référentiels RDS et fichiers complémentaires | 153 Mio |
| Secteurs Belgique 2011 | 61 Mio supplémentaires |
| Secteurs Belgique 2024 | 76 Mio supplémentaires |
| Secteurs Belgique 2025 | 83 Mio supplémentaires |
| Secteurs Bruxelles 2024 | 1,2 Mio supplémentaire |
| Table nationale des adresses BeST | 218 Mio supplémentaires |
| Tous les 27 GeoPackages (uniquement si tous sont chargés) | 517 Mio supplémentaires |

Les anciennes versions des GeoPackages sont conservées lors d’une mise à jour
des sources pour ne pas invalider les projets existants. Ne supprimez pas un
GeoPackage encore référencé par un projet. Les utilisateurs de la version 0.4.0
qui ont déjà préparé les 27 jeux ne récupèrent pas automatiquement cet espace.

### Validation des référentiels (19 décembre 2026)

- Version 0.5.0 : test d'installation neuve sous QGIS 3.40.6/Linux en
  simulant le téléchargement avec deux archives locales des 78 fichiers officiels.
  Vérification SHA-256 de chaque fichier : identique. 159 719 515 octets
  installés, aucun GeoPackage. Deux chargements ciblés (RBC, secteurs
  bruxellois 2024) créent uniquement les deux fichiers attendus ; les
  chargements suivants, alias, redémarrage et actualisation avec les mêmes
  sources les réutilisent. Les 27 jeux et les 6 alias chargent les fichiers
  déjà préparés sans réécriture. Le test d'importation CSV et de géocodage
  2 points / 3 lignes reste concordant. Le réseau n'a pas été retesté en direct.

- Version 0.4.0 : test de migration depuis les 78 fichiers d’origine seuls,
  sans accès au téléchargement ; préparation des 27 jeux, chargement de tous
  dans QGIS sans conversion supplémentaire ni modification des GeoPackages,
  vérification des 6 alias, redémarrage avec les 27 jeux disponibles et
  réutilisation des GeoPackages lors d’une nouvelle préparation.
  Taille mesurée : 541 913 088 octets de GeoPackages (516,81 Mio),
  environ 670 Mio occupés au total sur le disque.

- 78 fichiers d'origine téléchargés, identiques à l'installation R.
- 23 variantes spatiales chargées dans QGIS, mêmes effectifs et empreintes
  SHA-256 des WKB (après promotion Polygon -> MultiPolygon pour les
  couches mixtes) que phaco_data() R 1.0.2.
- 2 378 835 valeurs attributaires spatiales comparées, 0 écart (tolérance
  numérique 1e-13 relative / 1e-9 absolue).
- 4 tables chargées : rues (166 390 lignes), adresses (4 256 472 lignes),
  conversion secteurs (20 781), conversion codes postaux (1 152).
- Test de bout en bout de l'onglet Référentiels, de l'appel phaco_data()
  et du géocodage sur QGIS 3.40.6 sous Linux. Non testé sur Windows/macOS.

## Validation de l’interface

Sous QGIS 3.40.6/Linux : menu PhacochR (Géocode et Data), importation par défaut
des 484 données d’exemple, géocodage de 484 points, changement vers un CSV
personnel, conservation des messages de progression et des journaux à la
fermeture/réouverture des fenêtres. L’installation neuve avec des archives
locales a déclenché l’importation des données d’exemple automatiquement,
sans créer de GeoPackage ; plus de 300 lignes de journal ont été conservées.

## Utilisation

La source par défaut « Données d’exemple — snacks (Bruxelles, 2022) » importe automatiquement
`examples/snacks.csv`, obtenu par export UTF-8 de l’objet `snacks` fourni
dans le package R PhacochR 1.0.2 (484 lignes, quatre colonnes `nom`, `rue`,
`num`, `code_postal`). Source déclarée par le package :
https://analytics.brussels (snacks de Bruxelles, 2022).
Source du fichier : https://github.com/phacochr/phacochr/blob/24e3bf14ca3825bfbca3edba441de4fd64ece738/data/snacks.rda
Le CSV est séparé par des points-virgules, avec guillemets doubles.
Vérifier l’aperçu puis les champs préassociés : numéro = num, rue = rue, code postal = code_postal.
Choisir CSV, Excel ou Couche QGIS pour utiliser ses propres données ; le précédent
aperçu est alors invalidé jusqu’à la nouvelle importation. Le menu PhacochR contient
Géocode (icône de localisation) et Data (icône de dossier). Le logo original
de PhacochR accompagne le nom du sous-menu dans Extensions et Vecteur, ainsi
que le raccourci de la barre d'outils. Les deux icônes sont des SVG
originaux inclus sous la même licence que le plugin. Le journal technique
conserve les messages de progression, les
résultats et les erreurs pendant la session QGIS, y compris si le journal est fermé.
Le journal est uniquement en mémoire et n’est pas enregistré sur disque.

Importer un seul CSV ou un seul XLSX (pilote GDAL, première feuille, option
Entête respectée), ou les attributs d'une couche QGIS. La sélection d’un
autre fichier remplace le précédent ; la concaténation de fichiers est désactivée. Vérifier l'aperçu, sélectionner
les champs dans l'onglet Géocodage et lancer. Les 50 premières lignes
importées sont visibles dans les deux onglets, notamment à droite des champs
d'adresse pendant leur sélection. Après le géocodage, le sous-onglet
« Synthèse du géocodage » s'affiche automatiquement ; il reste possible de
revenir à « Aperçu des données » sans perdre la synthèse.
Les résultats sont enregistrés
en CSV et ajoutés au projet comme table complète et couche de points Lambert
belge 72 (EPSG:31370). La couche de points exclut les lignes sans coordonnées.

À la fin du géocodage, l’onglet Géocodage affiche le taux de réussite total
et le même tableau synthétique à neuf colonnes que la console R (taux de
rues valides, rues détectées, nombres d’approximations, élargissements et
milieux de rue, pourcentages géocodés parmi les adresses valides et parmi
toutes les adresses, par région et au total). Cocher « Afficher le tableau
détaillé » donne accès aux 16 colonnes de `result$summary`.
Le temps total écoulé depuis le lancement jusqu’à l’ajout des résultats au
projet QGIS est affiché et conservé dans le journal de la session ; il est
effacé de la synthèse au lancement d’un nouveau traitement ou à la
modification de la source. Pour un traitement échoué ou annulé, le tableau et la durée
ne sont pas affichés comme un résultat réussi.

Validation des menus : vérification des icônes dans des menus Qt réels avec
l'interface QGIS simulée sous les bibliothèques de QGIS 3.40.6/Linux,
y compris la barre d'outils et le retrait/réactivation des entrées. Le
lancement de l'application QGIS complète dans l'environnement hors écran
n'a pas abouti à cause de l'absence de serveur d'affichage fonctionnel.

Validation de l’aperçu sous QGIS 3.40.6/Linux : aperçu identique dans les deux
onglets (50 lignes des données d'exemple et import de deux adresses),
bascule automatique sur la synthèse, retour à l'aperçu sans perte des
résultats, effacement à la sélection d'une nouvelle source, nouveau
géocodage et simulation d'un échec laissant les données importées visibles.
Le tableau de synthèse reste conforme aux 48 cellules de la référence R des
484 adresses d'exemple (tolérance numérique 1e-12).

Validation de l’import et de la synthèse sous QGIS 3.40.6/Linux : sélection d’un seul fichier,
remplacement et annulation de la sélection, rejet de plusieurs fichiers dans
l’interface et le worker, rafraîchissement du tableau et de la durée,
bascule entre tableau synthétique et détaillé. L’option Entête pour Excel
est appliquée explicitement grâce au pilote XLSX de GDAL.
Les 48 cellules de la synthèse des 484 lignes de snacks correspondent à
la référence R 1.0.2 (tolérance numérique 1e-12).

Le lecteur RDS est un lecteur spécialisé XDR v2/v3 pour les référentiels
actuels, pas un lecteur générique de fichiers R. Toutes les adresses restent
sur la machine ; seules les données de référence sont téléchargées.

## Architecture du moteur de géocodage

### Étapes de géocodage

Le point d’entrée `phaco_geocode.py` reprend la numérotation et le déroulement
de `R/phaco_geocode.R` pour faciliter la comparaison et la maintenance.

| Étapes R | Implémentation Python |
| --- | --- |
| 0. Formatage, code postal, région/arrondissement, numéro | `formatage_des_donnees`, `rules.format_address` |
| I. Corrections regex | `corrections_adresses`, `rules.py`, `rules_data.py` |
| II.1.i Préparation des rues | `preparation_rues` |
| II.1.ii Agrégation rue/code postal, exact, inexact | `jointure_rues`, `fuzzystring_left_join`, `stringdist.py` |
| II.1.iii Élargissement aux communes adjacentes | Fin de `jointure_rues` |
| II.2.i Préparation BeST par arrondissement | `preparation_adresses` |
| II.2.ii Jointure avec les coordonnées | `jointure_adresses` |
| II.2.iii Approximation du numéro | `jointure_adresses`, index numériques triés |
| II.3 Géocodage sans numéro | `geocodage_sans_numero` |
| III.1 Jointure finale / ordre original | `fichier_final` |
| III.2–4 Synthèse, anonymisation, couche spatiale | `summary.py`, `tasks.py`, `plugin.py` |

L’implémentation Python réalise des jointures avec des dictionnaires, numéros
triés et NumPy, sans dplyr. La rue est agrégée par clé normalisée et code
postal avant les trois phases exact/inexact/communes adjacentes. Les fichiers
des arrondissements concernés sont lus une seule fois ; seuls les identifiants
des rues utiles sont conservés. Les numéros exacts sont traités avant les
approximations ; les doublons de numéro/rue sont résolus une fois. Les
attributs d’origine sont relus du CSV à la fin, sans stocker toute la table
d’entrée en RAM. Une ligne de résultat
est conservée par entrée, même si certaines jointures R peuvent dupliquer
des lignes dans des cas rares. Une tâche QGIS s’exécute en arrière-plan avec messages d’étape et
annulation ; le calcul Python n’est pas multiprocessus. Les performances
des distances autres que LCS peuvent être différentes de R/stringdist.

### Mesures et validation (19 décembre 2026)

- Corpus multi-arrondissements (48 lignes exactes, 4 arrondissements
  alternés, même environnement) : ancienne version 40,19 s (2,12 s chargement
  initial + 38,07 s), nouvelle 5,03 s (0,007 s + 5,02 s).
  Les 48 résultats sont identiques, ancienne version : 48 relectures RDS ;
  nouvelle : quatre lectures.
- 10 000 lignes obtenues par répétition du corpus de 609 cas :
  5,21 s (quatre fichiers d’arrondissement, 9 984 points). Ce n’est pas
  un test de 10 000 adresses distinctes, ni une garantie de temps.
- 762/762 lignes concordantes avec les références R antérieures sur
  les 17 champs comparés : 609 cas et 153 lignes de configurations.
- Données officielles `snacks` : 484 lignes, 484 géocodées en R et Python,
  484/484 concordantes sur les 17 champs contrôlés. Python 3,73 s,
  R 1.0.2 (parallel=FALSE) 4,52 s sur cette machine. R a émis un avertissement
  PROJ à la construction de l’objet sf ; la comparaison porte sur les
  données tabulaires et coordonnées numériques.
- QGIS 3.40.6/Linux : test de bout en bout de la fenêtre indépendante des
  référentiels, chargement à la demande et géocodage. Windows/macOS non testés.

Les temps sont des mesures ponctuelles sur les jeux indiqués, pas des
performances garanties sur un autre ordinateur ou un volume inédit.

- Reprise ordonnée des expressions régulières de correction du fichier R,
  incluant leurs conditions, la suppression des communes, l'extraction des
  numéros et codes postaux, les cinq combinaisons de champs et les colonnes
  de diagnostic. Les règles sont dans rules_data.py et rules.py.
- Dix méthodes : lcs, osa, lv, dl, hamming, qgram, cosine, jaccard, jw,
  soundex. Avec soundex, fuzzystring impose max_dist = 0.5 quelle que soit
  la tolérance saisie : PhacochR conserve ce comportement.
- Jointures exactes, approximatives, communes adjacentes, numéros voisins,
  milieux de rue, secteurs, synthèse régionale, anonymisation au centroïde.
- Les longueurs et seuils reproduisent les choix de R, y compris les cas
  d'égalité. En mode anonymisation, les attributs autres que les champs
  d'adresse sélectionnés peuvent encore contenir des informations
  identifiantes ; ne pas considérer cette option comme une garantie de confidentialité.

## Validation du 19 décembre 2026

Référence : PhacochR R 1.0.2, stringdist 0.9.17, fuzzystring 0.0.6.
- 511 couples de chaînes, 10 distances + Jaro-Winkler p=0.1 :
  5 621 comparaisons concordantes à la tolérance numérique 1e-12.
- 70 entrées de nettoyage, deux formats (code postal séparé ou intégré) :
  140 comparaisons des rues corrigées et des diagnostics concordantes.
- 342 lignes bruxelloises et 267 lignes provenant des arrondissements 11,
  62 et 73 : 609/609 lignes concordantes pour tous les champs contrôlés :
  rue corrigée, diagnostics, rue détectée, numéro, code postal, identifiant,
  langue, abréviation, ancien nom, distance, type, numéro approché,
  coordonnées et secteurs 2024/2025.
- 17 configurations à 9 lignes chacune : 153/153 concordantes pour les
  champs contrôlés. Les dix méthodes de distance, cinq combinaisons de
  champs, désactivation des corrections / accents, de l'approximation /
  médian / élargissement et filtrage NL sont représentés.
- Synthèse régionale identique sur le corpus bruxellois de 342 lignes.
- Anonymisation : 9/9 concordances sur coordonnées au centroïde, secteur et indicateur.
- Test QGIS 3.40.6 Linux hors écran : import CSV, aperçu, géocodage et deux
  couches valides (2 points et 3 lignes dans la table).

Ces résultats sont des tests de non-régression et ne démontrent pas
l'équivalence universelle : il reste à tester des cas rares (Unicode ICU
versus re, doublons dans les références, arbitrages et approximation dans
les lots traversant plusieurs arrondissements), des volumes importants,
Excel (GDAL et readxl n'ont pas forcément les mêmes conventions) et les
autres OS (Windows/macOS/Flatpak). Le plugin ajoute quelques colonnes de
diagnostic et conserve un enregistrement par ligne importée. Les autres fonctions de cartographie et le processus de reconstruction
complet de BeST depuis les données brutes (phaco_best_data_update) ne sont pas
inclus dans cette extension. Le package PhacochR 1.0.2 sert de référence pour
les tests de validation.

Sources des méthodes : https://github.com/markvanderloo/stringdist (Mark van
der Loo, GPL-3), https://github.com/PaulESantos/fuzzystring (MIT).
Licence de l’extension : GPL >= 3 (voir LICENSE).
