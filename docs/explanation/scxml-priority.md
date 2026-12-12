# SCXML priority: which row wins

A tick can enable several rows at once. SCXML picks exactly one, by a fixed rule. If you remember one page about
writing machines, make it this one.

```mermaid
flowchart TD
  tick([a tick in one leaf state]) --> own{"leaf's own rows:<br/>event matches and cond true?"}
  own -- yes, first in file order --> taken([that row is taken])
  own -- no --> box{"its box's rows"}
  box -- yes --> taken
  box -- no --> outer{"the next box out, and so on"}
  outer -- yes --> taken
  outer -- no --> stay([no row: the state stays])
```

## The rule

For a machine that is in one leaf state, on one event:

1. **The leaf's own rows come first, then its box's, then the box's box's**, outwards. A more specific row beats a
   more general one.
2. **Inside one state, rows go in document order.** The order of the `<transition>` lines in the file is the order of
   priority.
3. **The first row whose `event` matches and whose `cond` is true is taken.** The others are not looked at.

`Machine.explain(state, inputs)` follows exactly this and returns the row; `Machine.edges()` checks it against the
engine on every input combination, so if the two ever disagree it raises instead of drawing a wrong picture.

## In practice: rows are an ordered list of "unless"

```xml
<state id="part">
  <transition event="tick" cond="not driver_answered"             target="unreachable"/>   <!-- 1 -->
  <transition event="tick" cond="error"                           target="read_failed"/>   <!-- 2 -->
  <transition event="tick" cond="not control_enabled"             target="disabled"/>      <!-- 3 -->
  <transition event="tick"                                        target="ready"/>         <!-- 4: otherwise -->
</state>
```

Read it as: *unreachable, unless it answers; if it answers, read_failed, if the read errored; ...; otherwise ready.*
Put the condition that must dominate first. A row with no `cond` is "otherwise" and goes last (anything after it
never runs). Rows that look redundant are usually ordering: row 3 does not need `and not error` because row 2 already
took every errored tick.

Because order is meaning, a reordered file is a different machine. Write a `<!-- WHY -->` on each row and keep it
true.

## Where the row is written matters

A row on a **box** applies from every state inside it. That is how one table covers a whole part: the rows sit on the
outer state and the states inside are only places to be.

```xml
<state id="part">                      <!-- these rows apply from every state inside `part` -->
  <transition event="tick" cond="error" target="read_failed"/>
  <state id="operational">
    <transition event="tick" cond="hot" target="derated"/>   <!-- only from inside `operational`; beats the row above -->
    ...
```

From a leaf inside `operational`, `hot` is looked at before `error`, because it is nearer. That is rule 1.

## `In('x')`

`In('x')` is true while the machine is inside state or box `x`. Used as a `cond`, it makes a row fire only after the
machine was already there:

```xml
<transition event="tick" cond="In('offline')" target="restarting"/>
```

Because rows above it have already caught "still offline", reaching this row while in `offline` means *the part came
back*: go to `restarting`, not straight to `ready`. The `rules` [drawing](the-three-drawings.md) starts such an arrow
at the state it names, not at the box's "any state" note, so the picture shows where it can fire.

## Events and a row with none

`step` fires one event, `"tick"` unless you pass another, and only rows with that `event` are candidates. Every
row needs an `event`: a row without one is an SCXML *eventless* transition, which the engine would fire on its own
after any event (so one step could take several rows), and `load_machine` refuses it. An event with no row at all changes nothing:

```python
door.step("open", event="kick")   # "open"
```
