Signature annotations
=====================

.. container:: regression

   .. lua:function:: foo(a, b)
                     foo(a, b, c) --(before v1.2.3)

   .. lua:function:: bar(s: "--") -> integer -- since v2

   .. lua:function:: long(first_parameter: integer, second_parameter: string, third_parameter: boolean) -> integer --(before v1.2.3)

   .. lua:function:: emptyAnnotation(a) --

   .. lua:data:: value: integer --(deprecated)

   .. lua:class:: Cls: Base --(since v2)

   .. lua:class:: Ctor(a: integer) --(before v1.2.3)

   .. lua:alias:: Alias = integer | string --(since v2)

   .. lua:table:: tbl --(since v2)
