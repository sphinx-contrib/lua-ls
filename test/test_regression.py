import pathlib
import sys

import pytest
from bs4 import BeautifulSoup
from sphinx import addnodes


@pytest.mark.sphinx("html", testroot="doc")
@pytest.mark.test_params(shared_result="test_regression")
@pytest.mark.parametrize(
    "src",
    [
        "src/annotations.html",
        "src/autoindex.html",
        "src/directives.html",
        "src/inherited.html",
        "src/modules.html",
        "src/refs.html",
        "src/signature_annotations.html",
    ],
)
def test_regression(app, src, file_regression):
    app.build()
    path = pathlib.Path(app.outdir) / src
    soup = BeautifulSoup(path.read_text("utf8"), "html.parser")
    content = soup.select_one("div.regression")
    assert content
    file_regression.check(
        content.prettify(),
        basename="doc-" + pathlib.Path(src).stem,
        extension=".html",
        encoding="utf8",
    )


@pytest.mark.sphinx("html", testroot="doc")
@pytest.mark.test_params(shared_result="test_regression")
def test_signature_annotations(app):
    app.build()
    assert "signature_annotations" not in app.warning.getvalue()

    path = pathlib.Path(app.outdir) / "src/signature_annotations.html"
    soup = BeautifulSoup(path.read_text("utf8"), "html.parser")
    texts = [
        " ".join(node.get_text().split())
        for node in soup.select("div.regression dt .property")
    ]
    for expected in ["(before v1.2.3)", "since v2", "(deprecated)", "(since v2)"]:
        assert expected in texts
    assert not any(t.startswith("--") or t == "" for t in texts)

    doctree = app.env.get_doctree("src/signature_annotations")
    wrapped = [
        n
        for n in doctree.findall(addnodes.desc_signature)
        if n.get("is_multiline") and "(before v1.2.3)" in n.astext()
    ]
    assert wrapped
    for sig in wrapped:
        assert all(isinstance(c, addnodes.desc_signature_line) for c in sig.children)
        assert isinstance(sig[-1][-1], addnodes.desc_annotation)


@pytest.mark.sphinx("html", testroot="intersphinx")
@pytest.mark.parametrize(
    "ver",
    [
        pytest.param("5.4", marks=pytest.mark.sphinx(confoverrides={})),
        pytest.param(
            "5.1", marks=pytest.mark.sphinx(confoverrides={"lua_ls_lua_version": "5.1"})
        ),
    ],
)
def test_intersphinx(app, ver):
    app.build()
    path = pathlib.Path(app.outdir) / "index.html"
    soup = BeautifulSoup(path.read_text("utf8"), "html.parser")
    ref = soup.select_one("div.regression a.reference")
    assert ref
    assert ref.attrs["href"].startswith(f"https://www.lua.org/manual/{ver}")  # type: ignore


@pytest.mark.sphinx("html", testroot="autodoc")
@pytest.mark.test_params(shared_result="test_autodoc_regression")
@pytest.mark.parametrize(
    ("src", "messages"),
    [
        ("src/annotations.html", []),
        ("src/autoindex.html", []),
        ("src/globals.html", []),
        ("src/member_ordering.html", []),
        ("src/module_title.html", []),
        ("src/nested_modules.html", []),
        ("src/nesting_recursive.html", []),
        ("src/nesting.html", []),
        ("src/object_types.html", []),
        ("src/relative_resolve.html", []),
        (
            "src/unknown_object.html",
            ["ERROR: unknown lua object unknown_module.UnknownObject"],
        ),
        ("src/code_signatures.html", ["incorrect function signature"]),
        (
            "src/signature_errors.html",
            [
                "incorrect table signature '(x)': unexpected symbols after table name",
                "module signature_errors can't have signature overrides",
                "lua:autodata can't be used on function signature_errors.Cls.method",
                "module signature_errors.Cls.sub can't have signature overrides",
                "incorrect lua:autoobject signature '.x': incorrect object name",
                "incorrect lua:autofunction signature 'signature_errors.Cls:method.x': "
                "name can't continue after :method",
            ],
        ),
    ],
)
def test_autodoc_regression(app, src, messages, file_regression):
    app.build()
    path = pathlib.Path(app.outdir) / src
    soup = BeautifulSoup(path.read_text("utf8"), "html.parser")
    content = soup.select_one("div.regression")
    assert content
    file_regression.check(
        content.prettify(),
        basename="autodoc-" + pathlib.Path(src).stem,
        extension=".html",
        encoding="utf8",
    )

    warning = app.warning.getvalue()
    for message in messages:
        assert message in warning


@pytest.mark.parametrize(
    "backend",
    [
        pytest.param(
            "luals",
            marks=[
                pytest.mark.sphinx("html", testroot="autodoc"),
                pytest.mark.test_params(shared_result="test_autodoc_regression"),
            ],
        ),
        pytest.param(
            "emmylua",
            marks=[
                pytest.mark.sphinx("html", testroot="autodoc-emmylua"),
                pytest.mark.test_params(
                    shared_result="test_autodoc_regression_emmylua"
                ),
            ],
        ),
    ],
)
def test_class_data_is_attribute(app, backend):
    app.build()
    path = pathlib.Path(app.outdir) / "src/object_types.html"
    soup = BeautifulSoup(path.read_text("utf8"), "html.parser")

    def objtype(fullname: str) -> list[str]:
        dt = soup.find(id=f"lua-{fullname}")
        assert dt
        assert dt.parent
        return dt.parent.attrs["class"]  # type: ignore

    assert objtype("object_types.class_members.data") == ["lua", "attribute"]
    assert objtype("object_types.data_simple") == ["lua", "data"]
    assert objtype("object_types.table_nested.table_data") == ["lua", "data"]


@pytest.mark.sphinx("html", testroot="autodoc-emmylua")
@pytest.mark.test_params(shared_result="test_autodoc_regression_emmylua")
@pytest.mark.parametrize(
    "src",
    [
        "src/annotations.html",
        "src/autoindex.html",
        "src/code_signatures.html",
        "src/doctype.html",
        "src/global_tables.html",
        "src/globals.html",
        "src/incongruent_export.html",
        "src/member_ordering.html",
        "src/module_function.html",
        "src/module_title.html",
        "src/nested_modules.html",
        "src/nesting_recursive.html",
        "src/nesting.html",
        "src/object_types.html",
        "src/relative_resolve.html",
        "src/require.html",
        "src/signatures.html",
        "src/using.html",
    ],
)
def test_autodoc_regression_emmylua(app, src, file_regression):
    app.build()
    path = pathlib.Path(app.outdir) / src
    soup = BeautifulSoup(path.read_text("utf8"), "html.parser")
    content = soup.select_one("div.regression")
    assert content
    file_regression.check(
        content.prettify(),
        basename="autodoc-emmylua-" + pathlib.Path(src).stem,
        extension=".html",
        encoding="utf8",
    )


@pytest.mark.sphinx("html", testroot="autodoc-emmylua")
@pytest.mark.test_params(shared_result="test_autodoc_regression_emmylua")
def test_code_signatures_bad_ctor_warning(app):
    app.build()
    assert "incorrect class signature 'foo(a)'" in app.warning.getvalue()


@pytest.mark.sphinx("html", testroot="autodoc-emmylua")
@pytest.mark.test_params(shared_result="test_autodoc_regression_emmylua")
def test_code_signatures_keep_inherited_members(app):
    app.build()
    path = pathlib.Path(app.outdir) / "src/code_signatures.html"
    soup = BeautifulSoup(path.read_text("utf8"), "html.parser")
    child = soup.find(id="lua-code_signatures.ChildSig")
    assert child
    assert child.parent
    content = child.parent.find("dd")
    assert content
    assert "method" in content.get_text()


def _signatures(app, fullname: str, docname: str = "src/code_signatures") -> list[str]:
    doctree = app.env.get_doctree(docname)
    return [
        " ".join(sig.astext().split())
        for sig in doctree.findall(addnodes.desc_signature)
        if sig.get("fullname") == fullname
    ]


def _check_code_signature_annotations(app, generated: list[str]):
    assert _signatures(app, "code_signatures.annotated") == [
        "code_signatures.annotated(a, b)",
        "code_signatures.annotated(a, b, c) (before v1.2.3)",
    ]
    assert _signatures(app, "code_signatures.generatedPlusOld") == [
        "code_signatures.generatedPlusOld(a: integer, b: integer) (since v2)",
        "code_signatures.generatedPlusOld(a, b, c) (before v1.2.3)",
    ]
    assert _signatures(app, "code_signatures.generatedOverload") == [
        *generated,
        *generated,
        "code_signatures.generatedOverload(old) (before v1.2.3)",
        *[f"{sig} (since v2)" for sig in generated],
        *[f"{sig} (since v2)" for sig in generated],
    ]
    assert _signatures(app, "code_signatures.overridden") == [
        "code_signatures.overridden(fromCode)",
        "code_signatures.overridden(fromDirective)",
        "code_signatures.overridden(fromDirective) (since v2)",
        "code_signatures.overridden(fromCode)",
        "code_signatures.overridden(fromDirective)",
    ]
    assert _signatures(app, "code_signatures.data") == [
        "code_signatures.data: integer",
        "code_signatures.data: integer (since v2)",
    ]


@pytest.mark.sphinx("html", testroot="autodoc")
@pytest.mark.test_params(shared_result="test_autodoc_regression")
def test_code_signatures_annotations(app):
    app.build()
    # LuaLS doesn't report `@overload` here.
    _check_code_signature_annotations(
        app, ["code_signatures.generatedOverload(a: integer)"]
    )
    assert _signatures(app, "code_signatures.annotatedTable") == [
        "code_signatures.annotatedTable (since v2)",
    ]


@pytest.mark.sphinx("html", testroot="autodoc-emmylua")
@pytest.mark.test_params(shared_result="test_autodoc_regression_emmylua")
def test_code_signatures_annotations_emmylua(app):
    app.build()
    _check_code_signature_annotations(
        app,
        [
            "code_signatures.generatedOverload(a: integer)",
            "code_signatures.generatedOverload(z: string): integer",
        ],
    )
    assert _signatures(app, "code_signatures.--verbose") == [
        "code_signatures.--verbose(x: integer)",
    ]
    assert _signatures(app, "code_signatures.--output") == [
        "code_signatures.--output: string",
    ]
    ctor = _signatures(app, "code_signatures.AnnotatedCtor")
    assert any(sig.endswith("(x: integer) (since v2)") for sig in ctor)
    assert any(sig.endswith("(s: string) (before v1.2.3)") for sig in ctor)
    assert "AnnotatedCtor" not in app.warning.getvalue()


@pytest.mark.sphinx("html", testroot="doc")
@pytest.mark.test_params(shared_result="test_regression")
def test_colon_names(app):
    app.build()

    def sigs(name):
        return _signatures(app, name, "src/colon_names")

    assert sigs("ColonNames.ColonNames.inside") == ["ColonNames:inside(self)"]
    assert sigs("ColonNames.method") == ["ColonNames:method(self, x: integer): string"]
    assert sigs("ColonNames.overloads") == [
        "ColonNames:overloads(self, x: integer)",
        "ColonNames:overloads(self, x: integer, y: integer)",
    ]
    assert sigs("ColonNames.explicitSelf") == [
        "ColonNames:explicitSelf(self, x: integer)"
    ]
    assert sigs("ColonNames.hidden") == ["ColonNames:hidden(x: integer)"]
    assert sigs("ColonNames.dotted") == ["ColonNames:dotted(x: integer)"]
    assert sigs("ColonNames.classmethod") == [
        "classmethod ColonNames:classmethod(self, x: integer)"
    ]
    assert sigs("ColonNames.func") == ["ColonNames.func(x: integer)"]
    assert sigs("ColonNames.staticmethod") == [
        "staticmethod ColonNames.staticmethod(x: integer)"
    ]

    doctree = app.env.get_doctree("src/colon_names")
    assert "lua-ColonNames.ColonNames.inside" in doctree.ids

    warnings = [
        line for line in app.warning.getvalue().splitlines() if "colon_names" in line
    ]
    assert len(warnings) == 3
    assert "colon in ColonNames:func implies self, which lua:function" in warnings[0]
    assert (
        "colon in ColonNames:staticmethod implies self, which lua:staticmethod"
        in warnings[1]
    )
    assert (
        "incorrect method signature 'ColonNames:bad.name()': "
        "name can't continue after :bad"
    ) in warnings[2]


def _hide_self_signatures(app, name: str) -> list[str]:
    return _signatures(app, name, "src/hide_self")


@pytest.mark.sphinx("html", testroot="doc")
@pytest.mark.test_params(shared_result="test_regression")
def test_hide_self(app):
    app.build()
    assert "hide_self" not in app.warning.getvalue()

    sigs = _hide_self_signatures
    assert sigs(app, "HideSelf.method") == ["HideSelf:method(x: integer): string"]
    assert sigs(app, "HideSelf.typedSelf") == ["HideSelf:typedSelf(x: integer)"]
    assert sigs(app, "HideSelf.onlySelf") == ["HideSelf:onlySelf()"]
    assert sigs(app, "HideSelf.noSelf") == ["HideSelf:noSelf(x: integer)"]
    assert sigs(app, "HideSelf.selfNotFirst") == [
        "HideSelf:selfNotFirst(x: integer, self)"
    ]
    assert sigs(app, "HideSelf.overloads") == [
        "HideSelf:overloads(x: integer)",
        "HideSelf:overloads(x: integer, y: integer)",
    ]
    assert sigs(app, "HideSelf.classmethod") == [
        "classmethod HideSelf:classmethod(x: integer)"
    ]
    assert sigs(app, "HideSelf.staticmethod") == [
        "staticmethod HideSelf.staticmethod(self, x: integer)"
    ]
    assert sigs(app, "HideSelf.func") == ["HideSelf.func(self, x: integer)"]
    assert sigs(app, "HideSelf.paramDoc") == ["HideSelf:paramDoc(x: integer)"]
    assert sigs(app, "HideSelf.plain") == ["HideSelf:plain(self, x: integer)"]
    assert sigs(app, "HideSelf.negated") == ["HideSelf:negated(self, x: integer)"]

    html = (pathlib.Path(app.outdir) / "src/hide_self.html").read_text("utf8")
    assert "Explicit self docs." in html


@pytest.mark.sphinx(
    "html",
    testroot="doc",
    srcdir="hide-self-default-options",
    confoverrides={"lua_ls_default_options": {"hide-self": ""}},
)
def test_hide_self_default_options(app):
    app.build()
    sigs = _hide_self_signatures
    assert sigs(app, "HideSelf.plain") == ["HideSelf:plain(x: integer)"]
    assert sigs(app, "HideSelf.negated") == ["HideSelf:negated(self, x: integer)"]


@pytest.mark.sphinx("html", testroot="autodoc-emmylua")
@pytest.mark.test_params(shared_result="test_autodoc_regression_emmylua")
def test_hide_self_autodoc(app):
    app.build()
    assert "hide_self" not in app.warning.getvalue()

    sigs = _hide_self_signatures
    assert sigs(app, "hide_self.Cls.method") == [
        "method(x: integer)",
        "method(x: integer, y: integer)",
    ]
    assert sigs(app, "hide_self.Cls.classmethod") == ["classmethod classmethod()"]
    assert sigs(app, "hide_self.Cls.staticmethod") == [
        "staticmethod staticmethod(x: integer)"
    ]
    assert sigs(app, "hide_self.Cls.dotMethod") == ["dotMethod(x: integer)"]
    assert sigs(app, "hide_self.DocOption.method") == ["method(x: integer)"]
    assert sigs(app, "hide_self.Negated.method") == ["method(self, x: integer)"]
    assert sigs(app, "hide_self.Plain.method") == ["method(self, x: integer)"]


@pytest.mark.sphinx(
    "html",
    testroot="autodoc-emmylua",
    srcdir="hide-self-autodoc-default-options",
    confoverrides={"lua_ls_default_options": {"hide-self": ""}},
)
def test_hide_self_autodoc_default_options(app):
    app.build()
    sigs = _hide_self_signatures
    assert sigs(app, "hide_self.Plain.method") == ["method(x: integer)"]
    assert sigs(app, "hide_self.Negated.method") == ["method(self, x: integer)"]


@pytest.mark.sphinx("html", testroot="autodoc-settings")
@pytest.mark.parametrize(
    "name",
    [
        pytest.param(
            "simple",
            marks=pytest.mark.sphinx(
                confoverrides={"lua_ls_default_options": {"members": ""}}
            ),
        ),
        pytest.param(
            "no-recursion",
            marks=pytest.mark.sphinx(
                confoverrides={"lua_ls_default_options": {"members": "meep"}}
            ),
        ),
    ],
)
def test_autodoc_settings(app, name, file_regression):
    app.build()
    path = pathlib.Path(app.outdir) / "index.html"
    soup = BeautifulSoup(path.read_text("utf8"), "html.parser")
    content = soup.select_one("div.regression")
    assert content
    file_regression.check(
        content.prettify(),
        basename=f"autodoc-settings-{name}",
        extension=".html",
        encoding="utf8",
    )


@pytest.mark.sphinx("html", testroot="autodoc-settings-override")
@pytest.mark.test_params(shared_result="test_autodoc_settings_override")
@pytest.mark.parametrize(
    "src",
    [
        "index.html",
    ],
)
def test_autodoc_settings_override(app, src, file_regression):
    app.build()
    path = pathlib.Path(app.outdir) / src
    soup = BeautifulSoup(path.read_text("utf8"), "html.parser")
    content = soup.select_one("div.regression")
    assert content
    file_regression.check(
        content.prettify(),
        basename="autodoc-emmylua-" + pathlib.Path(src).stem,
        extension=".html",
        encoding="utf8",
    )


@pytest.mark.sphinx("html", testroot="autodoc-roots")
@pytest.mark.parametrize(
    "name",
    [
        pytest.param(
            "default",
            marks=pytest.mark.sphinx(
                confoverrides={"lua_ls_project_directories": None}
            ),
        ),
        pytest.param(
            "single-root",
            marks=pytest.mark.sphinx(
                confoverrides={"lua_ls_project_directories": ["root_1"]}
            ),
        ),
        pytest.param(
            "no-roots",
            marks=pytest.mark.sphinx(confoverrides={"lua_ls_project_directories": []}),
        ),
    ],
)
def test_autodoc_roots(app, name, file_regression):
    app.build()
    path = pathlib.Path(app.outdir) / "index.html"
    soup = BeautifulSoup(path.read_text("utf8"), "html.parser")
    content = soup.select_one("div.regression")
    assert content
    file_regression.check(
        content.prettify(),
        basename=f"autodoc-roots-{name}",
        extension=".html",
        encoding="utf8",
    )


@pytest.mark.skipif(sys.platform == "darwin", reason="requires case-sensitive system")
@pytest.mark.sphinx("html", testroot="apidoc", copy_test_root=True)
@pytest.mark.parametrize(
    "name",
    [
        pytest.param(
            "rst",
            marks=pytest.mark.sphinx(
                srcdir="apidoc-rst",
                confoverrides={"lua_ls_apidoc_separate_members": False},
            ),
        ),
        pytest.param(
            "rst-sep",
            marks=pytest.mark.sphinx(
                srcdir="apidoc-rst-sep",
                confoverrides={"lua_ls_apidoc_separate_members": True},
            ),
        ),
    ],
)
def test_apidoc(app, name, data_regression, file_regression):
    app.build()
    path = pathlib.Path(app.srcdir) / "api"
    files = sorted([f for f in path.iterdir()], key=pathlib.Path.as_posix)
    data_regression.check(
        {
            "files": [f.relative_to(app.srcdir).as_posix() for f in files],
            "content": {
                file.relative_to(app.srcdir).as_posix(): file.read_text()
                for file in files
            },
        },
        basename=f"apidoc-{name}",
    )


@pytest.mark.skipif(sys.platform == "darwin", reason="requires case-sensitive system")
@pytest.mark.sphinx("html", testroot="apidoc", copy_test_root=True)
@pytest.mark.parametrize(
    ("expected_syntax", "expected_warnings"),
    [
        pytest.param(
            "md",
            ["lua_ls_apidoc_format is deprecated", "parsing all Lua comments as MyST"],
            marks=pytest.mark.sphinx(
                srcdir="apidoc-deprecated-md",
                confoverrides={"lua_ls_apidoc_format": "md"},
            ),
        ),
        pytest.param(
            "md",
            ["lua_ls_apidoc_roots['mod']['format'] is deprecated"],
            marks=pytest.mark.sphinx(
                srcdir="apidoc-deprecated-root-md",
                confoverrides={
                    "lua_ls_apidoc_roots": {"mod": {"path": "api", "format": "md"}}
                },
            ),
        ),
        pytest.param(
            "rst",
            ["lua_ls_apidoc_format is deprecated"],
            marks=pytest.mark.sphinx(
                srcdir="apidoc-deprecated-md-explicit-rst",
                confoverrides={
                    "lua_ls_apidoc_format": "md",
                    "lua_ls_docstring_syntax": "rst",
                },
            ),
        ),
    ],
)
def test_apidoc_deprecated_format(app, expected_syntax, expected_warnings):
    app.build()
    files = [p.name for p in (pathlib.Path(app.srcdir) / "api").iterdir()]
    assert files
    assert all(name.endswith(".rst") for name in files)
    warnings = app.warning.getvalue()
    for message in expected_warnings:
        assert message in warnings
    if expected_syntax == "rst":
        assert "parsing all Lua comments as MyST" not in warnings
    assert app.env.get_domain("lua").config.docstring_syntax == expected_syntax


@pytest.mark.skipif(sys.platform == "darwin", reason="requires case-sensitive system")
@pytest.mark.sphinx(
    "html",
    testroot="apidoc",
    copy_test_root=True,
    srcdir="apidoc-deprecated-format-removed",
)
def test_apidoc_deprecated_format_removal_rereads(make_app, app_params):
    args, kwargs = app_params
    make_app(
        *args, **{**kwargs, "confoverrides": {"lua_ls_apidoc_format": "md"}}
    ).build()
    app = make_app(*args, **kwargs)
    app.build()
    assert "config changed ('lua_ls_apidoc_format')" in app.status.getvalue()


@pytest.mark.sphinx("html", testroot="autodoc-disabled")
@pytest.mark.test_params(shared_result="test_autodoc_disabled")
@pytest.mark.parametrize(
    ("src", "messages"),
    [
        (
            "index.html",
            [
                "autoobject requested but the Lua language server is disabled",
                "ERROR: autoobject requested but the Lua language server is disabled",
            ],
        ),
    ],
)
def test_autodoc_disabled(app, src, messages, file_regression):
    app.build()
    path = pathlib.Path(app.outdir) / src
    soup = BeautifulSoup(path.read_text("utf8"), "html.parser")
    content = soup.select_one("div.regression")
    assert content
    file_regression.check(
        content.prettify(),
        basename="autodoc-disabled-" + pathlib.Path(src).stem,
        extension=".html",
        encoding="utf8",
    )

    warning = app.warning.getvalue()
    for message in messages:
        assert message in warning
