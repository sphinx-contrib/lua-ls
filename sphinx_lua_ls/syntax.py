"""
Parsing Lua comments as RST or MyST, regardless of the including page's syntax.

"""

from __future__ import annotations

import importlib.metadata
import inspect
import types
import typing as _t

import docutils.nodes
import sphinx.errors
from docutils.parsers.rst import languages, states
from docutils.statemachine import StringList
from sphinx.util.parsing import nested_parse_to_nodes

if _t.TYPE_CHECKING:
    from myst_parser.mdit_to_docutils.sphinx_ import SphinxRenderer

Syntax: _t.TypeAlias = _t.Literal["rst", "md"]


def page_syntax(state: object) -> Syntax:
    """
    Return syntax of the page that's being parsed by the given state.

    """

    return "rst" if isinstance(state, states.RSTState) else "md"


def parse(
    state: _t.Any, content: StringList, syntax: Syntax, titles: bool
) -> list[docutils.nodes.Node]:
    """
    Parse `content` written in `syntax` into nodes of the page
    that's being parsed by `state`.

    Must be called within :func:`sphinx.util.docutils.switch_source_input`.

    """

    if syntax == "md":
        return _parse_md(state, content, titles)
    if page_syntax(state) == "md":
        return _parse_rst(state, content, titles)
    return nested_parse_to_nodes(state, content, allow_section_headings=titles)


def _parse_md(
    state: _t.Any, content: StringList, titles: bool
) -> list[docutils.nodes.Node]:
    renderer = _myst_renderer(state)
    text = "\n".join(content)
    node = docutils.nodes.Element()

    heading_offset = 0
    level_to_section = renderer._level_to_section
    if titles:
        # Root sections at `node` rather than at the page's sections,
        # and make the comment's highest heading a top-level one.
        levels = [
            int(token.tag[1:])
            for token in renderer.md.parse(text, {})
            if token.type == "heading_open"
        ]
        if levels:
            heading_offset = 1 - min(levels)
        renderer._level_to_section = {0: node}  # type: ignore
    try:
        with renderer.current_node_context(node):
            renderer.nested_render_text(
                text,
                0,
                temp_root_node=node if titles else None,
                heading_offset=heading_offset,
            )
    finally:
        renderer._level_to_section = level_to_section

    if content:
        source, line = content.items[0]
        for child in node.findall(docutils.nodes.Element):
            child.source, child.line = source, line
    return node.children


def _myst_renderer(state: _t.Any) -> SphinxRenderer:
    # Relies on MyST internals, see how `myst_parser.mocking.MockState`
    # does nested parsing.
    try:
        from myst_parser.mdit_to_docutils.sphinx_ import SphinxRenderer
        from myst_parser.parsers.mdit import create_md_parser

        # On MyST pages, reuse the page's renderer to keep its file-level
        # config, link definitions and heading slugs.
        renderer = getattr(state, "_renderer", None)
        if not isinstance(renderer, SphinxRenderer):
            document = state.document
            md = create_md_parser(document.settings.env.myst_config, SphinxRenderer)
            md.options["document"] = document
            renderer = _t.cast(SphinxRenderer, md.renderer)
            renderer.setup_render(_t.cast(dict[str, _t.Any], md.options), {})

        # Fail here rather than mid-render if internals used by `_parse_md` changed.
        renderer._level_to_section
        renderer.md.parse
        renderer.current_node_context
        inspect.signature(renderer.nested_render_text).bind(
            "", 0, temp_root_node=None, heading_offset=0
        )
    except (ImportError, AttributeError, TypeError) as e:
        try:
            version = importlib.metadata.version("myst-parser")
        except importlib.metadata.PackageNotFoundError:
            version = "unknown"
        raise sphinx.errors.ExtensionError(
            f"myst-parser {version} is incompatible with sphinx-lua-ls: {e}; "
            "please report this at https://github.com/sphinx-contrib/lua-ls/issues"
        ) from e
    return renderer


def _parse_rst(
    state: _t.Any, content: StringList, titles: bool
) -> list[docutils.nodes.Node]:
    document = state.document
    inliner = states.Inliner()
    inliner.init_customizations(document.settings)
    memo = types.SimpleNamespace(
        document=document,
        reporter=document.reporter,
        language=languages.get_language(
            document.settings.language_code, document.reporter
        ),
        title_styles=[],
        section_level=0,
        section_bubble_up_kludge=False,
        inliner=inliner,
    )
    node = docutils.nodes.Element()
    machine = states.NestedStateMachine(
        state_classes=states.state_classes,
        initial_state="Body",
        debug=document.reporter.debug_flag,
    )
    try:
        machine.run(content, 0, memo=memo, node=node, match_titles=titles)
    finally:
        machine.unlink()
    return node.children
