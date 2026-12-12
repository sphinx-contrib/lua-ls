Hide self
=========

.. container:: regression

   .. lua:method:: HideSelf.method(self, x: integer): string
      :hide-self:

   .. lua:method:: HideSelf.typedSelf(self: HideSelf, x: integer)
      :hide-self:

   .. lua:method:: HideSelf.onlySelf(self)
      :hide-self:

   .. lua:method:: HideSelf.noSelf(x: integer)
      :hide-self:

   .. lua:method:: HideSelf.selfNotFirst(x: integer, self)
      :hide-self:

   .. lua:method:: HideSelf.overloads(self, x: integer)
                   HideSelf.overloads(self, x: integer, y: integer)
      :hide-self:

   .. lua:classmethod:: HideSelf.classmethod(self, x: integer)
      :hide-self:

   .. lua:staticmethod:: HideSelf.staticmethod(self, x: integer)
      :hide-self:

   .. lua:function:: HideSelf.func(self, x: integer)
      :hide-self:

   .. lua:method:: HideSelf.paramDoc(self, x: integer)
      :hide-self:

      :param self: Explicit self docs.
      :param x: X docs.

   .. lua:method:: HideSelf.plain(self, x: integer)

   .. lua:method:: HideSelf.negated(self, x: integer)
      :no-hide-self:
