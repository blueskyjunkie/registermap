Canonical names
===============

Each element in the register map has a "canonical name" reflecting the hierarchy of the element. Global elements have
no hiearchy and their canonical name is exactly the same as the element name.

.. code-block:: python

   myMap = RegisterMap()
   myModule = myMap.add_module( 'myModule' )

   assert myModule.canonicalId == 'myModule'

   myRegister = myModule.addRegister( 'myRegister' )

   assert myRegister.canonicalId == 'myModule.myRegister'

   myLocalField = myRegister.addField( 'myField', [0,4] )

   assert myField.canonicalId == 'myModule.myRegister.myField'

   myGlobalField = myRegister.addField( 'myGlobalField', [6, 9] )

   assert myGlobalField.canonicalId == 'myGlobalField'

Canonical names are unique within the register map so they can be used to index elements.

.. code-block:: python

   assert myMap[ 'element' ][ 'myModule.myRegister' ] == myRegister

   assert myMap[ 'element' ][ 'myGlobalField' ] == myGlobalField

Note that modules and global fields are all at the top of the hierarchy. The names are searched in order of fields
first, then modules, so care must be taken when selecting global names.

.. code-block:: python

   newModule = myMap.add_module( 'myGlobalName' )

   newGlobalField = myRegister.addField( 'myGlobalName', [0, 5], isGlobal = True )

   assert myMap[ 'element' ][ 'myGlobalName' ] == newGlobalField
   assert myMap[ 'element' ][ 'myGlobalName' ] != newModule

Canonical names vs. structured names
------------------------------------

A canonical name (``canonicalId`` above) is **derived** from an element's current, user-chosen
``name`` and its position in the hierarchy. It changes whenever you rename the element or move it,
which is exactly what makes it convenient for indexing (``myMap['element']['myModule.myRegister']``)
and for reading in generated code, error messages, and hand-edited YAML — it's meant to be
human-meaningful and is always safe to type by hand.

Internally, the register map's newer data model (``registermap.core.io_model``) also assigns every
module, register, and field a second, unrelated identifier: a ``structured_name``, shaped like
``m0``, ``m0.r1``, or ``m0.r1.f2``. Unlike a canonical name, a ``structured_name`` is assigned once
when the element is created and **never changes**, even if the element is later renamed. Internal
cross-references between elements (a field's parent register, a bitmap's destination field) are
recorded using ``structured_name``, not the element's current name, so those references keep
resolving correctly across a rename without anyone needing to go and update every reference to the
renamed element by hand.

``structured_name`` is internal plumbing, not part of the public Python API — you won't construct
or read one directly, and it isn't a substitute for ``canonicalId`` anywhere user-facing. As of this
writing it also doesn't yet appear in the YAML format produced by ``registermap.load``/``save``
(see :doc:`getting-started-using-yaml`) — that format still uses name-derived values such as
``parent`` and ``destinationId``, exactly as shown above. If you do encounter a ``structured_name``
field in a YAML file (for example one produced by newer, in-development tooling built on
``core.io_model``), treat it as an opaque, permanent identifier: leave it alone when you rename an
element, and don't hand-edit it to "fix up" a rename — the whole point is that it doesn't need
fixing up.
