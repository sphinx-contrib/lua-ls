--- @meta

--- Module with `a link <https://example.com>`_ and a footnote [#f]_.
---
--- .. _usage-label:
---
--- Usage
--- -----
---
--- See :ref:`usage-label`.
---
--- .. [#f] The footnote.
local rst_doc = {}

--- Function.
---
--- @param x integer *Emphasised* parameter.
function rst_doc.foo(x) end

--- Class.
---
--- Usage
--- -----
---
--- Same heading as the module.
--- @class rst_doc.Cls

return rst_doc
