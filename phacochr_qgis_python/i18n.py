"""Qt translations. The standalone geocoding engine does not require Qt."""
from pathlib import Path

_translator = None
_translate = None
_language = "fr"


def tr(source):
    """Translate a user-facing message; preserve the French source outside QGIS."""
    return _translate("PhacochR", source) if _translate else source


def install_translator(locale=None):
    """Use QGIS's configured interface locale, not the address language options."""
    from qgis.PyQt.QtCore import QCoreApplication, QTranslator
    from qgis.core import QgsApplication

    global _translator, _translate, _language
    remove_translator()
    language = (locale or QgsApplication.locale() or "en").replace("-", "_").split("_")[0].lower()
    _language = language if language in ("fr", "en", "nl", "de") else "en"
    if _language != "fr":
        translator = QTranslator()
        path = Path(__file__).parent / "i18n" / ("phacochr_" + _language + ".qm")
        if translator.load(str(path)) and QCoreApplication.installTranslator(translator):
            _translator = translator
            _translate = QCoreApplication.translate
        else:
            _language = "fr"
    return _language


def remove_translator():
    global _translator, _translate, _language
    if _translator is not None:
        from qgis.PyQt.QtCore import QCoreApplication
        QCoreApplication.removeTranslator(_translator)
    _translator = None
    _translate = None
    _language = "fr"


def display_decimal(value):
    """Localize the decimal separator in displayed statistics only."""
    return str(value) if _language == "en" else str(value).replace(".", ",")
