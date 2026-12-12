# Domain model

The types this package speaks, with their fields and functions: first as Python stubs (what you'd type
to use them; bodies are `...`), then as blocks. Both are drawn
from the code on every docs build (`tools/mkdocs_hooks/domain_model.py`), so they can't drift. Arrows: `<|--` the
other type is a kind of this one, `-->` a field holds the other type, `..>` a function or method returns it.

- **`Machine`** is a loaded, checked SCXML file. It is read-only data (`states`, `inputs`, `transitions`, ...) plus the
  methods that answer questions about it: `step`, `explain`, `edges`, `check`, `box_of`, `to_dot`.
- **`Transition`** is one `<transition>` row exactly as written: which state it sits on, its event, its `cond`, where
  it goes, and `order` (its position in the file, which is its priority). `explain` returns one; `edges` returns
  tuples of them.
- **`load_machine`** is how a `Machine` is born; there is no other constructor.
- The state a machine is *in* is deliberately not a type: it is a plain string you keep ([why](why-pure.md)).

<!-- domain-model — generated from the public API (Griffe) at build time -->
