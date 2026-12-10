"""English of the guides of the 剪輯 section and the overview (wikidata.GUIDES); wikidata_en.py puts them together with the others."""

GUIDES_EDIT = {
    "guide:overview": ("Getting to know KiaseCut", """<h1>Getting to know KiaseCut</h1>
<p>KiaseCut is a video editor: you arrange videos, pictures, sound and text on the <b>timeline</b>, place them in the <b>preview</b>, add <b>effects</b>, and finally <b>export</b> a video.
Here is what each part does, to give you the whole picture first; the details are on the other pages.</p>
<h3>Projects</h3>
<ul>
<li>When KiaseCut starts without a project, you see the <b>project manager</b> first: each project is a card, and you can search, sort them into folders, duplicate, move and delete them. It is also in the File menu (Ctrl+Shift+O).</li>
<li>Each project is in its own project folder; Ctrl+S saves.</li>
<li>A project can have <b>several timelines</b> (the tabs above the timeline); they share the same media and compounds.</li>
</ul>
<h3>The panels on screen</h3>
<p>Every panel can be dragged around or floated as a window of its own (double-click its title), and a closed one can be opened again from the Window menu. An arrangement is called a <b>layout</b>; the tabs at the right of the menu bar switch between them, and "+" saves the current arrangement as a new one.</p>
<table border="1" cellspacing="0" cellpadding="4">
<tr><th>Panel</th><th>What it does</th></tr>
<tr><td colspan="2">The panels you browse are divided by <b>kind</b>, and at the top of each you can switch between "This project / My Library / Built-in": This project is what is in this project, My Library is your own folder (usable in every project), and Built-in is what comes with KiaseCut.</td></tr>
<tr><td>Media</td><td>Videos, pictures and sound. This project: imported files (can be put in folders); My Library: the videos, pictures and sound effects you keep in the Library. Drag onto the timeline, or double-click to add at the playhead.</td></tr>
<tr><td>Basic objects</td><td>Built-in: solid colors, gradients, shapes, text styles, Audio Visualizers and particles; My Library: the text styles you saved.</td></tr>
<tr><td>VFX</td><td>Effects. Built-in: the list of effects; This project: shared node effects (VFX Nodes); My Library: your own filters (.glsl) and effect presets. Drag one onto a clip to add it.</td></tr>
<tr><td>Compound</td><td>The compounds and timelines of the project; the panel only appears when there are some.</td></tr>
<tr><td>Preview</td><td>Shows the result. Click, drag, scale and rotate clips right here.</td></tr>
<tr><td>Properties</td><td>Every value of the selected clip: position, scale, opacity, blend mode and so on. Each has a ◆ beside it for keyframes.</td></tr>
<tr><td>Effects</td><td>The effects on the selected clip and their parameters.</td></tr>
<tr><td>Mask, Beats, Subtitles</td><td>Only there for the clips they apply to: masks, beat alignment and editing subtitles in batch.</td></tr>
<tr><td>Keyframe curves</td><td>Adjust how values change between keyframes with a curve editor.</td></tr>
<tr><td>Global parameters</td><td>Parameters you define yourself (numbers, colors, text, fonts and so on) that can be bound to clips' parameters and adjusted in one place. See "[[guide:driven|Beats, LFOs and global parameters]]".</td></tr>
<tr><td>Nodes</td><td>The node editor: build your own effects from nodes. See "[[sec:nodes|Nodes]]".</td></tr>
<tr><td>Timeline</td><td>Tracks and clips.</td></tr>
</table>
<h3>Words to tell apart</h3>
<ul>
<li><b>Clip</b>: a block on the timeline; it can be a video, picture, sound, text, built-in object or compound.</li>
<li><b>Compound</b>: a group of clips wrapped into one clip that can be reused; change what is inside and every place that uses it changes too.</li>
<li><b>Still clip</b>: a picture made in an editor by stacking layers, as in Photoshop.</li>
<li><b>Component</b>: a compound with parameters (a title, transition or subtitle bar) that you fill in each time you use it.</li>
<li><b>Effect</b>: processing applied to a clip, such as blur or grading. Each effect is really a small GPU program (a filter); a <b>node effect</b> is one built from nodes.</li>
<li><b>VFX Node</b>: one node effect shared by several clips. The project's VFX Node list can have folders (right-click ▸ New folder; drag into one, or right-click ▸ Move to folder).</li>
</ul>
<h3>Where to start</h3>
<ul>
<li>[[guide:controls|Controls at a glance]]: the middle button, the wheel, Ctrl / Shift / Alt and the common shortcuts. These habits work in every view, so reading this page first saves the most time.</li>
<li>[[sec:edit|Editing]]: projects and media, the timeline, the preview and compounds.</li>
<li>[[sec:fx|Effects]]: adding effects, keyframes, the list of effects and writing your own filters.</li>
<li>[[sec:nodes|Nodes]]: building your own effects from nodes.</li>
</ul>
<p>Each of the three sections starts from the beginning, so read whichever you want to learn first.</p>"""),

    "guide:controls": ("Controls at a glance: mouse and shortcuts", """<h1>Controls at a glance: mouse and shortcuts</h1>
<p>Most of KiaseCut's habits are Blender's: <b>the left button does things, the middle button moves the view, the right button opens menus, and the wheel zooms or scrolls</b>; Ctrl, Shift and Alt change what these mean. Remember these and they work in almost every view.</p>
<h3>Whose habits: a rule for each area</h3>
<p>KiaseCut borrows habits from several programs. Each area follows one of them, and where they clash this table decides:</p>
<table border="1" cellspacing="0" cellpadding="4">
<tr><th>Where</th><th>Follows</th><th>Examples</th></tr>
<tr><td>Objects and views: preview, node editor, curve editor, middle button, right-click menus</td><td>Blender</td><td>G / R / S to grab, rotate and scale; Shift+A adds a node; Tab goes in and out of groups and compounds; middle-drag moves the view</td></tr>
<tr><td>The mouse on the timeline</td><td>FL Studio</td><td>The wheel scrolls the tracks, Ctrl+wheel zooms time, right-drag selects a stretch of time (in and out points)</td></tr>
<tr><td>Keys for editing actions</td><td>Premiere / CapCut</td><td>Ctrl+B split, Q / W trim, I / O in and out points, ↑ / ↓ edit points, N snapping</td></tr>
</table>
<p>These are also the same everywhere:</p>
<ul>
<li><b>Shift+wheel</b> always scrolls sideways.</li>
<li><b>Esc</b> leaves what you are doing and keeps what you made (a pen path, text typed on the preview, going up out of a compound). Only in the middle of a drag, a grab (G) or pulling a wire does Esc cancel and put things back. While typing in a number field, Esc throws away what you typed.</li>
<li><b>Ctrl+D</b> deselects; with nothing to deselect it clears the in and out points. <b>Shift+D</b> duplicates.</li>
</ul>
<h3>What the three buttons do</h3>
<table border="1" cellspacing="0" cellpadding="4">
<tr><th>Button</th><th>Normally</th></tr>
<tr><td>Left</td><td>Select, drag, pull wires, scale by a corner; holding and dragging on a number field changes the value</td></tr>
<tr><td>Middle (press the wheel)</td><td>Hold and drag to <b>move the view</b> (a hand cursor); Ctrl+middle-drag zooms</td></tr>
<tr><td>Right</td><td>Opens a menu on clips, tracks, nodes or empty space; holding it and dragging on the timeline selects a stretch of time (from the in point to the out point)</td></tr>
<tr><td>Wheel</td><td>Depends on the view: scrolls up and down on the timeline, zooms in the preview and node editor (table below)</td></tr>
</table>
<h3>The wheel and middle button in each view</h3>
<table border="1" cellspacing="0" cellpadding="4">
<tr><th>View</th><th>Wheel</th><th>Shift+wheel</th><th>Ctrl+wheel</th><th>Alt+wheel</th><th>Middle-drag</th><th>Ctrl+middle-drag</th></tr>
<tr><td>Timeline</td><td>Scroll tracks up and down</td><td>Scroll sideways</td><td>Zoom time (around the cursor)</td><td>Change the height of all tracks</td><td>Move the view</td><td>Zoom</td></tr>
<tr><td>Preview</td><td>Zoom (around the cursor)</td><td>—</td><td>—</td><td>—</td><td>Move the picture</td><td>Drag up and down to zoom</td></tr>
<tr><td>Node editor</td><td>Zoom (around the cursor)</td><td>Scroll sideways</td><td>Scroll up and down</td><td>Over a curve inside a node: zooms that curve</td><td>Move the view (Alt+middle: move the preview picture behind)</td><td>—</td></tr>
<tr><td>Curve editor</td><td>Scroll up and down</td><td>Scroll sideways</td><td>Zoom time</td><td>Zoom values</td><td>Move the view</td><td>Zoom</td></tr>
</table>
<p>Touchpad: sliding two fingers moves the view, and pinching zooms (preview and node editor).</p>
<h3>Anywhere that scrolls: middle-drag</h3>
<p>In panels, lists, text boxes and dialogs, whenever the content does not fit, hold the middle button and drag to pull it across; no need to find a scroll bar. When you reach an edge the cursor carries on from the other side, so you never stop for lack of room to move; on release the cursor goes back where it was.</p>
<h3>Number fields</h3>
<ul>
<li><b>Hold and drag up or down</b>: changes the value (one step every 2 pixels). At the edge of the window the cursor jumps to the other side, so you can keep dragging.</li>
<li><b>Click (without dragging)</b>: type a number, Enter to confirm, Esc to cancel.</li>
<li>While dragging, hold <b>Shift</b> for steps a tenth the size (fine), <b>Ctrl</b> for ten times (coarse), or <b>Alt</b> to go past the slider's suggested range (typed numbers too).</li>
<li>The wheel does not change number fields, so scrolling a panel never changes a value by accident.</li>
<li>The ◆ beside a field is for keyframes (see "[[guide:keyframes|Keyframes]]").</li>
</ul>
<h3>Glide</h3>
<p>After scrolling or zooming with the wheel, or letting go of a middle-drag, the view does not stop dead but <b>glides a little further</b> (a touchpad already follows your fingers, so nothing is added there). How long it glides can be changed in File ▸ Settings (Ctrl+,), under "Glide settings".</p>
<ul>
<li>The value is a percentage: <b>100%</b> is the default (one wheel notch settles in about 0.2 s); <b>0%</b> is no glide and everything arrives at once; larger glides longer (up to 400%).</li>
<li>"Global" sets one value for everything; "Separate" lets you set each on its own: general scrolling (panels, lists), timeline scrolling, timeline zoom (the Keyframes panel's time follows these two as well), preview zoom, node editor zoom and releasing a middle-drag.</li>
<li>If zooming or scrolling feels floaty, turn it down; for Blender's crisp notch-by-notch feel, set 0%.</li>
</ul>
<h3>What Ctrl, Shift and Alt do</h3>
<table border="1" cellspacing="0" cellpadding="4">
<tr><th>Hold</th><th>While dragging or scaling</th><th>While clicking</th></tr>
<tr><td>Ctrl</td><td>No snapping for now (the other way round in the node editor: Ctrl switches grid snapping for the moment)</td><td>Add to / remove from the selection</td></tr>
<tr><td>Shift</td><td>Keeps proportions when scaling; rotates in steps of 15°; fine steps in number fields</td><td>Add to / remove from the selection</td></tr>
<tr><td>Alt</td><td>Dragging a clip duplicates it; scaling is about the center</td><td>—</td></tr>
</table>
<h3>Common shortcuts</h3>
<p>These are the most used ones. Each command in the menus also shows its key; look there when you cannot find one.</p>
<p>All of these keys can be changed: Settings (Ctrl+,) ▸ Shortcuts, modelled on Premiere's Keyboard Shortcuts window. The list shows every command by group (the menus', and the keys of the preview, the timeline and the node editor), and can be searched by command name or by key. Pick a command, press "Add shortcut" and then the combination you want; a command can have several keys, "Remove" takes one away and "Reset to default" goes back to the default keys. If the key is already another command's in the same place you are asked whether to reassign it (the old command then loses it). The built-in "Default" set cannot be changed: the first change asks which set of your own to save it in. Sets can be saved as, duplicated, renamed and deleted, and exported to a file or imported from one (commands the file has that this program does not know are skipped). OK applies them at once, and the menus show the new keys. Esc / Enter while dragging, X / Y and typed numbers during a grab (G), and mouse actions with a modifier are not changed here.</p>
<p>The colours of the whole program can be changed too: Settings ▸ Theme. The list shows every colour by area (backgrounds, text, accent and status, timeline, node editor, preview); pick one and press "Pick a colour…" (alpha is allowed), and the whole program changes at once; Cancel puts everything back. "Reset to default" puts the colour back to its default value, and the accent also has "Use the system's". The built-in "Default" cannot be changed: the first change asks for the name of a theme of your own to make from it. Themes can be saved as new ones, duplicated, renamed and deleted, and exported to a file or imported from one (colours it does not know are skipped; a malformed file is refused with the reason). The colours of clips and tracks, the data-type colours of nodes, the meter and the waveforms carry meaning and are not part of a theme.</p>
<p>To see whether the graphics card is used: Settings ▸ System lists, under "In use", the card the preview and the filters and export really draw on (the OpenGL name, vendor and version; shown once the preview has drawn, or after pressing Test), and the hardware encoders ffmpeg offers (NVENC, QSV, VAAPI, AMF). A name like llvmpipe or Microsoft Basic Render Driver means the CPU draws, and an orange warning appears (common reasons: no graphics driver, a remote desktop, a virtual machine). On a laptop with two cards, Windows often gives programs it has no setting for the built-in card; use the "Graphics card" list on the same page: on Linux choose, press OK and open the program again (it uses the PRIME environment variables; variables you set yourself win); on Windows choose, press "Apply to Windows" - this writes the Graphics settings preference of this program (python.exe or kiasecut.exe) - and open the program again (or add it yourself in Windows Settings ▸ System ▸ Display ▸ Graphics). "Auto" changes nothing at all.</p>
<p>Space (play / pause), Ctrl+S, Ctrl+Z / Ctrl+Y (Ctrl+Shift+Z), F (fullscreen preview) and F1 work everywhere in the program, including floating panels and the fullscreen preview. Only when the text being typed in a field has an undo of its own does Ctrl+Z go to that field first.</p>
<table border="1" cellspacing="0" cellpadding="4">
<tr><th>Group</th><th>Keys</th><th>What they do</th></tr>
<tr><td rowspan="5">File</td><td>Ctrl+N / Ctrl+O</td><td>New project / open project</td></tr>
<tr><td>Ctrl+S / Ctrl+Shift+S</td><td>Save / save as</td></tr>
<tr><td>Ctrl+Shift+O</td><td>Project manager</td></tr>
<tr><td>Ctrl+Shift+I</td><td>Import media</td></tr>
<tr><td>Ctrl+E / Ctrl+Shift+E</td><td>Export video / export the current frame</td></tr>
<tr><td rowspan="9">Edit</td><td>Ctrl+Z / Ctrl+Y</td><td>Undo / redo (touch: tap with two fingers to undo, three to redo)</td></tr>
<tr><td>Ctrl+C / Ctrl+X / Ctrl+V</td><td>Copy / cut / paste</td></tr>
<tr><td>Ctrl+Shift+V</td><td>Paste linked: the pasted group shares its content with the original (in the static compound editor a plain paste makes an independent one). When the clipboard holds an SVG, Ctrl+V asks "plain text or vector picture" (tick Don't ask again to keep the choice); after that Ctrl+V pastes the kept kind and Ctrl+Shift+V the other; the Edit menu also has Paste vector and Paste as text, which ask nothing</td></tr>
<tr><td>Shift+D</td><td>Duplicate</td></tr>
<tr><td>Delete (or X)</td><td>Delete; with Shift, ripple delete (later clips close the gap)</td></tr>
<tr><td>Ctrl+B</td><td>Split at the playhead</td></tr>
<tr><td>Q / W</td><td>Ripple trim: delete the part before / after the playhead and close the gap in later clips</td></tr>
<tr><td>Shift+Q / Shift+W</td><td>Trim the part before / after the playhead without closing gaps</td></tr>
<tr><td>Ctrl+↑ / Ctrl+↓</td><td>Move the selected clips to the track above / below</td></tr>
<tr><td>Ctrl+G / Ctrl+Shift+G / Alt+G</td><td>Group / ungroup / make a compound</td></tr>
<tr><td rowspan="6">Playing and moving</td><td>Space</td><td>Play / pause</td></tr>
<tr><td>← / → (Shift: one second)</td><td>Back / forward one frame</td></tr>
<tr><td>↑ / ↓</td><td>Previous / next edit point</td></tr>
<tr><td>Alt+← / Alt+→</td><td>Previous / next keyframe</td></tr>
<tr><td>I / O / Alt+X</td><td>Mark in point / out point / clear them (a right-drag also sets in and out points)</td></tr>
<tr><td>M</td><td>Put a timeline marker at the playhead</td></tr>
<tr><td rowspan="6">View</td><td>N</td><td>Auto snap on / off</td></tr>
<tr><td>Ctrl++ / Ctrl+- / Shift+Z</td><td>Zoom the timeline in / out / to fit</td></tr>
<tr><td>F</td><td>Fullscreen preview</td></tr>
<tr><td>Esc</td><td>Leave the current compound and go up one level</td></tr>
<tr><td>Tab</td><td>With the mouse over the timeline or preview: enter the selected compound; for a group, expand / collapse it; with nothing selected, go up</td></tr>
<tr><td>Ctrl+PgUp / Ctrl+PgDn</td><td>Previous / next layout</td></tr>
<tr><td rowspan="3">Other</td><td>F1</td><td>This help</td></tr>
<tr><td>F2</td><td>Rename</td></tr>
<tr><td>Ctrl+,</td><td>Settings</td></tr>
<tr><td>Node editor</td><td colspan="2">It has a set of its own (Shift+A adds a node, G grabs, Ctrl+G groups and so on); see "[[guide:editor|Using the node editor]]"</td></tr>
</table>
<p>Next page: [[guide:project|Projects and media]].</p>"""),

    "guide:editing": ("Timeline basics", """<h1>Timeline basics</h1>
<h3>Putting media on it</h3>
<ul>
<li>Drag a file from the Media panel onto the timeline, or double-click it to add it at the playhead.</li>
<li>Drag a clip to move it (also to another track of the same kind); drag a clip's edge to trim it.</li>
<li>With snapping (N) on, moving and trimming line up with the playhead, other clips' starts and ends, and keyframes; a yellow line means they are aligned.</li>
<li>Ctrl+B splits the selected clips at the playhead (with none selected, every clip under the playhead); Delete deletes.</li>
</ul>
<h3>Common keys</h3>
<p>All the shortcuts and mouse actions are in "[[guide:controls|Controls at a glance]]".</p>
<table border="1" cellspacing="0" cellpadding="4">
<tr><th>Key</th><th>What it does</th></tr>
<tr><td>Space</td><td>Play / pause</td></tr>
<tr><td>← →</td><td>Forward and back one frame; Home / End jump to the start and end</td></tr>
<tr><td>Ctrl+B</td><td>Split</td></tr>
<tr><td>Delete</td><td>Delete the selected clips</td></tr>
<tr><td>Ctrl+Z / Ctrl+Y</td><td>Undo / redo</td></tr>
<tr><td>Ctrl+S / Ctrl+E</td><td>Save / export</td></tr>
<tr><td>Ctrl+T</td><td>Add text</td></tr>
<tr><td>N</td><td>Snapping on / off</td></tr>
<tr><td>I / O</td><td>Mark the in and out points at the playhead; right-dragging on the timeline also selects a stretch of time, and playback loops there</td></tr>
<tr><td>M</td><td>Put a marker at the playhead</td></tr>
<tr><td>Ctrl+A / Ctrl+D</td><td>Select all / deselect (with nothing selected: clear the in and out points)</td></tr>
<tr><td>Shift+D</td><td>Duplicate the selected clips</td></tr>
<tr><td>Ctrl+G</td><td>Group the selected picture clips (Ctrl+Shift+G ungroups)</td></tr>
<tr><td>G</td><td>Grab and move, as in Blender (works on the timeline, preview and node editor)</td></tr>
<tr><td>P</td><td>(Mouse over the preview) Pen tool: click for a corner point, drag for a smooth point, click the first point to close, Enter to finish; double-click a path clip to edit its points</td></tr>
<tr><td>Properties › Follow path / Text on path</td><td>Pick a shape or pen path clip for the clip to follow; Path progress, 0–100%, can be keyframed, with a distance from the path, Loop and Reverse. A text clip is instead laid out along the path, keyframing Text start slides the text, and there are modes for letter shape, spacing, what is past the ends and line position (the path clip can be put on a reference track so it is not shown)</td></tr>
<tr><td>Right-click on the preview</td><td>Convert to path (shapes, text), edit path, path operations, use path as mask, flip, and switches for the pen, rulers and grid lines</td></tr>
<tr><td>Edit › Path operations / Use path as mask</td><td>See "[[guide:pen|The pen and paths]]": select two or more shapes or pen paths to union, subtract, intersect or exclude them into a new path; or select a path plus the clips to cut and use the path as their mask</td></tr>
<tr><td>Arrow keys / Shift+arrow keys</td><td>(Mouse over the preview) Move the selected clips 1 / 10 pixels</td></tr>
<tr><td>Shift+H / Shift+V</td><td>(Mouse over the preview) Flip left to right / top to bottom</td></tr>
<tr><td>Alt+Shift+R</td><td>(Mouse over the preview) Open the Random transform window: the selected clips are moved, rotated and distorted at random, with ranges and a seed you set (with several clips you can force spacing), previewed live</td></tr>
<tr><td>Ctrl+R</td><td>Rulers (drag guides out of a ruler; the View menu also has grid lines and snapping); hold Alt and point at another clip to see the distance</td></tr>
<tr><td>F</td><td>Fullscreen preview</td></tr>
<tr><td>Home</td><td>After zooming or moving the preview, fit it to the window again (when zoomed in, the current percentage shows at the top left)</td></tr>
<tr><td>Shift+B</td><td>Zoom to a box: then drag out the area to enlarge on the preview; Esc cancels</td></tr>
<tr><td>F2</td><td>Rename</td></tr>
</table>
<h3>Selecting and viewing</h3>
<ul>
<li>Ctrl or Shift+click adds to or removes from the selection; drag a box from empty space to select every clip in it.</li>
<li>The wheel scrolls up and down, Shift+wheel sideways, and Ctrl+wheel zooms time; hold the middle button and drag to move the view, as in Blender.</li>
<li>In the preview, click a clip to select it and drag to move it; drag the squares at the corners and sides to scale, and the dot above to rotate. Moving snaps to the middle of the frame and to other clips; hold Ctrl to stop snapping for now, or Alt to drag out a copy.</li>
</ul>
<h3>Tracks and timelines</h3>
<ul>
<li>There are only two kinds of track: picture (V1, V2 and so on, from the bottom up) and sound (A1, A2 and so on). Video, picture, text, shape and filter clips all go on picture tracks and can be stacked on any of them. Drag the line under a track's name to change its height; Alt+wheel changes them all at once.</li>
<li>If you drag a clip onto a place that is taken, it stays at the time you put it and a new track opens beside that one (above for pictures, below for sound); while you drag, a white line shows where the new track will open.</li>
<li>A clip's start and end always fall on the project's frames (dragging, cutting and placing at the playhead alike), so exports do not drift.</li>
<li>A project can have several timelines; switch with the tabs above the timeline. "+" adds one, double-clicking renames it, and right-clicking duplicates or deletes it.</li>
<li>Right-click a clip or track to rename it or give it a color. Clips are colored by type by default.</li>
</ul>
<h3>Time selections and markers</h3>
<ul>
<li>Right-drag on the timeline to select a stretch of time: playback starts there and loops inside it, and you can export just that stretch. Alt+X clears it; with no clips selected, Ctrl+D clears it too.</li>
<li>M puts a marker at the playhead; click it to jump there, drag to move it, double-click to rename it.</li>
<li>"Precision" sets how many steps a second has while editing (the playhead, ← → and keyframes follow it); by default it follows the project's frame rate. When it is finer than the project, the playhead and keyframes can sit between two frames, while clips still start and end on the project's frames.</li>
<li>With the time base set to BPM, the ruler shows bars and beats, and dragging and the playhead snap to the beat lines (like FL's grid), more finely the further you zoom in; hold Ctrl to stop snapping for now.</li>
</ul>"""),

    "guide:project": ("Projects and media", """<h1>Projects and media</h1>
<h3>Project manager</h3>
<p>When KiaseCut starts without a project, you see the <b>project manager</b> first: each project is a card, with the most recently saved first. File ▸ Project manager (Ctrl+Shift+O) opens it too.</p>
<ul>
<li>It has a search field at the top; projects can go into folders (double-click a folder card to go in, "Up one level" to come back), and "New folder" and "New project…" are here.</li>
<li>Right-click a card to rename it, duplicate it, move it to another folder (or just drag it onto a folder card), delete it (to the Recycle Bin) or show its folder.</li>
<li>Double-click a card to open the project; "Open another project…" opens one that is not in the list.</li>
<li>Project thumbnail: File ▸ Use this frame as project thumbnail saves the frame the preview is showing.</li>
</ul>
<h3>Saving and exporting</h3>
<p>Ctrl+S saves and Ctrl+E exports a video. A project is saved in its own project folder.</p>
<h3>Media</h3>
<ul>
<li>The Media panel on the left (This project) holds imported files (Ctrl+Shift+I imports); organize them with folders and move them by dragging.</li>
<li>Drag media onto the timeline, or double-click it, to add it at the playhead.</li>
<li>SVG pictures are used like any picture; they are drawn again at the size shown, so they stay sharp when enlarged.</li>
</ul>
<h3>Basic objects</h3>
<p>The Basic objects panel (Built-in) has solid colors, gradients and basic shapes (rectangle, circle, triangle, star, heart, arrow and so on), as well as text styles, Audio Visualizers and particles (sparks, confetti / streamers, floating bokeh), with no files to import. Of the two colors at the top of the panel, the first is the fill and the second the outline.
Drag one onto the timeline or double-click to add it. With it selected, "Object settings" in Properties changes its size, color, corner radius, outline and so on, all of which can be keyframed.</p>
<h3>Dashed outlines</h3>
<p>The outline of shapes and pen paths and the outline of text both have a line style: solid, dashed, dotted or dash-dot. Dashes have a length, a gap,
an offset and ends (round or flat); a dot is as large as the outline is wide. A closed outline takes a whole number of repeats, so it shows no seam. Keyframe the offset and the dashes flow along the edge.</p>
<h3>My Library</h3>
<p>The Library is a folder for things <b>every project can use</b>: videos, pictures, sound effects, text styles, your own filters, effect presets and compounds. They are shown in the matching panels; press "My Library" on a panel (Media, Basic objects, VFX, Compound) to see them. Above are the Library's location and "Settings…".</p>
<h3>Replacing media</h3>
<p>Hold Alt and drag other media onto a clip on the timeline: the clip lights up with "Replace media", and letting go swaps in the new media. Position, length, transform, masks, effects and keyframes are all kept. With several clips selected, dropping onto one of them replaces them all.</p>
<h3>Font replacement</h3>
<p>Text uses font files. When a project moves between Windows and Linux, the other system may not have a font, so opening the project shows a window where you choose a replacement for each missing one (the program suggests one first). You can open it again later from Edit ▸ Font replacement….</p>"""),

    "guide:preview": ("Preview and properties", """<h1>Preview and properties</h1>
<p>The preview shows the result of the current frame and is the most direct place to arrange clips. The Properties panel lists every value of the selected clip.</p>
<h3>Working directly in the preview</h3>
<ul>
<li>Click a clip to select it; drag to move it. While moving, it snaps to the frame's center lines and edges, other clips' centers and edges, and equal spacing (pink marks). Hold Ctrl to stop snapping for now.</li>
<li>Drag a square at a corner or side to scale, with the opposite corner or side staying put; hold Alt to scale about the center, Ctrl to stop snapping. With width and height linked, corners keep the proportions; unlinked, corners move freely (Shift keeps the proportions) and sides change only their own direction.</li>
<li>Drag the dot above to rotate; it holds near right angles. Hold Shift for steps of 15°.</li>
<li>Dragging with Alt <b>duplicates</b>: the original stays and the copy goes where you let go.</li>
<li>Shift or Ctrl+click adds to or removes from the selection; drag a box from empty space to select what it touches; several selected clips move together.</li>
<li>For clips arranged in a row, column or grid, pink bars appear when you point at them; drag one to make all the gaps equal.</li>
<li>With the mouse over the preview, the arrow keys move the selected clips 1 pixel (Shift+arrow keys 10); Shift+H / Shift+V flip left to right and top to bottom.</li>
<li>Pictures, videos and compounds have a dot inside each corner; drag it inwards to round the corners (Shift: all four together). Double-click a dot to type that corner's value (Shift+double-click for all four).</li>
<li>Right-clicking the preview gives common actions: convert to path, edit path, path operations, flip, and rulers and grid lines on and off.</li>
<li>To adjust a mask in the preview, press "Edit mask" in the Mask panel (or Shift+M). While it is on, dragging moves the mask, its squares scale it, the dot rotates it and the arrow changes the feather, and the clip itself does not move. Press it again, select another clip or close the Mask panel to return to normal dragging. With the panel open but the button off, dragging still moves the clip.</li>
<li>The preview, timeline and node editor take the keyboard focus as soon as the mouse is over them; no click needed. While you are typing in a field (words or numbers) the focus stays in it wherever the mouse goes, until you press Esc or click outside the field.</li>
<li>Double-click a text on the preview to type right in the picture: the caret, the selection and what the input method is still composing are drawn with the words, so its effects are on them too. Click and drag to select (double-click picks a word, right-click has cut / copy / paste); ↑↓, Home and End follow the lines as drawn; Esc, Ctrl+Enter or a click elsewhere finishes. Typing in <b>Content</b> in the properties shows in the preview at once too. The text grows as its <b>Align</b> says: left keeps its left edge and grows rightwards, right keeps its right edge and grows leftwards, centre grows both ways (the position is adjusted, the anchor is not touched; nothing moves if the position has keyframes or the text has a fixed width). While you type words in a field CapsLock is only for capitals: it does not lock the preview. (A text turned into a 3D solid still uses a box laid over it.)</li>
<li>For rulers, guides, grid lines and Alt measuring see "[[guide:design|Rulers, alignment and design tools]]"; for drawing paths see "[[guide:pen|The pen and paths]]".</li>
</ul>
<h3>The Properties panel</h3>
<ul>
<li>Shows the selected clip's values: position, scale, rotation, opacity, blend mode and so on. A row of small tabs at the top sorts them: Parameter (what is specific to that kind of clip: text, object settings, component parameters, filter strength, camera, light, group…), Transform (position, scale, rotation, anchor, parent, follow path), Look (opacity, blend mode, corner radius, shadow, a text's fill and outline, 3D solid), Time (speed, freeze frame) and Sound (volume, normalize). Only the categories the clip has appear, and with just one the row is hidden. Each kind of clip remembers the page it was on. The ◆ beside each is for keyframes (see "[[guide:keyframes|Keyframes]]").</li>
<li>With several clips selected, values they share are shown and differing ones show "--". Change a value and all the selected clips are set to it (one undo step).</li>
<li>Type into a number field, or hold and drag on it; at the edge of the screen the cursor jumps to the other side and you carry on.</li>
</ul>
<h3>Alignment and even spacing</h3>
<p>At the top of Properties' Transform tab are six alignment buttons: left, center, right, top, middle and bottom. With several clips selected they align to each other within the box around them; with one it aligns to the canvas.
With two or more selected, "Space evenly" makes the gaps between neighboring clips equal. The "Spacing" field shows the current gap; type a number to set every gap to it (a negative number means overlap).</p>"""),

    "guide:design": ("Rulers, alignment and design tools", """<h1>Rulers, alignment and design tools</h1>
<p>The layout tools of design programs such as Figma and Illustrator are all on the preview. The View menu has their switches, and so does right-clicking the preview.</p>
<h3>Rulers and guides</h3>
<ul>
<li>View ▸ Rulers (Ctrl+R): rulers appear along the top and left of the preview, measured in canvas pixels, and the canvas makes room for them.</li>
<li>Drag <b>down from the top ruler</b> to pull out a horizontal guide, and <b>right from the left ruler</b> for a vertical one; the position shows beside it while you drag. It snaps to the canvas's center and edges and to the grid lines (hold Ctrl for no snapping).</li>
<li>A guide in empty space can be dragged to move it; <b>drag it back onto a ruler</b> to delete it. View ▸ Clear all guides removes them all. Guides are saved with the project (inside a compound, with that compound).</li>
<li>Moving and scaling clips, dragging in media and dragging pen points snap to the guides (View ▸ Snap to guides turns this off).</li>
</ul>
<h3>Grid lines</h3>
<p>View ▸ Grid lines (Ctrl+') shows the grid, and "Grid spacing…" sets the size of its cells (canvas pixels). "Snap to grid lines" (Ctrl+Shift+') makes the sides and centers of clips, guides and pen points all snap to it.</p>
<h3>Alt measuring</h3>
<p>With a clip selected, <b>hold Alt</b> and move the mouse over another clip (empty space means the canvas): red lines mark the distances between the two in pixels, the gap between them when apart, or the distances on all four sides when one is inside the other.</p>
<h3>Nudging with the arrow keys</h3>
<p>With the mouse over the preview, the arrow keys move the selected clips 1 pixel, and Shift+arrow keys 10.</p>
<h3>The 9 anchor points</h3>
<p>"Anchor point" in Properties has nine buttons. Press one and the anchor moves to that corner, side or the center of the clip. <b>The clip itself does not move</b>; position X / Y change to the coordinates of that point (like Photoshop's reference point). The center of rotation and scaling is a different point, which you drag in the preview.</p>
<h3>Flipping and rounded corners</h3>
<ul>
<li>"Flip" in Properties has two buttons, horizontal and vertical (Shift+H and Shift+V on the preview). It flips the picture; the position stays.</li>
<li>Pictures, videos and compounds have a dot inside each corner; drag it inwards to round that corner, or double-click it to type its value. Properties also has a value for each of the four corners.</li>
</ul>
<h3>Aligning and equal spacing</h3>
<p>For the alignment buttons, "Space evenly" and dragging the pink bars, see "[[guide:preview|Preview and properties]]".</p>"""),

    "guide:pen": ("The pen and paths", """<h1>The pen and paths</h1>
<p>The pen tool draws Bézier paths, and what you draw is a "path" clip: like the built-in shapes it has a fill, outline and colors, and can be moved, scaled, rotated, keyframed and given effects.</p>
<h3>Drawing a path</h3>
<ol>
<li>With the mouse over the preview press <b>P</b>, or press the pen button above the preview.</li>
<li><b>Click</b> to put down a corner point; <b>hold and drag</b> for a smooth point, where the direction and length of the drag make the handles (hold Alt to pull out one side's handle only). Hold Shift to keep a point on a 45° direction from the last one.</li>
<li>Click the first point to <b>close</b> the path (a filled shape); press Enter, double-click or right-click to end an <b>open</b> path (a line). Backspace takes back a point and Esc gives up.</li>
</ol>
<p>The finished path becomes a new clip at the playhead, placed where you drew it.</p>
<h3>Editing points</h3>
<p>Double-click a path clip (or select it and press Enter, or right-click ▸ Edit path):</p>
<ul>
<li>Click to select a point, Shift+click to add or remove, drag a box from empty space, or Ctrl+A for all. Dragging a selected point moves them all together, the arrow keys move them 1 / 10 pixels and Delete removes them.</li>
<li>Drag handles to change the curve; the two handles of a smooth point stay in line, and holding Alt moves one side on its own.</li>
<li>Click a segment to add a point; Alt+click or double-click a point to switch it between corner and smooth (while drawing, you can double-click a point you have placed; double-clicking empty space ends the path).</li>
<li><b>Ctrl+click an end of an open path</b> (ends are shown as diamonds) to carry on drawing from it. While drawing, clicking the starting point closes the path, and clicking an end of another open path joins the two.</li>
<li><b>Shift+click empty space</b> to add another path to the same clip; where paths overlap there are holes.</li>
<li>Enter or Esc finishes; clicking another clip also finishes and selects that clip. Every action is one undo step.</li>
</ul>
<h3>The point type bar</h3>
<p>While the pen tool is on, a bar along the bottom of the preview sets the type of the selected points (while drawing, the last one); the number keys <b>1</b>–<b>5</b> do the same (not the numpad's, which move the view):</p>
<table border="1" cellspacing="0" cellpadding="4">
<tr><th>Key</th><th>Type</th><th>Meaning</th></tr>
<tr><td>1</td><td>Corner</td><td>No handles</td></tr>
<tr><td>2</td><td>Auto</td><td>The handles follow the line between the points before and after, each a third as long (applied once; they are not worked out again later)</td></tr>
<tr><td>3</td><td>Aligned</td><td>The two handles stay in a straight line and can differ in length</td></tr>
<tr><td>4</td><td>Free</td><td>Each handle is on its own</td></tr>
<tr><td>5</td><td>Vector</td><td>The handles point at the neighboring points</td></tr>
</table>
<p>The button at the far right switches the path between <b>closed and open</b>.</p>
<h3>Path operations</h3>
<p>Select two or more shapes or paths and use Edit ▸ Path operations (or right-click) to <b>union, subtract, intersect or exclude</b> them; you get a new path clip that replaces the originals (one undo step). The lowest one is the base: subtracting takes the ones above away from it. With curved shapes such as circles and stars, the result becomes many short straight segments.</p>
<h3>Convert to path</h3>
<p>Right-click ▸ Convert to path: shapes and text become path clips (text becomes the outlines of its letters and can no longer be retyped). Timing, mask, effects, blend mode and opacity carry over.</p>
<h3>Path masks</h3>
<p>A clip's own mask can also be a pen path: press "Edit mask" in the Mask panel (or Shift+M), move the mouse over the preview and press P to draw on the selected clip (click for a corner point, hold and drag for a smooth one, click the first point to close, Enter or Esc to finish). The result is that clip's mask, and no new clip is made.</p>
<ul>
<li>To change the points: when the mask shape is "Path", press P or Enter on the preview, or "Edit path" in the Mask panel. It works like editing a pen path.</li>
<li>Dragging the mask's box, corners or rotation handle moves, scales and rotates the whole path; feather and invert work as for other shapes.</li>
<li>The ◆ beside "Path" keyframes the path: change the points at different times and they move gradually, point by point. When two keyframes have different numbers of points there is no gradual change; the path switches at the next keyframe.</li>
</ul>
<h3>Using a path as a mask</h3>
<p>Select a shape or path, Ctrl+click the clips to cut, and use Edit ▸ Use path / shape as mask (or right-click). Those clips are masked by it, and the path itself becomes "mask only": it is not drawn, is dimmed on the timeline and marked "Mask only", while other clips on its track show as usual. To make it appear again, right-click it on the timeline or preview ▸ Show this clip.</p>
<h3>Path animation</h3>
<ul>
<li><b>Moving a clip along a path</b>: select the clip, then Properties ▸ Transform ▸ Follow path, and pick a shape or path clip. "Path progress", 0–100%, goes from the start of the path to its end; keyframe it with ◆ or drive it with a curve or LFO. Position X / Y become offsets from the path. When the path clip moves or rotates, the clips following it go with it. A following clip cannot be dragged directly in the preview. "Distance from path" makes the clip travel beside the path (positive is above a path running to the right); "↻ Turn with path" turns it the way it is going; "Loop" brings progress past 100% or under 0% round from the other end; "Reverse" goes backwards. In a 3D scene, when the path clip has a Z position or an X / Y turn, its followers go along it in space (their depth too). A camera object following a path stands on it, and with ↻ Follow rotation on it looks the way it goes; a camera's Look at keeps it looking at one object (as Blender's Track To), before the way it goes.</li>
<li><b>Laying text along a path</b>: select a text clip and pick a path under "Text on path" in Properties; each character sits on the path and turns to its direction. Keyframe "Text start" to slide the text; left, center or right alignment decides which end of the text the start refers to. Position X / Y become offsets from the center of the path.
<ul>
<li><b>Letter shape</b>: Turn with path, Stay upright, Bend (the letter shapes bend with the path), Skew (the baseline slopes with the path while upright strokes stay upright), Radial (feet to the path's center). "Letter angle" turns each letter further (not used by Bend).</li>
<li><b>Spacing</b>: As spaced, Fill the path (the letter spacing is adjusted so the text fills it) or Repeat (the same text over and over; on a closed path it joins up into a full circle). Fill and Repeat can leave a start and end margin.</li>
<li><b>Past the ends</b>: letters beyond either end can go on straight, wrap around (keyframe "Text start" for a marquee) or be hidden.</li>
<li><b>Line position, Distance from path, Reverse</b>: the text sits above the line, has the line through its middle or hangs below it, then can be pushed further off; Reverse sets the text from the end of the path backwards.</li>
</ul></li>
</ul>
<p>If you only want the path itself not to show, without using it as a mask, make its track a reference track (R): you see it while editing, and it is left out of exports.</p>"""),

    "guide:compound": ("Compounds, groups and components", """<h1>Compounds, groups and components</h1>
<p>When there are many clips, you can pack them into one. However you do it, what you get is a <b>compound</b>: a piece of content (with its own tracks and time) that is stored once in the project and can be used in several places. The only difference is its <b>canvas</b> (Properties ▸ Canvas, changeable at any time):</p>
<table border="1" cellspacing="0" cellpadding="4">
<tr><th></th><th>Canvas</th><th>How to make it</th><th>When to use it</th></tr>
<tr><td>Group</td><td>The same as outside: the clips inside sit directly on the outer canvas; it can be expanded on the timeline</td><td>Ctrl+G</td><td>Place, move and scale several things (sound too) as one</td></tr>
<tr><td>Compound</td><td>A size of its own: it is placed like a picture; double-click to edit inside</td><td>Alt+G</td><td>Content used in several places (transitions, titles)</td></tr>
<tr><td>Still clip</td><td>A picture made from layers in an editor</td><td>Right-click ▸ Make still clip</td><td>Make a picture (as in Photoshop), then put it on the timeline</td></tr>
<tr><td>Component</td><td>A compound (or still clip) with parameters</td><td>Right-click ▸ Make component / Turn into component</td><td>Titles, transitions, subtitle bars: fill in different words, colors and pictures each time</td></tr>
</table>
<h3>Groups</h3>
<p>Select clips (pictures, text or sound) and press Ctrl+G (or right-click ▸ Group). They become one group clip on the highest of their tracks, with positions and times unchanged; sound goes onto the sound tracks inside the group.
A group is also a compound: after duplicating on the timeline (Shift+D) or splitting (Ctrl+B), both clips use <b>the same content</b>, so changing one changes the other; to separate them, right-click ▸ Make unique (no longer shared). In the static compound's layer editor a copied or pasted group gets content of its own; for a linked copy use Ctrl+Shift+V (Paste linked). Shortening a group only shows less of it: the clips inside are not cut, and they come back when you lengthen it again.
Press a group's ▸ or double-click it to expand it and see its tracks. In the preview a group is a box; drag inside the box to move the whole group, and scale and rotate it in Properties. Ctrl+Shift+G ungroups.
A group's effects, mask and blend mode act on the whole group.
"Bottom object is the mask" cuts the clips above to the shape on the group's lowest track (a clipping mask), and "Invert mask" does the reverse.</p>
<h3>Compounds</h3>
<ul>
<li>Select clips and right-click ▸ Make compound clip: they go into a new compound, leaving one clip in their place.</li>
<li>Double-click a compound (or right-click ▸ Edit compound) to edit inside it. The breadcrumbs at the top show where you are; Esc or "Up one level" goes back.</li>
<li>A compound is stored once in the project, and several clips can show it at once; a change inside one of them changes every place that uses it. To make one independent, right-click ▸ Make independent.</li>
<li>The Compound panel (This project) lists every timeline and compound in the project; drag one onto the timeline to use it again. Press "My Library" to see those saved in the Library.</li>
<li>Right-click ▸ Save to Library to use it in other projects (good for transitions, titles and lower thirds).</li>
<li>Timelines are compounds too: the tabs above are the open ones, and "+" adds one. Any compound can be opened in a tab of its own (right-click ▸ Open in a new tab) or dragged into another. "Export" exports the tab you are looking at.</li>
</ul>
<h3>Still clips</h3>
<p>Right-click selected picture clips ▸ Make still clip to freeze how they look at the playhead into one picture; or right-click empty space on a picture track ▸ Add blank still clip (at playhead).
Double-click to edit it: the timeline's place is taken by a <b>list of layers</b>, one picture clip per layer, with the top one in front. Drag to reorder, hide or lock them, and add layers with "Text" and "Shape".
To save still clips as picture files: select one or several on the timeline ▸ right-click ▸ Export still clip pictures (Ctrl / Shift selection in the Compounds panel works too), then pick a folder and a format. Each picture is saved at the size of its own canvas and named after the clip; the clip's own position, effects and mask are not part of it.</p>
<h3>Components</h3>
<p>Turn a compound or still clip into a component (right-click ▸ Make component / Turn into component), then inside it make texts, colors, pictures and visibility <b>parameters</b> (right-click ▸ Make a component parameter).
From then on every clip that uses the component has its own values under "Component parameters" in Properties, which can be keyframed; the ones you have not changed follow the component itself.</p>
<h3>Importing from Lunacy</h3>
<p>File ▸ Import Lunacy design…, pick a .free file: every top-level frame of its pages becomes a <b>static component</b> in the Compounds panel, ready to drag onto the timeline. It is not one picture but KiaseCut's own layers: rectangles become shapes, paths and triangles become paths, a combined Shape becomes one path (smaller outlines inside are holes), texts become texts (the font found by its PostScript name; one not installed is listed among the missing fonts), groups and Lunacy's components are laid out as layers, and the frame's background colour is a plain colour at the bottom. So it stays sharp at any size and no big picture file is kept.
What cannot be a layer (masks, gradients, unusual borders…) is drawn as one SVG of the group it is in, in the project's Media/Lunacy folder; a frame not even an SVG can draw is not imported. Frames bigger than the project's picture are scaled down to fit it.</p>
<p>Importing a CapCut / Jianying draft does this by itself too: a picture the draft uses whose file name (without an "@2x" style ending) and shape are those of a frame of a .free file in the draft's folder or in the .SRC beside it becomes that frame's static component, with the same place, timing and effects; what cannot be drawn keeps its picture. Limits: curved paths are not supported yet, and text is laid out KiaseCut's way (line and letter spacing are converted, so a different font looks a little different).</p>"""),

    "guide:sound": ("Working with sound", """<h1>Working with sound</h1>
<p>Switch to "Sound" at the right of the menu bar and the whole window becomes the sound page ("Edit" switches back). At the top left is the timeline's waveform, at the top right the effects of the selected channel, and below are the mixer, the Master and the output spectrum.</p>
<h3>The path sound takes</h3>
<p>Clip (volume, fades) → <b>the clip's effects</b> → added to the other clips on the same track (and sound routed in from elsewhere) → <b>the track's effects</b> → pan and fader → along the routing to the Master, a bus or another track → <b>the Master's effects</b> → master volume.
Compounds and groups are mixed inside first, then come outside as one clip. What you hear is the same as what you export.</p>
<h3>Mixer</h3>
<ul>
<li>There is a strip for each track, each bus and the Master, with effects, pan, fader, mute (M) and solo (S). Click one to select it and its effects show at the top right; clicking a clip on the timeline shows that clip's effects.</li>
<li>The large "+" button adds a bus. Drag the divider between the Master and the spectrum to widen the spectrum; its place is remembered.</li>
<li><b>Selecting several</b>: Ctrl+click adds or removes, Shift+click selects a range. Dragging one fader or pan changes the others by the same amount; M, S, adding effects and applying presets apply to all of them too (each gets its own copy of an effect).</li>
<li><b>Order and color</b>: drag names left and right to reorder (this only changes the mixer, not the tracks on the timeline). Right-click a name to change its color, rename it, or delete the selected buses at once.</li>
</ul>
<h3>Routing</h3>
<p>As in FL Studio, each channel can send to any number of others, and tracks and buses can receive sound from others. With no routing of its own, a channel goes to the Master.</p>
<ul>
<li>Select one channel (or several): the lines under the mixer show where its sound goes.</li>
<li>The <b>▲</b> at the bottom of every other strip: press to connect or disconnect. A filled ▲ means connected; a dashed outline means only some of the selected channels are. One that cannot be pressed would make a loop.</li>
<li>Once connected, the knob beside it is the <b>send level</b>: drag up and down (Shift for fine steps), double-click for 0 dB.</li>
<li>Right-click a ▲ or knob for "Connect only to this one" (removes the other routes), pre-fader send and send level keyframes.</li>
<li>"Send to a new bus" in a name's right-click menu makes a bus and reroutes the selected channels to it, so you can process them together.</li>
<li>When you solo a channel, you hear what it sends to; you also hear what is sent into it (only the part that goes through it).</li>
</ul>
<h3>Effects</h3>
<ul>
<li>"+ Add effect" adds to the end of the effect chain, which is processed from top to bottom; ↑↓ change the order.</li>
<li>They are grouped as: gain, EQ and filters (DC offset removal among them); dynamics (compressor, gate, expander, limiter, clipping, transient shaper, dynamic EQ, multiband compressor); space and channels (reverb, convolution reverb, delay, ping-pong delay, width, balance and so on); modulation (chorus, flanger, phaser, tremolo); distortion and color (saturation, bass enhancement, exciter, tape, bitcrusher); voice (de-esser, pitch shift, noise reduction).</li>
<li><b>DC offset removal</b>: takes away the DC component that pushes the whole waveform up or down (some audio interfaces and microphones add one). It is a very low high-pass, at 5 Hz by default, and leaves what you can hear as it is.</li>
<li><b>De-esser</b>: turns sharp "s" and "ts" sounds down only while they sound. It listens to the level around the "Frequency" (the lower the "Q", the wider), turns down as far as it goes over the "Threshold", at most the "Max reduction". In "Split band" mode only that band is turned down, in "Wideband" the whole sound. Tick "Listen to the detected band" to hear what it hears, to find the frequency (usually 4–9 kHz).</li>
<li><b>Transient shaper</b>: changes how loud the start and the tail of each sound are. It does not depend on how loud the sound is, so there is no threshold. Turn "Attack" up for more punch from drums and plucked strings, down to soften them; turn "Sustain" up to bring out the ring and room, down for a drier, tighter sound.</li>
<li><b>Ping-pong delay</b>: the echoes bounce between left and right. At 100 % "Bounce" the first echo is on the left, the second on the right and so on; at 0 % they are all in the middle. "Darker echoes" is a low-pass each bounce goes through: the lower it is, the duller the later echoes.</li>
<li><b>Dynamic EQ</b>: one bell EQ band that only acts when that band gets too loud. It listens to the level around the "Frequency"; over the "Threshold" it changes the gain as a compressor of that "Ratio" would, up to the "Range": negative cuts (for example a resonance, only while it rings), positive boosts. The curve shows the most it will do. It takes a side-chain too: for example cut the music's mids only while someone speaks.</li>
<li><b>Multiband compressor</b>: splits the sound at two "Crossover" points into low, mid and high bands, compresses each on its own and adds them back, for example to hold down a boomy low end without touching the voice. Each band has its own threshold, ratio and make-up gain; "solo" lets you hear only that band (several can be soloed at once), "bypass" lets it through as it is. With all three bypassed the sound comes out exactly as loud as it went in.</li>
<li><b>Pitch shift</b>: raises or lowers the pitch by "Semitones" (up to 24 either way), "Fine tune" going on in hundredths of a semitone, without changing the speed. The sound comes out about 0.025 s late, which the engine lines up by itself. It is simple and has little delay, but it is not studio grade: shifted sound gets a little rough, and some frequencies come out quieter (by up to about 3 dB).</li>
<li><b>Noise reduction</b>: finds the noise that is always there (hiss, air conditioning, hum) by itself and turns it down by up to "Reduction". No need to record a piece of noise first: at each frequency it takes the quietest of about the last 1.5 s as the noise, so it is still looking for the first second or two. The higher the "Sensitivity", the more it takes away (too high and voices get thin); the higher the "Smoothing", the less what is left of the noise twinkles. Note: a sound held quite unchanged for longer than 1.5 s (a long note, a drone) is taken for noise too. The sound comes out about 0.04 s late, which the engine lines up by itself.</li>
<li><b>Convolution reverb</b>: puts the sound into a space through an "impulse response" (the ring of a clap or a pop recorded in a real room). For the "Impulse response" pick the built-in small room, big hall or church, or "Own file" and then a sound file under "File" (wav, flac, mp3…; up to its first 10 s are used). "Wet" and "Dry" are how loud the reverb and the original are, "Pre-delay" starts the reverb a little later, "Wet low cut" and "Wet high cut" shape its frequencies. The impulse response file goes with the project like video media: saved as a relative place, listed in the missing files window when it cannot be found, copied in when media is collected. The sound comes out about 0.01 s late, which the engine lines up by itself.</li>
<li>On the EQ you can drag bands right on the curve (the wheel changes Q, double-click turns a band on or off, right-click chooses its type); on the dynamics graphs you can drag the threshold and ratio.</li>
<li><b>Side-chain</b>: the "Side-chain" of the compressor, gate, expander, de-esser and dynamic EQ can be another track or bus. For example, put a compressor on the music track with the voice as its side-chain, and the music gets quieter whenever someone speaks.</li>
<li>When a reverb, convolution reverb or delay (ping-pong too) is on a clip, its tail keeps ringing after the clip ends.</li>
<li><b>Normalize</b> (Properties panel ▸ Sound): brings the part of the sound a clip uses to a target, Volume still applied after it. "Peak" is how many dB its loudest point reaches; "Loudness (LUFS)" is how loud all of it sounds (measured as ITU-R BS.1770 / EBU R128 do: quiet parts do not count), and it keeps the true peak under −1 dBTP by itself. ▾ has common targets: YouTube / Spotify −14, Podcast −16, broadcast −23 LUFS. A real-time effect cannot know how loud a whole clip is, so this is a property of the clip, not an effect.</li>
<li>"Presets" saves the whole effect chain to the Library, or applies one to another clip, track, bus or the Master (added after the effects already there).</li>
</ul>
<h3>Sound node effects</h3>
<p>"Sound node effect" under Add effect is another way to make effects: wire them yourself in a node graph. Press Shift+A on the graph to add a node, drag from sockets to wire, and drag a node onto a wire to insert it.
You can process the left and right channels apart and merge them again, add several paths together with "Mix", and bring in another track or bus with the "External input" node (into a compressor's side-chain socket). It works like the picture node editor.</p>
<ul>
<li><b>Crossover</b>: one sound in, three out (low, mid, high), cut at the "Crossover" points (24 dB per octave). Put effects on each and add them back with "Mix" to build your own multiband processing; added back with nothing in between, the sound is exactly as loud as before. The crossover points can be wired to numbers.</li>
<li><b>M/S split, M/S merge</b>: split stereo into the middle (M, what both sides share) and the sides (S, where left and right differ), process each and merge them again. For example add reverb only to S to widen the sound, or compress only the voice in M. Split and merged straight back, it is the sound as it was.</li>
</ul>
<h3>Passing values between nodes</h3>
<p>Each number and menu parameter of a sound node has a small gray dot on its left. Drag the output of a <b>value node</b> onto it (or let go anywhere on that row), and the parameter becomes the number coming in:</p>
<ul>
<li>A wire takes priority over keyframes and global parameter bindings; remove it and the old value returns. A number outside the parameter's range stops at the limit.</li>
<li>A wired field shows the current value and cannot be dragged; right-click to remove the wire. Sound wires and value wires cannot be joined.</li>
<li>Values update about every 0.01 s. The limiter's "Look-ahead" cannot be wired.</li>
</ul>
<table border="1" cellspacing="0" cellpadding="4">
<tr><th>Node</th><th>The value it gives</th></tr>
<tr><td>Level → value</td><td>Takes a sound wire and gives the loudness (0～1) inside a box on its spectrum</td></tr>
<tr><td>Envelope follower</td><td>Takes a sound wire and gives how loud the whole sound is now (0～1): "Detect" is peak or RMS, "Level for 0" and "Level for 1" are its range, "Attack" and "Release" the time the number takes to rise and fall. It looks at no spectrum, so it reacts faster and costs less than Level → value. Like Level → value it only works inside this node graph; for pictures use a global parameter's ♪</td></tr>
<tr><td>Value</td><td>A number (can be keyframed or bound to a global parameter)</td></tr>
<tr><td>Global parameter</td><td>Pick a global parameter and read its current value (for a vector, one of its components). Parameters that follow sound with ♪ can be read too. The choice is not remembered when saved as a sound effect preset</td></tr>
<tr><td>Math</td><td>The same 41 operations as the picture nodes' Math</td></tr>
<tr><td>Map Range</td><td>Moves one range to another; unlike the picture version it also has "Logarithm", for parameters such as frequency</td></tr>
<tr><td>Clamp</td><td>Holds a number between the minimum and maximum</td></tr>
<tr><td>Float Curve</td><td>Puts a number through a curve that you edit inside the node (click to add a point, select one and press Delete to remove it). The curve is drawn from 0 to 1, and numbers beyond that follow the slope at each end; with Factor at 0 you get the original number</td></tr>
<tr><td>Mix (value)</td><td>Takes a value between A and B by the factor; with "Clamp factor" off it can go past both ends</td></tr>
<tr><td>Scene Time</td><td>Two outputs: seconds, and progress (0～1). In a clip's effects it is the clip's own time; on a track, bus or the Master it is the timeline's time</td></tr>
<tr><td>LFO</td><td>A number swinging along an LFO's wave, set up as the picture LFO node and a global parameter's LFO are (double-click it, or right-click ▸ Edit LFO…). With nothing wired into "Time" it follows the scene time; wired, the number coming in is the seconds. The node draws two seconds of its wave. It is worked out about every 0.01 s, so faster than 20 Hz it steps</td></tr>
<tr><td>Integer, Boolean, Menu</td><td>A fixed integer, a switch (0 or 1), the number of an option (option 1 is 0)</td></tr>
<tr><td>Switch</td><td>Gives True when on and False when off. A number into the switch above 0.5 counts as on</td></tr>
<tr><td>Index Switch</td><td>Gives one of the numbers by index (from 0); out of range gives 0. "Count" is at most 8</td></tr>
<tr><td>Menu Switch</td><td>Picks a number with a menu; right-click an option to rename it. The menu can be wired or bound to a global parameter</td></tr>
</table>
<p>The box of <b>Level → value</b> works like the ♪ of global parameters: left to right is the band, the bottom edge is 0 and the top is 1, dragged right inside the node; "Attack" and "Release" are how long the value takes to rise and fall. To use another track's sound (a side-chain), connect "External input" to it. It measures while playing, so the node only shows values during playback, about 0.01 s later than ♪, and its values can only be used within this node graph. For pictures, use a global parameter's ♪, or a Sound source in a picture node graph. When the sound is measured after an effect with a delay, such as a limiter, the connected parameter is lined up in time automatically.</p>
<h3>Making values move</h3>
<ul>
<li>The ◇ beside a parameter adds a keyframe at the playhead. For a clip's effects, the curve can also be seen and edited in "Keyframe curves" on the Edit page. Keyframes on tracks, buses and the Master use the timeline's time.</li>
<li>Right-click a parameter (on a node too) to <b>bind it to a global parameter</b> (through a mapping) or write a custom expression; bound fields have a frame around them.</li>
</ul>"""),
}
