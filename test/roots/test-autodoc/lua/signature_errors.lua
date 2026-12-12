--- @meta

--- Description
--- !doctype module
--- !doc signature: (y)
--- @class signature_errors
local signature_errors = {}

--- Description
--- !doctype table
--- !doc signature: (x)
--- @class signature_errors.tbl
signature_errors.tbl = {}

--- Description
--- @class signature_errors.Cls
signature_errors.Cls = {}

--- Description
function signature_errors.Cls.method() end

--- Description
--- !doctype module
--- !doc signature: (z)
signature_errors.Cls.sub = {}

return signature_errors
