# VFX Node = node-group data-block (Blender ID / Single User), 2026-12-07

## Goal
Ctrl+G groups, shared whole-effect VFX Nodes and "copy a group" become **one concept**: a VFX Node is a tree with an ID in
`proj["vfx_nodes"]`; a group node in a graph only points at it (`node["vfx"] = vid`). Copying the group node shares the tree
(user count +1); right-click 設為獨立 deep-copies the tree under a new ID and rebinds that one node (Blender: Make Single User).

## Before
* A group = a GROUP node + its members in the *same flat graph* (`member["group"] = gid`), group node holds `inputs` (`to` = member sockets) and `outputs` (`from` = member). Params of members are `e["params"]["<member>.<p>"]`, sources `e["sources"][member]`. `nodegraph.flatten()` drops group nodes and rewires. Groups cannot be copied (`copy_nodes` skips GROUP).
* A whole-effect VFX Node = `proj["vfx_nodes"][vid] = {id, name, graph, sources, params, folder?}`; effects carry `e["vfx"]`, `e["graph"]`/`e["sources"]` are the *same object* as the node's (`_share_vfx`), `sync_vfx` runs after every `History.do` for effects in `edit.TOUCHED`.

## After
Two forms of a record in `vfx_nodes`, same list, same folders/rename/delete/tabs code:
* effect form (unchanged): graph with INPUT/OUTPUT, used by `e["vfx"]`.
* **group form**: `{"id","name","group": true,"graph":{nodes,links} (tree-local ids),"sources","params":{"<local>.<p>": v},"inputs":[…],"outputs":[…]}` – `inputs/outputs` are the old group interface (local ids). Nested group nodes inside the tree are bound group nodes too (pointer only; their members are not stored).

A **bound group node** in a graph (`{"type":"group","vfx":vid,"label","x","y","inputs","outputs"}`) is an *instance*. For the evaluator, the editor and every `edit.*` function the instance stays physically expanded in the parent graph exactly as groups are today: members `"<gid>/<local>"` tagged `group=<gid>` (nested: `"<gid>/<h>/<x>"`), params `"<gid>/<local>.<p>"`, sources likewise. So `flatten`, the editor's enter/exit (`level`), the `param_key` machinery and keyframes work unchanged. The expansion is a **runtime cache** of the tree:
* `project.materialise(graph, params, sources, gid)`: replace the instance's members by the tree's (recursively for nested trees, cycle-guarded), refresh the group node's `inputs/outputs`, keep links to the group's sockets that still exist.
* `project.extract(graph, params, sources, gid)`: read the instance back into tree form (strip prefix; tolerant of ids without prefix), excluding members of nested bound groups.
* **Save** (`detached`) writes graphs without the members of bound groups (and their sources and non-interface params): only the pointer. **Load / undo** (`link`) materialises everything from `vfx_nodes`.
* **After an edit** (`sync_vfx`, extended): for every touched effect (`_effect` now records every node effect), extract each bound group, deepest first; when an instance differs from its tree the tree is updated (when several instances of one tree are in the effect, the one that differs is the edited one), then every other instance of that tree in the project (clips, compounds, nested trees) is re-materialised. Re-materialising never renames the edited instance, so editor selection survives.

### Parameters
Internals' values are shared (Blender: the tree's inner nodes belong to the tree), propagated through the tree's `params`, as `sync_vfx` already does for VFX Node start values. Exception: a member param fed by a group *input* socket (`param:` socket as a target of an interface input) is the **interface value**: each instance keeps its own; the tree's value is only the start for a new instance.

### Conversion (old projects)
`project.convert_groups(p)` in `link()`/load: each GROUP node without `vfx` (deepest first) whose members hold no PARAMS/VIEWER node becomes a tree: name = group label, new id (`new_vfx_id`), members renamed to the prefixed form, group node gets `vfx`. Groups containing PARAMS/VIEWER stay local (legacy local group, still evaluated and editable, just not shared). Old shared whole-effect VFX Nodes untouched. Done on every load (idempotent), so no `version` field exists to bump: project.py has no version number, `legacy_*` migrations run in `link()` (checked below); the conversion is one way because saving writes only pointers.

### Copy / paste / duplicate
* `nodegraph.pack` / `duplicate` / `paste` now carry bound group nodes (not their members); the clipboard also carries the trees (`data["trees"]`, deep copies). Paste/duplicate creates a new group node with the **same vid** → shared, user count +1. Pasting into another project: `adopt` (below).
* Copy clip / effect / compound copies the dicts: pointer copied → shared. Cross-project: `link()` finds a vid that is missing or different → `adopt`.
* **`adopt(p, tree_or_instance)`**: same id + equal content → reuse; id missing → add under that id; id taken by different content → new id (name `<name>.001`), rebind. Content equality ignores interface-param values.
* **設為獨立** (`edit.single_user_group`): new record = deepcopy of the tree, new id, name `<name>.001` (next free), only this node rebound; nested trees stay shared (as in Blender). Entry in the node right-click menu (`node_menu_actions`) when users > 1.
* Delete group node (X) / ungroup (Ctrl+Alt+G): the tree stays in the list (orphan, Blender-like and the list's existing behaviour: removing the last use of a whole-effect VFX Node does not delete it). Ungroup renames members back to short ids.
* `delete_vfx_node` (list): instances lose `vfx` and stay as local expanded groups (same as whole-effect nodes becoming copies today).
* Cycles: a tree may not contain itself directly or through nested trees: Ctrl+G inside a bound group never can (new tree), but paste/duplicate/adopt check `would_cycle(p, host_vid, vid)`; refused with a status message (`EditError`).

### Library (.kcfx, presets, compounds)
Library items keep the materialised members with the `vfx` pointer (not stripped) – they are self-contained; loading runs `adopt` per group node, so ids never collide and content is merged. `inline_vfx` for stored compounds: whole-effect nodes are inlined as before; bound groups keep pointer + members.

### UI
* User count: badge "N" on a bound group node when N>1 and in the VFX Node list ("名字 ×N").
* Entering a group: unchanged (`level`). Tab/list: a group-form record gets a tab (`tab_key` "vfx:<vid>") opening its first user and entering the level; orphans open nothing. Rename of the VFX Node renames the record (group node labels follow when they equal the old name).
* Ctrl+G now creates the tree (`make_group` then `bind_group`).

### Undo / History
Snapshots are `dumps(detached)` (pointers only) restored through `link()` (materialise) → undo restores trees and instances together. `edit.TOUCHED` gets every node effect, so the sync runs after any graph edit.

### Risks
* Member id renaming at Ctrl+G invalidates selected ids (we reselect the group node).
* Re-materialisation drops other instances' un-synced edits: only effects in `TOUCHED` are read back.
* Keyframes on shared internals are shared by every user.
* Per-instance interface values have no widget on the group node (set by entering the group).
