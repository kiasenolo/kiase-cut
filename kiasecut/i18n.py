"""The interface in other languages.

The text in the code is Traditional Chinese, and is the key a translation is looked up by:
tr("新增效果") gives "Add effect" in English, and the Chinese itself in a language (or for a
text) with no translation. A table of names (soundfx.EFFECTS ...) stays as it is: its text is
translated where it is drawn, tr(spec["title"]). So what a project saves and what the code
compares never change with the language - only wrap text on its way to the screen.

A sentence with something in it is translated whole: tr("頻段 {n}").format(n=3), never put
together from pieces. Where one Chinese word needs two translations, say which is meant:
tr("預設", "preset"); its translation is under "preset|預設".

The translations are dicts (i18n_en.py; the built-in filters' in i18n_en_filters.py, the
nodes' in i18n_en_nodes.py, the main window's in i18n_en_main.py
its panels' in i18n_en_panels.py, the other windows', the main window's menus and messages,
the undo steps' names and the errors in i18n_en_windows.py, and the offline wiki's and the nodes'
descriptions in i18n_en_help.py; the wiki's long pages are not looked up by their text but are
modules of their own, wikidata_en.py and its guides, and filters/FORMAT.en.md). tools/i18n_check.py says what is
missing; a text that reaches tr() through a variable is marked N_("...") where it is written,
so the tool finds it (a table of names is listed in the tool instead). The language is chosen in 設定 and holds from the next start."""

SOURCE = "zh_TW"
LANGUAGES = {SOURCE: "繁體中文", "en": "English"}       # (each by its own name)

_language = SOURCE
_catalog = {}


def catalog(code):
    """The translations of a language: {text (or "context|text"): translation}."""
    if code == "en":
        from . import i18n_en, i18n_en_filters, i18n_en_help, i18n_en_main, i18n_en_nodes, i18n_en_panels, i18n_en_windows
        return {**i18n_en_help.TEXTS, **i18n_en_windows.TEXTS, **i18n_en_panels.TEXTS, **i18n_en_main.TEXTS, **i18n_en_nodes.TEXTS, **i18n_en_filters.TEXTS, **i18n_en.TEXTS}
    return {}


def set_language(code):
    """Translate into code from now on; one there is no such language of: the source."""
    global _language, _catalog
    _language = code if code in LANGUAGES else SOURCE
    _catalog = catalog(_language)


def language():
    return _language


def N_(text):
    """text as it is: marked as one that tr() translates later."""
    return text


def known(text, context):
    """Whether the language has a translation of text for this very context."""
    return f"{context}|{text}" in _catalog


_english = None


def english(text):
    """text (Chinese, as the code writes it) in English whatever the interface's language - for a search in the Chinese interface to
    find a name by its English too. Tried as a filter's name, as it is, then as a node's or a filter's word; the parts of a menu path ("色彩 ▸ 調整") one
    by one. A text with no translation comes back as it is."""
    global _english
    if _english is None:
        _english = catalog("en")
    if " ▸ " in text:
        return " ▸ ".join(english(part) for part in text.split(" ▸ "))
    for key in (f"fxname|{text}", text, f"nodes|{text}", f"node|{text}", f"filter|{text}"):
        if key in _english:
            return _english[key]
    return text


def tr(text, context=None):
    if context is not None:
        found = _catalog.get(f"{context}|{text}")
        if found is not None:
            return found
    return _catalog.get(text, text)
