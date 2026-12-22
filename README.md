# PhacochR — QGIS 1.0

<img src="phacochr_qgis_python/logo.png" alt="PhacochR" width="100">

PhacochR is a geocoder for Belgium available as a QGIS plugin. From an
address database, it produces information needed for spatial analysis:
X-Y coordinates as well as other useful information, such as statistical
sectors and Neighbourhood Monitoring areas in Brussels. It is designed
for building-level geocoding.

PhacochR est un géocodeur pour la Belgique sous forme d’extension QGIS.
Il produit, à partir d'une base d'adresses, les coordonnées X-Y et des
informations utiles à l’analyse spatiale, notamment le secteur statistique
et le quartier du Monitoring des quartiers pour Bruxelles. La précision
visée est celle du bâtiment.

## Installation

- QGIS 3.40–3.x ; NumPy et GDAL/OGR fournis par QGIS.
- Dans QGIS : Extensions > Installer/Gérer les extensions > Installer depuis un ZIP.
- Utiliser l'archive de distribution contenant le dossier `phacochr_qgis_python/`
  (et non l'archive des sources du dépôt).
- Au premier démarrage, choisir le dossier d’installation des référentiels
  (environ 153 Mio). Après ce téléchargement, le géocodage est accessible
  hors ligne ; les adresses restent sur l'ordinateur.

L’extension est disponible en français, anglais, néerlandais et allemand.
La langue est sélectionnée automatiquement selon la langue de QGIS (anglais
par défaut si la langue n’est pas prise en charge).
Version 1.0 expérimentale testée sur QGIS 3.40.6/Linux ; la version
précédente a été testée sur Windows et macOS.

## Documentation

[Utilisation, référentiels, architecture, tests et limites](phacochr_qgis_python/README.md)

## Auteurs et licence

Joël Gires, Hugo Perilleux. Code sous [GPL-3 ou ultérieure](LICENSE).

Projet PhacochR : https://github.com/phacochr/phacochr

Sources des référentiels : https://github.com/phacochr/phacochr_data

Données d'exemple snacks : analytics.brussels (2022), distribuées à l'origine
avec le package PhacochR. Les licences et attributions des données doivent
être considérées séparément de la licence du code.
