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
    assert "!doc" not in (fn.parsed_docstring or "")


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
        [("T", "")],
        [("x", "T")],
        [("", "T")],
    )


def test_function_body_rejects_name():
    with pytest.raises(ValueError):
        domain.LuaFunction.parse_signature_body("foo(a)")


def test_data_body_bare_type():
    assert domain.LuaData.parse_signature_body("integer") == "integer"


def test_class_body_bases():
    assert domain.LuaClass.parse_signature_body("Base1, Base2")[1] == [
        "Base1",
        "Base2",
    ]
