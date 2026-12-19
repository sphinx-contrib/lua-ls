Settings
========

.. py:data:: lua_ls_project_root
   :type: str

   Path to a directory with ``.luarc.json`` file, relative to the location
   of ``conf.py``. Lua analyzer will be launched from here.

.. py:data:: lua_ls_project_directories
   :type: list[str]

   List of directories where lua analyzer will run,
   relative to :py:data:`lua_ls_project_root`.

   By default, consists of a single :py:data:`lua_ls_project_root`.

.. py:data:: lua_ls_backend
   :type: str

   Controls which lua analyzer is used. Can be either ``"emmylua"``, ``"luals"``, or ``"disable"``.
   When set to ``"disable"``, no Lua files are analyzed, all language server related settings
   are ignored, and :doc:`autodoc` does not work.

.. py:data:: lua_ls_auto_install
   :type: bool

   Controls whether Sphinx-LuaLs should try downloading lua analyzer (LuaLs or EmmyLua)
   from github if it isn't installed already. This setting is enabled by default.

   If ``$GITHUB_TOKEN`` is set, it is used to authenticate requests to GitHub API,
   which are otherwise rate limited. Set it when building docs in CI.

.. py:data:: lua_ls_auto_install_location
   :type: str

   Controls where the lua analyzer will be installed. By default, this is
   ``$LUA_LS_CACHE_PATH`` if it's set. Otherwise, it's ``sphinx-lua-ls``
   in the user's cache directory, which is ``$XDG_CACHE_HOME`` if it's set,
   ``%LOCALAPPDATA%`` on Windows, or ``~/.cache``.

   This directory should only be used by Sphinx-LuaLs. Each analyzer version
   is kept in its own sub-directory, and versions that weren't used for 30 days
   are removed.

.. py:data:: lua_ls_version
   :type: str | None

   Exact version of the used lua analyzer. Can't be combined with
   :py:data:`lua_ls_min_version`, :py:data:`lua_ls_max_version`,
   or :py:data:`lua_ls_skip_versions`.

.. py:data:: lua_ls_min_version
   :type: str

   Controls the minimum version of the used lua analyzer.

   Analyzer version should be greater than or equal to this version.

   For LuaLs, default value is ``3.0.0``, for EmmyLua it's ``0.11.0``.

.. py:data:: lua_ls_max_version
   :type: str | None

   Controls the maximum version of the used lua analyzer.

   Analyzer version should be strictly less than this version.

   For LuaLs, default value is ``4.0.0``, for EmmyLua it's ``2.0.0``.
   Use ``None`` to allow any version.

.. py:data:: lua_ls_skip_versions
   :type: list[str] | None

   List of lua analyzer versions that shouldn't be used.

   For example, if ``lua_ls_skip_versions = ["3.16"]``, language server release
   ``3.16`` (including all ``3.16.x`` releases) will not be used.

   This setting can be used to avoid broken releases without limiting max version
   of the lua analyzer.

   Default is to avoid known broken releases:

   - LuaLs ``3.16.0`` — broken on Linux, fixed in ``3.16.1``.

.. py:data:: lua_ls_default_options
   :type: dict[str, str]

   Default values for directive options. You can override member ordering
   or enable documentation for undocumented or private members from here.
   For example:

   .. code-block:: python

      lua_ls_default_options = {
          # Enable documentation for object's members.
          # Empty string means documenting all members with non-empty description.
          "members": "",
          # Set ordering of automatically generated content to alphabetical.
          "member-order": "alphabetical",
          # And so on...
      }

   If using defaults for the ``:members:``, ``:exclude-members:``, and other
   list options, setting the option on a directive will override the default.
   Instead, to extend the default list with the per-directive option,
   the list may be prepended with a plus sign (``+``), as follows:

   .. code-block:: rst

      .. lua:autoobject:: Noodle
         :members: eat
         :private-members: +_spicy, _garlickly

   Also, the defaults can be disabled per-directive with the negated form,
   ``:no-option:`` as an option of the directive:

   .. code-block:: rst

      .. lua:autoobject:: foo
         :no-undoc-members:

.. py:data:: lua_ls_class_default_function_name
   :type: str

   Allows specifying which class method represents a class constructor.

   Class constructors are documented separately, depending on
   :rst:dir:`lua:autoobject:class-doc-from`
   and :rst:dir:`lua:autoobject:class-signature` options.

.. py:data:: lua_ls_class_default_force_non_colon
   :type: bool

   If ``True``, Sphinx-LuaLs will remove ``self`` from class constructor's signature.

.. py:data:: lua_ls_class_default_force_return_self
   :type: bool

   If ``True``, Sphinx-LuaLs will replace class constructor's return type with ``self``.

.. py:data:: lua_ls_lua_version
   :type: str

   Controls which documentation version is used when linking
   to standard library functions. Does not otherwise affect parsing or generation.

   Can be either ``"5.1"``, ``"5.2"``, ``"5.3"``, ``"5.4"``, or ``"jit"``.

   By default, Sphinx-LuaLs will choose this setting
   based on your ``.emmyrc.json``/``.luarc.json`` file.

.. py:data:: lua_ls_apidoc_roots
   :type: dict[str, str | dict[str, Any]]

   Roots for `apidoc <apidoc.html>`_. Keys are full module names
   that should be generated, and values are directories (relative to the location
   of ``conf.py``) where ``.rst`` files are placed.

   Additionally, you can override other apidoc settings for each root. For this,
   make root's value a dictionary with keys ``path``,
   :py:data:`max_depth <lua_ls_apidoc_max_depth>`,
   :py:data:`options <lua_ls_apidoc_default_options>`,
   :py:data:`ignored_modules <lua_ls_apidoc_ignored_modules>`,
   and :py:data:`separate_members <lua_ls_apidoc_separate_members>`:

   .. code-block:: python

      lua_ls_apidoc_roots = {
          "moduleName": {
              "path": "moduleDirectory",
              "max_depth": 2,
              "options": {
                  "undoc-members": "",
              },
          },
      }

.. py:data:: lua_ls_apidoc_default_options
   :type: dict[str, str]

   Default options for objects documented via apidoc. Override
   :py:data:`lua_ls_default_options`.

.. py:data:: lua_ls_apidoc_max_depth
   :type: int

   Maximum nesting level for files. Submodules that are deeper than this level
   will not get their own file, and instead will be generated inline.

   Default value is ``4``.

.. py:data:: lua_ls_apidoc_separate_members
   :type: bool

   If set to ``True``, module members will be rendered on separate pages.

   .. warning::

      **Windows users**

      This option might not work correctly on case-insensitive file systems.

      It will generate a separate file for every member of a module;
      if there are members that only differ in case (i.e. ``Class`` vs ``class``),
      one of them will overwrite the file for another.

      If you're on Windows, and you experience difficulties because of it,
      `make your source and output directories case-insensitive`_
      and add the following hack to your ``conf.py``:

      .. code-block:: python

         # This evil code forces Python to treat
         # windows filenames as case-sensitive.
         import pathlib
         pathlib.PureWindowsPath._str_normcase = property(str)

.. _make your source and output directories case-insensitive:
   https://learn.microsoft.com/en-us/windows/wsl/case-sensitivity

.. py:data:: lua_ls_apidoc_ignored_modules
   :type: list[str]

   List of full submodule names that should be ignored while generating APIs.
   Submodules can contain :py:mod:`fnmatch` style globs.

   For example, the following setting

   .. code-block:: python

      lua_ls_apidoc_roots = {
          "moduleName": "moduleDirectory",
      }

      lua_ls_apidoc_ignored_modules = [
         "moduleName.submoduleName"
      ]

   will generate API for module ``moduleName``, but will not include
   ``moduleName.submoduleName``.

.. py:data:: lua_ls_apidoc_format
   :type: str

   Format for generated files. Can be either ``"rst"`` or ``"md"``.

   .. deprecated:: 3.14.0

      Apidoc always generates ``.rst`` files. To parse Lua comments as Markdown,
      set :py:data:`lua_ls_docstring_syntax` to ``"md"``.

      Until this option is removed in v4.0, setting it or ``format``
      in :py:data:`lua_ls_apidoc_roots` to ``"md"`` parses all Lua comments
      as Markdown when :py:data:`lua_ls_docstring_syntax` is not set.

.. py:data:: lua_ls_docstring_syntax
   :type: str | None

   Syntax of Lua comments: ``"rst"`` for reStructuredText,
   or ``"md"`` for Markdown parsed by `MySt`_.

   By default, comments are parsed with the syntax of the page that
   includes them. Set this option when your pages and your comments
   use different syntaxes, for example when pages are written in RST,
   but comments are written in Markdown so that IDEs render them properly.

   This option applies to descriptions of objects, parameters and return
   values. Content written in a directive's body on the page always uses
   the page's syntax.

   Parsing comments as Markdown requires MySt. Install it with
   ``pip install sphinx-lua-ls[myst]``, and add ``"myst_parser"``
   to ``extensions`` in your ``conf.py``.

.. py:data:: lua_ls_maximum_signature_line_length
   :type: int | None

   Controls maximum width after which long signatures will be wrapped.

   Default value is ``50``, which is suitable for most Sphinx themes.

   Setting this value to ``None`` will cause signature formatter
   to use Sphinx's global setting ``maximum_signature_line_length``.
   If ``maximum_signature_line_length`` is also ``None``,
   signature wrapping will be disabled.

.. py:data:: lua_ls_verbose
   :type: bool

   Prints debug logs from sphinx-lua-ls without raising verbosity level
   of other Sphinx loggers. Set to ``True`` to see object tree discovered
   by lua analyzer.

.. _MySt: https://myst-parser.readthedocs.io/en/latest/index.html
