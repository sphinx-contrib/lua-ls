--- @meta

--- Description
--- !doctype module
--- @class code_signatures
local code_signatures = {}

--- Description
--- !doc signature: (a: integer, b)
--- !doc signature: <T>(x: T): T
--- @param a integer First.
--- @param b string Second.
--- @overload fun(z: string)
function code_signatures.func(a, b) end

--- !doc signature: (x: number)
function code_signatures.undocumented(x) end

--- Description
--- !doc signature: integer
code_signatures.data = 10

--- Description
--- !doc signature: Base1, Base2
--- @class code_signatures.Cls
code_signatures.Cls = {}

--- Description
--- !doc signature: string | integer
--- @alias code_signatures.Alias string

--- Description
--- !doc signature: foo(a)
function code_signatures.withName(a) end

--- Description
--- !doc signature: (fromCode)
function code_signatures.overridden(x) end

--- Description
--- @param a integer
--- @overload fun(z: string): integer
function code_signatures.generatedOverload(a) end

--- Description
--- !doc signature: (a, b)
--- !doc signature: (a, b, c) --(before v1.2.3)
function code_signatures.annotated(a, b) end

--- Description
--- !doc signature: --(since v2)
--- !doc signature: (a, b, c) --(before v1.2.3)
--- @param a integer
--- @param b integer
function code_signatures.generatedPlusOld(a, b) end

--- Description
--- !doctype table
--- !doc signature: --(since v2)
--- @class code_signatures.annotatedTable
code_signatures.annotatedTable = {}

return code_signatures
