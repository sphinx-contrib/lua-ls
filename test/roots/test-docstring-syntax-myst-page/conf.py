project = "Test"
copyright = "test"
author = "test"

extensions = ["sphinx_lua_ls", "myst_parser"]
myst_enable_extensions = ["substitution"]
myst_heading_anchors = 2
lua_ls_backend = "emmylua"
lua_ls_project_root = "lua"


def setup(app):
    from docutils.parsers.rst import Directive

    class BrokenDirective(Directive):
        def run(self):
            raise AttributeError("directive bug")

    app.add_directive("broken", BrokenDirective)
