import pathlib
import re

import pytest
import sphinx.errors
from bs4 import BeautifulSoup
from sphinx.errors import ConfigError

PAGES = ["rst_page_rst_doc", "rst_page_md_doc", "md_page_rst_doc", "md_page_md_doc"]


def only(page, syntax=None):
    overrides = {"exclude_patterns": [f"src/{p}.*" for p in PAGES if p != page]}
    if syntax:
        overrides["lua_ls_docstring_syntax"] = syntax
    return overrides


def combo(syntax, page):
    return pytest.param(
        syntax,
        page,
        marks=pytest.mark.sphinx(
            srcdir=f"docstring-syntax-{page}-{syntax}",
            confoverrides=only(page, syntax),
        ),
        id=f"{page}-{syntax}",
    )


@pytest.mark.sphinx("html", testroot="doc")
def test_docstring_syntax_default(app):
    assert app.env.get_domain("lua").config.docstring_syntax is None


@pytest.mark.sphinx(
    "html",
    testroot="doc",
    confoverrides={
        "lua_ls_docstring_syntax": "md",
        "extensions": ["sphinx_lua_ls", "myst_parser"],
    },
)
def test_docstring_syntax_md(app):
    assert app.env.get_domain("lua").config.docstring_syntax == "md"


@pytest.mark.sphinx(
    "html", testroot="doc", confoverrides={"lua_ls_docstring_syntax": "markdown"}
)
def test_docstring_syntax_unknown_value(make_app, app_params):
    args, kwargs = app_params
    with pytest.raises(
        ConfigError,
        match=r"lua_ls_docstring_syntax should be one of 'rst', 'md', got 'markdown' instead",
    ):
        make_app(*args, **kwargs)


@pytest.mark.sphinx(
    "html", testroot="doc", confoverrides={"lua_ls_docstring_syntax": "md"}
)
def test_docstring_syntax_md_requires_myst(make_app, app_params):
    args, kwargs = app_params
    with pytest.raises(
        ConfigError,
        match=r"install sphinx-lua-ls\[myst\] and add 'myst_parser' to extensions",
    ):
        make_app(*args, **kwargs)


@pytest.mark.sphinx("html", testroot="docstring-syntax")
@pytest.mark.parametrize(
    ("syntax", "page"),
    [
        combo(None, "rst_page_rst_doc"),
        combo(None, "md_page_md_doc"),
        combo("rst", "md_page_rst_doc"),
        combo("md", "rst_page_md_doc"),
    ],
)
def test_docstring_syntax(app, syntax, page, file_regression):
    app.build()
    warnings = app.warning.getvalue()
    assert "WARNING" not in warnings, warnings
    assert "ERROR" not in warnings, warnings

    outdir = pathlib.Path(app.outdir)
    html = BeautifulSoup((outdir / f"src/{page}.html").read_text("utf8"), "html.parser")
    content = html.select_one("div.regression")
    assert content
    file_regression.check(
        content.prettify(),
        basename=f"docstring-syntax-{page}-{syntax}",
        extension=".html",
        encoding="utf8",
    )

    assert content.select_one('a.reference.external[href="https://example.com"]')
    assert content.select_one('a.reference.internal[href="#usage-label"]')
    usage = [
        h
        for h in content.select("h1, h2, h3, h4, h5, h6")
        if h.get_text().startswith("Usage")
    ]
    assert len(usage) == 2
    assert any(h.find_parent("dl", class_="class") for h in usage)
    ids = [tag["id"] for tag in html.select("[id]")]
    assert len(ids) == len(set(ids))
    footnote = content.select_one("a.footnote-reference")
    assert footnote
    assert html.select_one(f'[id="{str(footnote["href"]).removeprefix("#")}"]')
    param = content.select_one("dl.function dd em")
    assert param
    assert param.get_text() == "Emphasised"
    if page.endswith("md_doc"):
        assert content.select_one("div.admonition.note")

    index = BeautifulSoup((outdir / "index.html").read_text("utf8"), "html.parser")
    assert index.select_one(f'a.reference.internal[href="src/{page}.html#usage-label"]')


@pytest.mark.sphinx(
    "html", testroot="docstring-syntax", srcdir="docstring-syntax-switch"
)
def test_docstring_syntax_switch_rebuilds(make_app, app_params):
    args, kwargs = app_params
    page = "rst_page_md_doc"
    make_app(*args, **{**kwargs, "confoverrides": only(page)}).build()
    app = make_app(*args, **{**kwargs, "confoverrides": only(page, "md")})
    app.build()
    html = (pathlib.Path(app.outdir) / f"src/{page}.html").read_text("utf8")
    assert "(usage-label)=" not in html
    assert 'class="admonition note"' in html


@pytest.mark.sphinx(
    "html",
    testroot="docstring-syntax",
    srcdir="docstring-syntax-broken-myst",
    confoverrides=only("rst_page_md_doc", "md"),
)
def test_docstring_syntax_unsupported_myst(app, monkeypatch):
    import myst_parser.parsers.mdit

    def broken(*args, **kwargs):
        raise TypeError("boom")

    monkeypatch.setattr(myst_parser.parsers.mdit, "create_md_parser", broken)
    with pytest.raises(
        sphinx.errors.ExtensionError,
        match=(
            rf"^myst-parser {re.escape(myst_parser.__version__)} is incompatible "
            r"with sphinx-lua-ls: boom; please report this at "
            r"https://github\.com/sphinx-contrib/lua-ls/issues$"
        ),
    ):
        app.build()


@pytest.mark.sphinx(
    "html",
    testroot="docstring-syntax-myst-page",
    confoverrides={"exclude_patterns": ["broken.md"]},
)
def test_myst_page_comments_use_page_settings(app):
    app.build()
    warnings = app.warning.getvalue()
    assert "WARNING" not in warnings, warnings

    outdir = pathlib.Path(app.outdir)
    index = BeautifulSoup((outdir / "index.html").read_text("utf8"), "html.parser")
    assert "Hello World" in index.get_text()
    assert index.select_one('a.reference.external[href="https://example.org"]')
    other = BeautifulSoup((outdir / "other.html").read_text("utf8"), "html.parser")
    assert other.select_one('a.reference.internal[href="index.html#usage-heading"]')


@pytest.mark.sphinx(
    "html",
    testroot="docstring-syntax-myst-page",
    srcdir="docstring-syntax-myst-page-broken",
)
def test_directive_errors_in_myst_comments_propagate(app):
    with pytest.raises(AttributeError, match="directive bug"):
        app.build()
