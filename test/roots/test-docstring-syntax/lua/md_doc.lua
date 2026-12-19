--- @meta

--- Module with [a link](https://example.com) and a footnote[^f].
---
--- ```sh
--- # not a heading
--- ```
---
--- (usage-label)=
--- ## Usage
---
--- See {ref}`usage-label`.
---
--- :::{note}
--- Colon fence.
--- :::
---
--- [^f]: The footnote.
local md_doc = {}

--- Function.
---
--- @param x integer *Emphasised* parameter.
function md_doc.foo(x) end

--- Class.
---
--- # Usage
---
--- Same heading as the module.
--- @class md_doc.Cls

return md_doc
