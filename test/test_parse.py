import pytest

from sphinx_lua_ls import domain, objtree, utils


@pytest.mark.parametrize(
    ("sig", "expected"),
    [
        ("", ("", "")),
        ("    ", ("", "")),
        ("()", ("", "")),
        ("(    )  ", ("", "")),
        ("(a, b, c) d, e, f", ("a, b, c", "d, e, f")),
        ("(a, (b), c) d, e, f", ("a, (b), c", "d, e, f")),
        ("(a, ')', c) d, e, f", ("a, ')', c", "d, e, f")),
        (
            "(a, b: table<string, number>, c) d, e, f",
            ("a, b: table<string, number>, c", "d, e, f"),
        ),
    ],
)
def test_separate_paren_prefix(sig, expected):
    assert utils.separate_paren_prefix(sig) == expected


@pytest.mark.parametrize(
    ("sig", "allow_colon", "expected"),
    [
        ("A.f(x): T", False, ("A.f", "(x): T")),
        ("A:f(x): T", False, ("A", ":f(x): T")),
        ("A:f(x): T", True, ("A:f", "(x): T")),
        ("a.B:f<T>(x: T)", True, ("a.B:f", "<T>(x: T)")),
        ("  A:f  ", True, ("A:f", "")),
        ("A:f: T", True, ("A:f", ": T")),
        ("A:f :T", True, ("A:f", ":T")),
        ("f: T", True, ("f", ": T")),
        ("f :T", True, ("f", ":T")),
        ("f(): T", True, ("f", "(): T")),
        ("f:-> T", True, ("f", ":-> T")),
    ],
)
def test_separate_name_prefix(sig, allow_colon, expected):
    assert utils.separate_name_prefix(sig, allow_colon) == expected


@pytest.mark.parametrize("sig", ["A:f.g", "A:f .g", "A:f[x]", "A:f:g()"])
def test_separate_name_prefix_after_method(sig):
    with pytest.raises(ValueError, match="name can't continue after :f"):
        utils.separate_name_prefix(sig, allow_colon=True)


@pytest.mark.parametrize(
    ("name", "index", "replaced"),
    [
        ("A:f", 1, "A.f"),
        ("a.B:f()", 3, "a.B.f()"),
        ("a.[x]:f", 5, "a.[x].f"),
        ("A.f", -1, "A.f"),
        ("A: f", -1, "A: f"),
        ("A:f.g", -1, "A:f.g"),
        ("[fun():T]", -1, "[fun():T]"),
        ("[fun(x:T)]", -1, "[fun(x:T)]"),
    ],
)
def test_method_colon(name, index, replaced):
    assert utils.method_colon_index(name) == index
    assert utils.replace_method_colon(name) == replaced


@pytest.mark.parametrize(
    ("sig", "expected"),
    [
        ("foo(a, b, c) --(before v1.2.3)", ("foo(a, b, c)", "(before v1.2.3)")),
        ("(a) -- since v2", ("(a)", "since v2")),
        ("(a)", ("(a)", "")),
        ("(a) --", ("(a)", "")),
        ("--(x)", ("", "(x)")),
        ("(a) --(x) -- y", ("(a)", "(x) -- y")),
        ('(s: "--") --x', ('(s: "--")', "x")),
        ("(s: '--')", ("(s: '--')", "")),
        ('(s: "\\"--") --x', ('(s: "\\"--")', "x")),
        ('["--"](a) --x', ('["--"](a)', "x")),
        (
            "(cb: fun() -> integer) -> integer --x",
            ("(cb: fun() -> integer) -> integer", "x"),
        ),
        ("tbl --(since v2)", ("tbl", "(since v2)")),
    ],
)
def test_separate_annotation(sig, expected):
    assert utils.separate_annotation(sig) == expected


@pytest.mark.parametrize(
    ("sig", "expected"),
    [
        ("", []),
        ("   ", []),
        ("a, b, c", ["a", "b", "c"]),
        ("fun()", ["fun()"]),
        ("a, fun(a, b, c), b", ["a", "fun(a, b, c)", "b"]),
        ("a, [tuple, tuple, tuple], b", ["a", "[tuple, tuple, tuple]", "b"]),
        ("a, table<string, number>, b", ["a", "table<string, number>", "b"]),
        (
            "a, 'literal \\' escape, literal', b",
            ["a", "'literal \\' escape, literal'", "b"],
        ),
    ],
)
def test_separate_sig(sig, expected):
    assert utils.separate_sig(sig) == expected


@pytest.mark.parametrize(
    ("sig", "expected"),
    [
        ("", []),
        ("    ", []),
        ("string", [("", "string")]),
        ("   string   ", [("", "string")]),
        ("string, nil", [("", "string"), ("", "nil")]),
        (
            "a, 'literal', nil, b",
            [("", "a"), ("", "'literal'"), ("", "nil"), ("", "b")],
        ),
        (
            "a, 'literal, literal', b",
            [("", "a"), ("", "'literal, literal'"), ("", "b")],
        ),
        (
            "a, 'literal \\' escape, literal', b",
            [("", "a"), ("", "'literal \\' escape, literal'"), ("", "b")],
        ),
        (
            "a, fun(arg1: type1, arg2: type2), b",
            [("", "a"), ("", "fun(arg1: type1, arg2: type2)"), ("", "b")],
        ),
        (
            "a, fun(arg1: type1, arg2: type2): integer, b",
            [("", "a"), ("", "fun(arg1: type1, arg2: type2): integer"), ("", "b")],
        ),
        (
            "a, table<string, number>, b",
            [("", "a"), ("", "table<string, number>"), ("", "b")],
        ),
        (
            "a: table<string, number>, b: integer",
            [("a", "table<string, number>"), ("b", "integer")],
        ),
        (" x : integer ", [("x", "integer")]),
        ("a.b.c: integer ", [("", "a.b.c: integer")]),
        ("a..c: integer ", [("", "a..c: integer")]),
        (
            "a + b: table<string, number>, b: integer",
            [("", "a + b: table<string, number>"), ("b", "integer")],
        ),
        ("fun(): ..., fun(): integer", [("", "fun(): ..."), ("", "fun(): integer")]),
        (
            "a: fun(): ..., b: fun(): integer",
            [("a", "fun(): ..."), ("b", "fun(): integer")],
        ),
    ],
)
def test_parse_types(sig, expected):
    assert utils.parse_types(sig) == expected


def test_signatures_from_docstring():
    fn = objtree.Function(
        docstring="Doc.\n!doc signature: (a: integer)\n!doc signature: <T>(x: T): T\n"
    )
    assert fn.parsed_signatures == ["(a: integer)", "<T>(x: T): T"]
    assert "signature" not in fn.parsed_options
    assert "!doc" not in fn.docstring_for("rst")


def test_signatures_inferred_first():
    fn = objtree.Function(docstring="!doc signature: (b)", inferred_signatures=["(a)"])
    assert fn.parsed_signatures == ["(a)", "(b)"]


def test_signatures_without_docstring():
    fn = objtree.Function(
        inferred_signatures=["(a)"], inferred_options={"special-members": ""}
    )
    assert fn.parsed_signatures == ["(a)"]
    assert fn.parsed_options == {"special-members": ""}


def test_function_body():
    assert domain.LuaFunction.parse_signature_body("<T>(x: T): T") == (
        domain.FunctionSigData(
            [utils.SigParam("T", "")],
            [utils.SigParam("x", "T")],
            [utils.SigParam("", "T")],
        )
    )


def test_function_body_rejects_name():
    with pytest.raises(ValueError):
        domain.LuaFunction.parse_signature_body("foo(a)")


def test_data_body_bare_type():
    assert domain.LuaData.parse_signature_body("integer") == domain.DataSigData(
        "integer"
    )


def test_class_body_bases():
    assert domain.LuaClass.parse_signature_body("Base1, Base2") == domain.ClassSigData(
        [], ["Base1", "Base2"]
    )


def test_class_body_ctor():
    assert domain.LuaClass.parse_signature_body("(x: T)") == domain.FunctionSigData(
        [], [utils.SigParam("x", "T")], []
    )


def test_see_single():
    obj = objtree.Object(
        docstring="Text.\n\nSee: [Foo](file:///x) the foo", needs_cleanup=True
    )
    rst = obj.docstring_for("rst")
    md = obj.docstring_for("md")
    assert rst.endswith("See :lua:obj:`Foo`: the foo")
    assert md.endswith("See {lua:obj}`Foo`: the foo")


def test_see_list_md():
    obj = objtree.Object(
        docstring="Text.\n\nSee:\n  * [Foo](file:///x) the foo\n  * ~Bar~ \n",
        needs_cleanup=True,
    )
    md = obj.docstring_for("md")
    assert "- {lua:obj}`Foo`:" in md
    assert "- {lua:obj}`Bar`" in md
    assert ":lua:obj:" not in md


def test_docstring_for_without_see():
    obj = objtree.Object(docstring="Just *text*.")
    assert obj.docstring_for("md") == obj.docstring_for("rst") == "Just *text*."


@pytest.mark.parametrize(
    ("docstring", "expected"),
    [
        (None, False),
        ("!doc signature: (a)", False),
        ("Text.", True),
        ("See: [Foo](file:///x)", True),
    ],
)
def test_has_docstring(docstring, expected):
    obj = objtree.Function(docstring=docstring, needs_cleanup=True)
    assert obj.has_docstring is expected
    assert bool(obj.docstring_for("rst")) is expected
