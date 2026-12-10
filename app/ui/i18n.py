"""Bilingual UI translation support for BizLedger.

The application deliberately keeps business data in its original form. This
module translates only UI-owned strings and can refresh an already-built Qt
widget tree without recreating the database or the application shell.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QComboBox, QLineEdit, QWidget

LANGUAGES = ("en", "rw")
LANGUAGE_LABELS = {"en": "English", "rw": "Kinyarwanda"}

# Keep English as the source language. Unknown strings are intentionally left
# unchanged so new features remain usable while their translations are added.
TRANSLATIONS: dict[str, dict[str, str]] = {
    "rw": {
        "Overview": "Incamake",
        "Dashboard": "Imbonerahamwe",
        "Sales": "Ibyagurishijwe",
        "Expenses": "Ibisohoka",
        "People": "Abantu",
        "Customers": "Abakiriya",
        "Money owed to me": "Ayo bangomba",
        "Suppliers": "Abatanga ibicuruzwa",
        "Money I owe": "Ayo mbabereyemo",
        "Catalogue": "Urutonde rw'ibicuruzwa",
        "Products": "Ibicuruzwa",
        "Insights": "Isesengura",
        "Reports": "Raporo",
        "Settings": "Igenamiterere",
        "Business manager": "Imicungire y'ubucuruzi",
        "SAMPLE DATA": "AMAKURU Y'URUGERO",
        "Search products, customers, sales…": "Shakisha ibicuruzwa, abakiriya, ibyagurishijwe…",
        "Search everything  (Ctrl+K)": "Shakisha byose  (Ctrl+K)",
        "Stock alerts": "Imenyesha ry'ububiko",
        "Products that need attention": "Ibicuruzwa bisaba kwitabwaho",
        "Switch to dark mode": "Hindura ujye ku mwijima",
        "Switch to light mode": "Hindura ujye ku rumuri",
        "Ready": "Byiteguye",
        "Version": "Verisiyo",
        "Offline": "Nta murongo wa interineti",
        "Light mode": "Urumuri",
        "Dark mode": "Umwijima",
        "English": "Icyongereza",
        "Kinyarwanda": "Kinyarwanda",
        "Language": "Ururimi",
        "Choose the language used throughout BizLedger.": "Hitamo ururimi ruzakoreshwa muri BizLedger yose.",
        "Your choice is remembered on this computer.": "Ihitamo ryawe rizibukwa kuri iyi mudasobwa.",
        "Business details, appearance and the safety of your data.": "Amakuru y'ubucuruzi, imigaragarire n'umutekano w'amakuru yawe.",
        "Business details": "Amakuru y'ubucuruzi",
        "Shown on receipts, reports and dashboards.": "Bigaragara ku nyemezabwishyu, raporo n'imbonerahamwe.",
        "Business name": "Izina ry'ubucuruzi",
        "Owner name": "Izina rya nyir'ubucuruzi",
        "Business type": "Ubwoko bw'ubucuruzi",
        "Currency": "Ifaranga",
        "Phone": "Telefoni",
        "Address": "Aderesi",
        "Logo": "Ikirango",
        "No logo": "Nta kirango",
        "Choose logo": "Hitamo ikirango",
        "Remove": "Kuraho",
        "Save business details": "Bika amakuru y'ubucuruzi",
        "Receipts": "Inyemezabwishyu",
        "Choose how printed and PDF receipts look.": "Hitamo uko inyemezabwishyu zacapwe n'iza PDF zigaragara.",
        "Receipt size": "Ingano y'inyemezabwishyu",
        "Footer message": "Ubutumwa bwo hasi",
        "Save receipt settings": "Bika igenamiterere ry'inyemezabwishyu",
        "Appearance": "Imigaragarire",
        "Choose a comfortable look for your workspace.": "Hitamo imigaragarire ikunogeye mu kazi kawe.",
        "Data safety": "Umutekano w'amakuru",
        "Back up regularly. Your database never leaves this computer unless you choose.": "Kora kopi y'amakuru kenshi. Ububiko ntibusohoka kuri iyi mudasobwa utabihisemo.",
        "Create an automatic local backup once a day": "Kora kopi yikora buri munsi kuri iyi mudasobwa",
        "Back up now": "Kora kopi ubu",
        "Restore backup": "Subiza kopi",
        "Open data folder": "Fungura ububiko bw'amakuru",
        "Open backups folder": "Fungura ububiko bwa kopi",
        "Remove sample data": "Kuraho amakuru y'urugero",
        "About BizLedger": "Ibyerekeye BizLedger",
        "Cancel": "Hagarika",
        "Save": "Bika",
        "Close": "Funga",
        "Done": "Byarangiye",
        "Continue": "Komeza",
        "Optional": "Ntibitegetswe",
        "Search": "Shakisha",
        "Add": "Ongeraho",
        "Edit": "Hindura",
        "Delete": "Siba",
        "Print": "Capisha",
        "Export": "Ohereza hanze",
        "Generate report": "Kora raporo",
        "No results found.": "Nta bisubizo bibonetse.",
        "Something went wrong": "Hari ikibazo cyabaye",
        "Good morning": "Mwaramutse",
        "Good afternoon": "Mwiriwe",
        "Good evening": "Mwiriwe",
        "Record sale": "Andika igurisha",
        "Add expense": "Ongeraho ikiguzi",
        "Sales this month": "Ibyagurishijwe muri uku kwezi",
        "Expenses this month": "Ibisohoka muri uku kwezi",
        "Profit this month": "Inyungu muri uku kwezi",
        "Add customer": "Ongeraho umukiriya",
        "Add supplier": "Ongeraho utanga ibicuruzwa",
        "Add product": "Ongeraho igicuruzwa",
        "New purchase": "Ubuguzi bushya",
        "Customer directory and account actions.": "Urutonde rw'abakiriya n'ibikorwa kuri konti zabo.",
        "Products and inventory with stock health indicators.": "Ibicuruzwa n'ububiko hamwe n'ibipimo by'uko bimeze.",
        "Expense tracking with categories, filters and voiding.": "Gukurikirana ibikiguzi ukoresheje ibyiciro, gushungura no gutesha agaciro.",
        "Every sale you have recorded, with balances still to collect.": "Amagurisha yose wanditse, harimo amafaranga agomba kwishyurwa.",
        "Know what you sell, what it costs and how much stock is left.": "Menya ibyo ugurisha, ikiguzi cyabyo n'ibisigaye mu bubiko.",
        "Know exactly where your business money is going.": "Menya neza aho amafaranga y'ubucuruzi bwawe ajya.",
        "Date": "Itariki",
        "Customer": "Umukiriya",
        "Supplier": "Utanga ibicuruzwa",
        "Items": "Ibicuruzwa",
        "Total": "Igiteranyo",
        "Paid": "Byishyuwe",
        "Balance": "Asigaye",
        "Status": "Imiterere",
        "Today": "Uyu munsi",
        "This week": "Iki cyumweru",
        "This month": "Uku kwezi",
        "All": "Byose",
        "Credit": "Ideni",
        "Low stock": "Ububiko buke",
        "Out of stock": "Byashize mu bubiko",
        "In stock": "Biri mu bubiko",
        "No customers yet": "Nta bakiriya barimo",
        "No suppliers yet": "Nta batanga ibicuruzwa barimo",
        "No products yet": "Nta bicuruzwa birimo",
        "No sales yet": "Nta magurisha arimo",
        "No expenses yet": "Nta bisohoka birimo",
        "No customers match": "Nta bakiriya bihuye n'ibyo washakishije",
        "No suppliers match": "Nta batanga ibicuruzwa bihuye n'ibyo washakishije",
        "No products match these filters": "Nta bicuruzwa bihuye n'ibyo washunguyemo",
        "No sales match these filters": "Nta magurisha ahuye n'ibyo washunguyemo",
        "No expenses match these filters": "Nta bisohoka bihuye n'ibyo washunguyemo",
        "Generate": "Kora",
        "Export PDF": "Ohereza PDF",
        "Export Excel": "Ohereza Excel",
        "Open logs folder": "Fungura ububiko bw'amakuru y'ikorwa",
        "Open exports folder": "Fungura ububiko bw'ibyoherejwe",
        "Paid in full": "Byishyuwe byose",
        "Partial payment": "Kwishyura igice",
        "On credit (0)": "Ku ideni (0)",
        "Amount paid": "Ayishyuwe",
        "Record payment": "Andika ubwishyu",
        "Complete sale": "Emeza igurisha",
        "Net margin": "Inyungu ku ijana",
        "Open reports": "Fungura raporo",
        "Click a sale to view details or record payment": "Kanda ku igurisha urebe ibirambuye cyangwa wandike ubwishyu",
    }
}


class LanguageManager(QObject):
    """Owns the current language and refreshes UI strings safely."""

    language_changed = Signal(str)

    def __init__(self, language: str = "en", parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._language = language if language in LANGUAGES else "en"

    @property
    def language(self) -> str:
        return self._language

    def set_language(self, language: str) -> None:
        language = language if language in LANGUAGES else "en"
        if language == self._language:
            return
        self._language = language
        self.language_changed.emit(language)

    def text(self, source: str) -> str:
        return TRANSLATIONS.get(self._language, {}).get(source, source)

    def apply(self, root: QWidget) -> None:
        """Translate matching widget-owned strings, preserving source text."""
        for widget in [root, *root.findChildren(QWidget)]:
            self._apply_widget(widget)

    def _apply_widget(self, widget: QWidget) -> None:
        if isinstance(widget, QComboBox):
            for index in range(widget.count()):
                source = widget.itemData(index, QtUserRole.SOURCE_ROLE)
                if source is None:
                    source = widget.itemText(index)
                    widget.setItemData(index, source, QtUserRole.SOURCE_ROLE)
                widget.setItemText(index, self.text(str(source)))
            return
        if isinstance(widget, QLineEdit):
            source = widget.property("i18n_placeholder")
            if source is None:
                source = widget.placeholderText()
                widget.setProperty("i18n_placeholder", source)
            if source:
                widget.setPlaceholderText(self.text(str(source)))
        for getter, setter, prop in (
            ("text", "setText", "i18n_text"),
            ("toolTip", "setToolTip", "i18n_tooltip"),
            ("windowTitle", "setWindowTitle", "i18n_title"),
            ("placeholderText", "setPlaceholderText", "i18n_placeholder"),
        ):
            if not hasattr(widget, getter) or not hasattr(widget, setter):
                continue
            source = widget.property(prop)
            if source is None:
                try:
                    source = getattr(widget, getter)()
                except TypeError:
                    continue
                widget.setProperty(prop, source)
            if source:
                getattr(widget, setter)(self.text(str(source)))


class _QtUserRole:
    SOURCE_ROLE = 0x0100 + 31


QtUserRole = _QtUserRole()
