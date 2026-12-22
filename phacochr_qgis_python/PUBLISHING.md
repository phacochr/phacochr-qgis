# Publication on the QGIS plugin repository

Release candidate: 1.0 (experimental), 22 December 2026.

Official guidance: https://plugins.qgis.org/docs/publish

## Prepared in this candidate

- UTF-8 metadata: name, English description, detailed requirements and restrictions,
  category, tags, version, authors, email, icon, experimental flag.
- Main folder: phacochr_qgis_python; required files: __init__.py, metadata.txt, LICENSE.
- README: installation, local data handling, dependencies, examples, limitations, batch architecture and benchmark,
  copyright and source references.
- French, English, Dutch and German interface via integrated Qt translation catalogs.
- Original PhacochR snacks example (source analytics.brussels; dataset licence/attribution to confirm before submission); no external runtimes, compiled executables, source archives,
  caches, GeoPackages or official reference data in the distributed ZIP.
- GPL-3-or-later code license. Original package authors credited.
- Data are retrieved from the existing public phacochr_data repositories at installation;
  the input data are never passed to a geocoding web service.

## Remaining before submission

- Update the existing public plugin source repository at
  https://github.com/phacochr/phacochr-qgis. Verify the README and issue tracker
  are accessible. Publish the matching source, including the editable Qt translation catalogs (.ts).
- Confirm the maintainer name and contact email (currently the public contact of
  Hugo Perilleux from the R package DESCRIPTION, and original authors credited).
- Verify licenses and attribution requirements of the data and all reused resources
  before redistribution; do not assume the code license applies to the data.
- Retest the multilingual release on Windows and macOS, and test large batches
  and other installations of QGIS 3.x.
  QGIS 4 is not declared supported. Regression tests are not exhaustive.
- Consider replacing urllib with QgsNetworkAccessManager to support the QGIS proxy
  configuration; this release has not changed the existing downloader.
- Check the repository's current rules, run its validation/security scan, and submit
  through https://plugins.qgis.org/ after the above checks.

No new GitHub repository or QGIS submission was created as part of this candidate.
