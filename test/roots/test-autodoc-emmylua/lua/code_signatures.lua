--- @meta

--- Description
local code_signatures = {}

--- Description
--- @param a integer First.
--- @param b string Second.
--- @overload fun(z: string)
--- @doc signature (a: integer, b)
--- @doc signature <T>(x: T): T
function code_signatures.func(a, b) end

--- @doc signature (x: number)
function code_signatures.undocumented(x) end

--- Description
--- @doc signature integer
code_signatures.data = 10

--- Description
--- @doc signature Base1, Base2
--- @class code_signatures.Cls
code_signatures.Cls = {}

--- Description
--- !doc signature: string | integer
--- @alias code_signatures.Alias string

--- Description
--- @doc signature foo(a)
function code_signatures.withName(a) end

--- Description
--- @doc signature (fromCode)
function code_signatures.overridden(x) end

--- Description
--- @param a integer
--- @overload fun(z: string): integer
function code_signatures.generatedOverload(a) end

--- Description
--- @class code_signatures.CtorSig
code_signatures.CtorSig = {}

--- Ctor description
--- @overload fun(z: boolean)
--- @doc signature (x: integer, y: integer)
--- @doc signature (s: string)
function code_signatures.CtorSig:__init(x) end

--- Description
function code_signatures.CtorSig:method() end

--- Description
--- @class code_signatures.InheritedCtorSig: code_signatures.CtorSig
code_signatures.InheritedCtorSig = {}

--- Description
--- @doc signature (custom)
--- @class code_signatures.OwnSigWins
code_signatures.OwnSigWins = {}

--- Ctor description
--- @doc signature (ignored)
function code_signatures.OwnSigWins:__init(x) end

--- Description
--- @class code_signatures.BadCtorSig
code_signatures.BadCtorSig = {}

--- Ctor description
--- @doc signature foo(a)
--- @doc signature (ok: integer)
function code_signatures.BadCtorSig:__init(x) end

--- Description
--- @doc signature (q: integer)
--- @class code_signatures.ChildSig: code_signatures.CtorSig
code_signatures.ChildSig = {}

return code_signatures
