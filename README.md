# PhacochR — QGIS plugin

<img src="phacochr_qgis_python/logo.png" alt="PhacochR" width="100">

PhacochR is a geocoder for Belgium available as a QGIS plugin. From an address database, it produces information needed for spatial analysis: X-Y coordinates, statistical sectors and other useful geographical information, including Neighbourhood Monitoring areas in Brussels. It is designed for building-level geocoding.

## Installation

- Download the installable ZIP file from the [Releases page](https://github.com/phacochr/phacochr-qgis/releases), not the automatically generated source archive.
- In QGIS, select **Plugins > Manage and Install Plugins > Install from ZIP**.
- When first launching PhacochR, choose a folder and download the reference data (about 153 MiB).

Requires QGIS 3.40 or later (QGIS 3.x). No additional software installation is required with standard QGIS installations.

## Usage

- Open **PhacochR > Geocode**.
- Import a CSV or XLSX file, QGIS layer or the sample data.
- Check the preview, select the address fields and start geocoding.
- Review the summary. Results are added to the QGIS project as a point layer and a complete table.
- Open **PhacochR > Data** to load any of the 27 reference datasets.

Geocoding and reference data are available offline after the initial download. Input addresses are processed locally. GeoPackages are created only when requested. The settings dialog allows users to change the data folder and update the reference data.

The interface is available in English, French, Dutch and German and follows the QGIS interface language.

## Data

PhacochR is based on the Belgian public BeSt Address database. The plugin
provides access to BeSt Address reference data and various administrative
and statistical boundaries for different reference years, including:
- Statistical sectors, municipalities and regions (Statbel);
- Urban rings, and monitoring neighbourhoods (IBSA);
- Social and health neighbourhoods (Vivalis).

All reference data are available through the
[PhacochR data repository](https://github.com/phacochr/phacochr_data).

A sample dataset containing the addresses of Brussels snack bars (2022),
provided by [hub.brussels](https://analytics.brussels/), is included
for testing the plugin.

## Development

The QGIS plugin is based on the original [PhacochR 1.0.2 package](https://github.com/phacochr/phacochr/).
The Python implementation and QGIS interface were developed with
substantial assistance from ChatGPT. The geocoding workflow follows
the structure of the original R code to facilitate maintenance.

## Code structure

| File | Description |
| --- | --- |
| `__init__.py` | QGIS plugin entry point |
| `metadata.txt` | Plugin metadata |
| `plugin.py` | User interface and QGIS integration |
| `tasks.py` | Data installation, import and background processing |
| `phaco_geocode.py` | Main geocoding algorithm |
| `engine.py` | Compatibility interface |
| `rules.py` | Address formatting and correction functions |
| `rules_data.py` | Address correction rules |
| `stringdist.py` | String distance algorithms |
| `rds.py` | Reader for RDS reference data |
| `spatial.py` | Spatial reference data loading |
| `summary.py` | Geocoding summary statistics |
| `i18n.py`, `i18n/` | Interface translations |
| `examples/` | Sample dataset |

## Validation

The R and Python implementations were compared using 17 datasets containing a total of more than 50 000 observations. All common output fields matched, with identical geocoding success rates, no coordinate differences and no duplicated result rows.


## Documentation

[PhacochR project](https://phacochr.github.io/phacochr/)

## Licence

Code licensed under [GPL-3 or later](LICENSE).

## Authors

Joël Gires (Vivalis), Hugo Perilleux (Université Libre de Bruxelles).
