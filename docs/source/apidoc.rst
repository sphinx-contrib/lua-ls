Generating API references
=========================

:rst:dir:`lua:autoobject` allows recursively generating documentation,
however it all ends up on a single page. If you want to give a separate page
for every module, you'll need to create multiple ``.rst`` files.
Fortunately, Sphinx-LuaLs can do this for you.

Add :py:data:`lua_ls_apidoc_roots` option to the ``conf.py``, and provide a mapping
from module names to directories (relative to the location of ``conf.py``)
where generated ``.rst`` files should be placed.

For example, to generate API reference for module ``moduleName``
in directory ``moduleDirectory``, add the following:

.. code-block:: python

   lua_ls_apidoc_roots = {
      "moduleName": "moduleDirectory",
   }

Generated files are always written in reStructuredText. If you write
code comments in Markdown, set :py:data:`lua_ls_docstring_syntax` to ``"md"``.

Upon start, Sphinx-LuaLs will recursively create ``.rst`` files
in ``moduleDirectory``. ``moduleDirectory/index`` will contain reference for
``moduleName``. Then, for every submodule of ``moduleName``, there will be another
``.rst`` generated.

.. warning::

   Do not add any other files to ``moduleDirectory``, otherwise they will be deleted.

   It is best to add ``moduleDirectory`` to your ``.gitignore`` file.

Don't forget to include ``moduleDirectory/index`` into a table of contents
in your main ``index.rst``/``index.md``.

Settings
--------

You can override default settings using :py:data:`lua_ls_apidoc_max_depth`,
:py:data:`lua_ls_apidoc_default_options`,
:py:data:`lua_ls_apidoc_ignored_modules`,
and :py:data:`lua_ls_apidoc_separate_members`;
see `settings <settings.html>`_ for more info.

For example, here's how to enable documentation for members without description,
protected members, and global variables:

.. code-block:: python

   lua_ls_apidoc_default_options = {
      # Document members without description.
      "undoc-members": "",
      # Document protected members.
      "protected-members": "",
      # Document module's global variables.
      "globals": "",
      # Override default ordering.
      "member-order": "alphabetical",
      "module-member-order": "groupwise",
      # Add table with inherited members for classes.
      "inherited-members-table": "",
   }
