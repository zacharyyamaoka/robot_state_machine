# robot-state-machine

<!-- WHY a hero (Zach, 2026-12-10: "a hero video/image/diagram on each home page that really at a glance tells you what
you want to see"). Default: the system diagram. Replace with a short video or image of the real thing when there is
one: <figure class="hero" markdown>![what it shows](assets/hero.png)<figcaption>…</figcaption></figure>
(assets/hero.png is the README's hero: the first gallery example's first figure, refreshed on every docs build). -->
<div class="hero" markdown>

--8<-- "docs/explanation/system.md:diagram"

</div>

--8<-- "README.md:overview"

The state-machine tool, the sibling of robot_bt: it loads, steps, checks and draws W3C SCXML state machines on the stock python-statemachine engine. It holds no robot's machines; each component ships its own (robot_components' part status is the first).

## Quick start

A machine is a W3C SCXML document: its `<data>` are the inputs, its `<transition>` rows (first enabled one wins) choose
the next state. `step` is a pure function: the state string is the machine's whole memory, so the caller keeps it.

--8<-- "README.md:quickstart"

A component drops its machine into its cell the same way: robot_components' part status is
[`machines/part_status.scxml`](https://github.com/zacharyyamaoka/robot_components/blob/main/src/robot_components/machines/part_status.scxml),
stepped on `tick` once per component step.

## Scope

--8<-- "docs/explanation/scope.md:scope"

[More on scope](explanation/scope.md) · [the contract](explanation/contract.md)

## Built on

--8<-- "README.md:built-on"

## Used by

--8<-- "README.md:used-by"

## Where to go next

<!-- WHY here, not in the README (Zach, 2026-12-11: "really slim it down... most of the stuff should be in the
documentation"): the docs map is for someone already on the docs site. -->
| | |
|---|---|
| [Tutorial](tutorial/index.md) | learn it by doing, simple → complex (the [gallery](gallery/index.md), in order) |
| [How-to](how-to/index.md) | recipes for one goal each |
| [Reference](reference/index.md) | the API, generated from the code |
| [Explanation](explanation/index.md) | why: the [scope](explanation/scope.md), the [contract](explanation/contract.md), the [decisions](peps/index.md) |
