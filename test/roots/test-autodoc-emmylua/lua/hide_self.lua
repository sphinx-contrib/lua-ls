--- @meta

--- Description
local hide_self = {}

--- Description
--- @class hide_self.Cls
hide_self.Cls = {}

--- Description
--- @param x integer
--- @overload fun(self: hide_self.Cls, x: integer, y: integer)
function hide_self.Cls:method(x) end

--- Description
--- !doctype classmethod
function hide_self.Cls:classmethod() end

--- Description
--- @param x integer
function hide_self.Cls.staticmethod(x) end

--- Description
--- @param self hide_self.Cls
--- @param x integer
function hide_self.Cls.dotMethod(self, x) end

--- Description
--- @class hide_self.DocOption
hide_self.DocOption = {}

--- Description
--- @doc hide-self
--- @param x integer
function hide_self.DocOption:method(x) end

--- Description
--- @class hide_self.Negated
hide_self.Negated = {}

--- Description
--- @param x integer
function hide_self.Negated:method(x) end

--- Description
--- @class hide_self.Plain
hide_self.Plain = {}

--- Description
--- @param x integer
function hide_self.Plain:method(x) end

return hide_self
