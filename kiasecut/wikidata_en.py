"""English of wikidata.py: the same names with the same keys (tests/test_wiki.py holds them to each other). Change a page there and
change it here too. The interface's words (menus, panels, nodes, parameters) are written as the English interface shows them."""
from .wikiguides_en import GUIDES_EDIT
from .wikiguides_en_fx import GUIDES_FX

RULES = """<h1>Wiring rules</h1>
<p>Nodes are joined by wires: drag from one node's <b>output</b> to another node's <b>input</b>.</p>
<h3>Basics</h3>
<ul>
<li>An input socket takes only one wire; drag another one in and the new wire replaces the old. An output can have many wires.</li>
<li>Wires cannot form a loop (a node's result cannot come back round to its own input).</li>
<li>Every node graph has one Input (the clip's picture) and one Output (the effect's result). A Viewer node only makes the editor's preview show that node; it is not exported.</li>
<li>To tidy wires, use a Reroute; to write notes, use a Frame / note.</li>
</ul>
<h3>What connects to what</h3>
<p>Apart from strings, fonts, vector outlines and sound (see below), a wire always carries a picture, so any picture output can go into any picture input. A socket's type only decides how that picture is read (see "Data types").</p>
<ul>
<li><b>A picture into a number socket</b>: the number is the picture's brightness (0 where it is transparent). In a per-pixel socket (diamond) every pixel reads its own point; a single-value socket (circle) reads only the point at the middle of the picture.</li>
<li><b>A picture into a vector socket</b>: red, green and blue become X, Y and Z. In a grayscale picture all three are the same (float to vector).</li>
<li><b>Numbers into number parameters</b>: use constant nodes such as Value, Integer, Boolean and Menu, or the results of Scene Time and Math.</li>
<li><b>Angles</b>: the fields on a node are in degrees, but an angle connected from another node is read as radians (as in Blender).</li>
<li><b>Strings and fonts</b>: they only go into a text node's Text and Font sockets, and nowhere else.</li>
<li><b>Vector outlines</b>: the outlines given by shapes, text, SVG pictures and vector nodes only go into vector nodes (combine, boolean, rotate, move, scale). The picture output of a vector node can still be used as a picture.</li>
<li><b>Sound</b>: it only goes from a Sound source into the Sound socket of an analysis node (Level → value, Waveform, Spectrum, Spectrum data), possibly through Reroutes. An analysis node outputs an ordinary number or picture. See "[[guide:sound_nodes|Make pictures follow sound]]".</li>
</ul>
<h3>Parameters can be wired too</h3>
<p>The color, value, switch, integer, menu and vector fields on a node have sockets of their own. Connect a wire to one and the wire decides the field (the field itself is hidden). Curve and gradient fields cannot be wired.</p>
<p>A Parameter input node brings <b>the effect's own parameters</b> into the graph: a field connected to it appears in the Effects panel, where you can adjust it and give it keyframes. The kinds must match (a value to a value, a menu to a menu with the same options).</p>
<h3>What is not picked is not computed</h3>
<p>Switch, Index Switch and Menu Switch only compute the side that is picked. Nothing along the other wires is computed, so using them to turn parts of an effect on and off costs no speed.</p>"""

USAGE = {
    # -- input: constants
    "nodes/boolean": ("Use it as a switch. Connect it to a Switch's switch, or to any boolean parameter, and one tick box controls the whole chain. To tick it in the Effects panel, use a boolean Parameter input instead.",
                      ["＊ → Switch (Switch)", "Parameter input (boolean) → Switch (Switch): the Effects panel gets a tick box"]),
    "nodes/rgb": ("Gives a fixed color. Connect it to B of Mix as the color to lay on top, to a color parameter as its value, or use it as the foreground of Alpha Over.",
                  ["＊ → Mix (B), picture → Mix (Image): tints the picture with this color", "＊ → Viewer: one flat color, as a background or for checking"]),
    "nodes/integer": ("Gives a fixed integer. It usually goes into the Index of an Index Switch, to pick which picture.", ["＊ → Index Switch (Index)"]),
    "nodes/integer_vector": ("Gives three integers (X, Y, Z) as a vector, for any vector socket.", ["＊ → Vector Math (B)"]),
    "nodes/menu": ("Controls other nodes with a menu: connect it to the Menu of a Menu Switch, or to any number input; it outputs the number of the option (counting from 0). Its options are not typed in: they are those of the first menu it is connected to (8 blank ones while it is not), and afterwards it connects only to menus with the same options.",
                   ["＊ → Menu Switch (Menu)", "＊ → Mix (Blend mode): the menu shows the blend modes"]),
    "nodes/curve": ("Gives a curve, edited right on the node. Connect it to any curve socket, such as the Curve of Float Curve; one curve can serve several nodes.",
                    ["＊ → Float Curve (Curve)"]),
    "nodes/value": ("Gives a fixed number; the whole picture is this value. Connect it to any number socket or parameter, such as a blur size or a mix factor.",
                    ["＊ → Mix (Factor)", "＊ → Math (A): do a calculation first, then send it on"]),
    "nodes/vector": ("Gives a fixed vector (X, Y, Z) for any vector socket, such as a texture's vector or B of Vector Math.", ["＊ → Vector Math (B)"]),
    "nodes/image_info": ("Gets the size of an image. Each output is a vector picture (red, green, blue = X, Y, Z): Dimensions and Resolution are (width, height, 0) in pixels. Take the width or height out with Separate XYZ, then work out proportions with it.",
                         ["Picture → ＊ (Dimensions) → Separate XYZ (X) → Math → another node's parameter: the size of something follows the picture's width"]),
    "nodes/coordinate": ("The coordinates of every pixel, the starting point for gradients, distortions and patterns. Uniform puts the origin at the middle of the frame with the long side from -1 to 1, without stretching; Normalize is 0 to 1; Pixel is in canvas pixels. A texture node with no vector connected uses the uniform coordinates.",
                         ["＊ (Uniform) → Vector Math → texture (Vector): change the coordinates before making the texture", "＊ (Uniform) → Separate XYZ (X) → Math → Viewer: work out your own gradient from the coordinates"]),
    "nodes/time": ("Gets the current time, to make things move. Outputs the frame, the seconds and the clip progress (0 to 1). Connect it to another node's number parameter and that changes over time; to loop or go back and forth, use Wrap or Ping-Pong in Math.",
                   ["＊ (Seconds) → Math (Multiply) → Rotate (Angle): rotates forever (a connected angle is in radians)", "＊ (Clip progress) → Mix (Factor): fades from 0 to 1"]),
    # -- color
    "nodes/bright_contrast": ("The most basic brightness and contrast adjustment.", ["Picture → ＊ → Viewer"]),
    "nodes/exposure": ("Like a camera's exposure: +1 stop is twice as bright, -1 stop half as bright; alpha is left alone. Connect another node to the exposure to make flashes or a fade up.",
                       ["Picture → ＊ → Viewer", "Scene Time (Clip progress) → Math → ＊ (Exposure): the picture slowly brightens"]),
    "nodes/gamma": ("Adjusts the brightness of the midtones (colors are raised to the power 1/gamma): above 1 brightens, below 1 darkens; black and white stay as they are.", ["Picture → ＊ → Viewer"]),
    "nodes/hue_sat_value": ("Adjusts hue, saturation and value. A hue of 0.5 changes nothing, and so does 1 for the other three. The factor mixes with the original; connect a mask to change colors only where the mask is.",
                            ["Picture → ＊ → Viewer", "Mask → ＊ (Factor): changes only where the mask is bright"]),
    "nodes/rgb_curves": ("Grades with curves: the combined curve adjusts everything, and the red, green and blue curves one color each. Edit the curves in the curve editor in the panel at the right; the black and white levels can take colors.",
                         ["Picture → ＊ → Viewer"]),
    "nodes/alpha_over": ("Lays the foreground over the background, taking both alphas into account. Image is the background and B the foreground. The factor is the strength of the foreground.",
                         ["Background picture → ＊ (Background)", "Foreground picture → ＊ (Foreground) → Viewer", "Text → ＊ (Foreground): writes on the picture"]),
    "nodes/set_alpha": ("Changes the alpha. \"Apply mask\" multiplies the picture's own alpha by this value; \"Replace alpha\" sets it to this value. Connect a black-and-white picture to the alpha to make a mask of what can be seen.",
                        ["Picture → ＊ (Image); mask → ＊ (Alpha) → Viewer: kept where the mask is white, transparent where it is black"]),
    "nodes/combine": ("Combines three numbers and an alpha into a picture, as RGB, HSV, HSL, YCC or YUV. Each socket takes a grayscale picture or the field's number. It is usually paired with Separate Color: take the picture apart, change one channel, put it back together.",
                      ["Separate Color (Red) → ＊ (Red); Separate Color (Green) → ＊ (Green); Math → ＊ (Blue) → Viewer"]),
    "nodes/separate_color": ("Splits a picture into four grayscale pictures: three channels (RGB, HSV, HSL, YCC or YUV) and the alpha, one output each. Look at a single channel, or use a channel as a mask.",
                             ["Picture → ＊ → Viewer: look at the red channel", "Picture → ＊ (Saturation, in HSV mode) → Set Alpha (Alpha): keeps only the saturated parts"]),
    "nodes/mix": ("Mixes B into the image; the most used compositing node. The data type is Color (19 blend modes), Float (grayscale arithmetic) or Vector. The factor is the strength of B; connect a grayscale picture as a mask to mix only where the mask is white.",
                  ["Picture A → ＊ (Image); picture B → ＊ (B) → Viewer", "Mask → ＊ (Factor): the mask controls where it mixes", "Color → ＊ (B): tints the picture (choose the Multiply blend mode)"]),
    "nodes/blackbody": ("Turns a temperature (K) into a color: low is reddish orange, high is bluish white, and 6500 K is close to white. It outputs a flat picture, often used as the color of a light or a tint to multiply with.",
                        ["＊ → Mix (B, Multiply): gives the picture a warm or cold tint", "Value → ＊ (Temperature)"]),
    "blender_color_ramp": ("Maps brightness to a color ramp: the incoming picture is turned to grayscale, and each pixel's brightness picks a color from the ramp. It turns black-and-white masks, noise and gradients into color (like heat maps or flames). The Alpha output is the ramp's alpha at that point.",
                           ["Noise Texture (Factor) → ＊ → Viewer: colored clouds", "Gradient Texture → ＊ → Viewer"]),
    "invert": ("Inverts. The factor mixes between the original and the inverse; color and alpha can each be inverted or not. Inverting masks is the most common use.", ["Mask → ＊ → Set Alpha (Alpha): the other way round, the black parts are kept"]),
    "nodes/rgb_to_bw": ("Makes a grayscale picture (by luminance; alpha unchanged). Run a color picture through it before using it as a mask or number.", ["Picture → ＊ → Viewer"]),
    # -- creative
    "oil_paint": ("An oil painting look: details are smeared into patches of brush strokes while edges stay. Size is the stroke; anisotropy follows the edges, more like a real brush.", ["Picture → ＊ → Viewer"]),
    "pixelate": ("Mosaic. The block size is in pixels.", ["Picture → ＊ → Viewer"]),
    "dot_matrix": ("Dot matrix: the frame is divided into cells with a round dot in each, colored like its cell (like an LED sign). Adjust the dots' spacing, size, soft edges and the background color; with \"Brightness affects size\" on, dots are smaller in dark places.", ["Picture → ＊ → Viewer"]),
    "posterize": ("Squeezes each channel into a few steps, for the flat look of posters and cartoons.", ["Picture → ＊ → Viewer"]),
    "blender_vignette": ("A vignette that darkens the corners. The Mask output is the area of the vignette (grayscale), which can control other effects, for example blurring only near the edges.",
                         ["Picture → ＊ → Viewer", "Picture → ＊ (Mask) → Mix (Factor): mixes in another, blurred picture only near the edges"]),
    # -- filter
    "blur": ("Blur. The size is in pixels, and X and Y can differ; the types include Gaussian, fast Gaussian and tent. Connect another node to the size to go from sharp to blurred.",
             ["Picture → ＊ → Viewer", "Scene Time (Clip progress) → Math → ＊ (Size X): goes from sharp to blurred"]),
    "lens_blur": ("The round blur of an unfocused lens; bright points spread into discs.", ["Picture → ＊ → Viewer"]),
    "motion_blur": ("A blur stretched in one direction, like a photo of something moving.", ["Picture → ＊ → Viewer"]),
    "nodes/dilate_erode": ("Grows the white areas of a mask outwards (positive size) or shrinks them inwards (negative size). When keying leaves a fringe, shrinking a little cleans it up; you can also grow a mask and blur it as the area of a soft glow.",
                           ["Mask → ＊ → Blur → Set Alpha (Alpha): a soft-edged mask"]),
    "nodes/filter": ("A few fixed 3×3 convolution filters: soften, sharpen, edge detection (Sobel, Laplace and others) and shadows. The factor mixes with the original and can take a mask.",
                     ["Picture → ＊ (type Sobel) → Viewer: finds the edges"]),
    "blender_glare": ("Glare from bright areas: bloom, ghosts, streaks, fog glow, simple star and sun beams. It has three outputs: Image (with the light added), Glare (only the light) and Highlights (only the bright areas it picked out). To decide yourself how the light is added, use the Glare output.",
                      ["Picture → ＊ (Image) → Viewer", "Picture → ＊ (Glare) → Mix (B, Screen); picture → Mix (Image): decide yourself how the light goes on"]),
    # -- keying
    "chroma_key": ("Green or blue screen keying: what is close to the key color becomes transparent. The tolerance sets how close counts, the edge softness feathers, and spill removal takes away the green light left on the edges.",
                   ["Green screen video → ＊ → Alpha Over (Foreground); background → Alpha Over (Background) → Viewer"]),
    "value_key": ("Value keying: keeps only what has a brightness between the minimum and maximum. You can view just the mask, or replace what is kept with a color. Good for removing black or white backgrounds.",
                  ["Picture → ＊ → Alpha Over (Foreground): removes the black background of an effects clip"]),
    # -- mask
    "nodes/rounded_square_mask": ("A rounded square mask (1 inside, 0 outside). The input picture is only used to set the size. Scale is the size of the square; roundness, feather, offset and angle are adjustable. Use it to crop the picture to a rounded square or to make a frame.",
                                  ["Input → Set Alpha (Image); ＊ → Set Alpha (Alpha) → Viewer: crops the picture to a rounded square", "＊ → Blur → Mix (Factor): a soft-edged area for a local effect"]),
    # -- texture
    "nodes/tex_brick": ("A brick pattern. Outputs Color and Factor (1 on the mortar). With no vector connected, image coordinates are used; numbers such as the scale and mortar size can take other nodes.",
                        ["＊ (Color) → Viewer", "＊ (Factor) → Mix (Factor): mixes only on the mortar"]),
    "nodes/tex_checker": ("A checkerboard. Two colors alternate and the scale sets how many squares. Outputs Color and Factor (1 on the squares of color 1).",
                          ["＊ (Color) → Viewer", "＊ (Factor) → Set Alpha (Alpha): transparency in a grid"]),
    "nodes/tex_curl": ("A flow field that swirls like a fluid. Streamlines draws thread-like patterns along the flow; Rate is the flow direction at each point. Multiply it by a small number and add it to coordinates to stir another picture into whirls.",
                       ["＊ (Streamlines) → Viewer", "Image Coordinates (Normalize) → Vector Math (A); ＊ (Rate) → Vector Math (Multiply 0.05) → Vector Math (Add) → Map UV (UV): stirs the picture up", "Scene Time (Seconds) → ＊ (Phase): the streamlines move along the flow"]),
    "nodes/tex_fractal_noise": ("Noise with a choice of basis and layering. The Value basis looks blocky, and Simplex has the fewest directional marks; fBM layering looks like clouds, turbulence like flames or smoke, and ridged like mountain ridges or lightning. More layers give more detail. To make the noise flow, connect a changing number to the vector or scale.",
                                ["＊ (Factor) → Color Ramp → Viewer: flames (choose turbulence layering)"]),
    "nodes/tex_gabor": ("Gabor texture: streaky noise with a direction, like hair or brushed metal. In the 2D type the direction is an angle, in 3D it is a vector.", ["＊ (Value) → Viewer"]),
    "nodes/tex_gradient": ("A gradient from 0 to 1 worked out from the vector. The types include linear, quadratic, smooth, diagonal, spherical and radial. Note that with no vector connected uniform coordinates are used, so a linear gradient only starts at the middle of the frame; to cover the frame from 0 to 1, shift and then scale the coordinates.",
                           ["＊ (Factor) → Color Ramp → Viewer: a colored gradient", "Picture → Set Alpha (Image); ＊ (Factor) → Set Alpha (Alpha): fades from transparent to opaque"]),
    "nodes/tex_magic": ("Colorful psychedelic patterns. Depth is the number of layers and distortion the strength of each.", ["＊ (Color) → Viewer"]),
    "nodes/tex_noise": ("Smooth noise (layered Perlin), like clouds, smoke or terrain. A larger scale is finer; detail is the number of layers; W is only used in 1D or 4D, and connecting time to it makes the noise change slowly.",
                        ["＊ (Factor) → Viewer", "＊ (Factor) → Color Ramp → Viewer: colored clouds", "Scene Time → ＊ (W, with 4D dimensions): the noise flows over time"]),
    "nodes/tex_points": ("Scatters dots over the frame, for stars, dust, snow or halftone dots. Blue noise dots keep their distance and look even; white noise is completely random, dense in places and sparse in others, more like a starry sky. The density can take another picture, for more dots in some places and fewer in others.",
                         ["Picture → ＊ (Value) → Mix (B, Screen) → Viewer: adds stars", "Gradient Texture → ＊ (Density): dots from sparse to dense"]),
    "nodes/tex_voronoi": ("Random points cut the frame into cells, like cracks, bubbles or stone. The F1 feature is the distance to the nearest point, and Edge Distance can draw the borders of the cells. The outputs depend on the feature.",
                          ["＊ (Distance) → Color Ramp → Viewer: colored cells"]),
    "nodes/tex_voronoi_edge": ("The Voronoi F2 − F1: black where cells meet, getting brighter inwards. A Less Than or a Color Ramp after it makes cracks, tortoiseshell patterns or glowing edges. ID and Color give each cell a value of its own.",
                               ["＊ (Value) → Math (Less Than, B = 0.05) → Viewer: crack lines", "＊ (Value) → Color Ramp → Viewer: glowing edges"]),
    "nodes/tex_wave": ("Waves in bands or rings, which noise can distort further, like wood grain or marble. The profile is sine, saw or triangle.", ["＊ (Factor) → Viewer"]),
    "nodes/tex_white_noise": ("Noise that is random at every point on its own, with no smoothness, like TV static. Use it for fine grain; for smooth, cloudy noise use Noise Texture.",
                              ["＊ (Value) → Mix (B, Overlay); picture → Mix (Image): adds grain"]),
    "blender_sensor_noise": ("The noise of a camera sensor: brightness noise and color noise, the look of a high ISO shot. Tick \"Animate\" and the noise moves.", ["Picture → ＊ → Viewer"]),
    # -- transform
    "nodes/rotate": ("Rotates the image about the middle of the frame (positive is counterclockwise). Bicubic sampling is smoother; outside the picture can be transparent, extended from the edge or repeated. The angle can take a number node, but what is connected is read as radians.",
                     ["Picture → ＊ → Viewer", "Scene Time (Seconds) → Math (Multiply) → ＊ (Angle): keeps turning"]),
    "scale": ("Scales about an anchor. An anchor of 0 is the middle of the frame and ±0.5 the edges.", ["Picture → ＊ → Viewer"]),
    "nodes/transform": ("Scale, rotate and move in one (in that order), in canvas pixels. Use it to place something in one go.", ["Picture → ＊ → Viewer"]),
    "translate": ("Moves by pixels; what goes outside the frame becomes transparent.", ["Picture → ＊ → Viewer"]),
    "nodes/crop": ("Keeps only a rectangle (X and Y counted from the bottom left, plus width and height); outside it is transparent. With \"Alpha crop\" ticked it stays in place; unticked, the cropped block is put in the middle of the frame.", ["Picture → ＊ → Viewer"]),
    "nodes/flip": ("Flips left to right and top to bottom; both can be on at once.", ["Picture → ＊ → Viewer"]),
    "nodes/map_uv": ("A UV picture decides where in the image each pixel takes its color: the UV's red and green are the coordinates (0 to 1, 0,0 is the bottom left) and blue is the alpha. Use it for distortion, refraction and warping textures. With no UV connected everything is transparent.",
                     ["Picture → ＊ (Image); UV picture → ＊ (UV) → Viewer", "Image Coordinates (Normalize) → Vector Math (add noise) → ＊ (UV): a picture distorted by noise"]),
    "blender_lens_distortion": ("The barrel or pincushion distortion of a lens, and dispersion (color fringes at the edges). \"Horizontal\" is the left-right dispersion of a projector.", ["Picture → ＊ → Viewer"]),
    # -- utilities
    "nodes/clamp": ("Holds a value between the minimum and maximum, and outputs a grayscale picture.", ["Mask → ＊ → Viewer"]),
    "nodes/float_curve": ("A value goes through a curve before it comes out; use it to change a mask's contrast, make steps or reverse it. Edit the curve in the panel at the right.", ["Mask → ＊ → Viewer"]),
    "nodes/map_range": ("Maps values from one range to another, such as a 0~1 mask to 0.2~0.8, or time to an angle. Float works on grayscale pictures; Vector maps each axis on its own.",
                        ["Scene Time (Clip progress) → ＊ (To range 0 to 360) → Rotate (Angle)"]),
    "nodes/math": ("Arithmetic on numbers: add, subtract, multiply, divide, power, trigonometry, wrap, ping-pong and more. A, B and C use the fields' numbers when not connected, and read brightness from a picture. Use it to work on time and coordinates and make all kinds of motion. For color operations use Mix.",
                   ["Scene Time (Seconds) → ＊ (operation Wrap) → another node's parameter: a loop", "Picture → ＊ (Multiply) → Viewer: multiplies the picture's brightness by a number"]),
    "nodes/combine_xyz": ("Combines three numbers into a vector (red, green, blue = X, Y, Z). Often used with Separate XYZ: take it apart, change one axis, put it back.", ["Value → ＊ (X); value → ＊ (Y) → texture (Vector)"]),
    "nodes/separate_xyz": ("Splits a vector into three grayscale pictures, X, Y and Z.", ["Image Coordinates → ＊ (X) → Viewer: a left-to-right gradient"]),
    "nodes/vector_curves": ("Each of a vector's three axes goes through a curve. 0~1 on the curve stands for -1~1; the original diagonal line changes nothing.", ["Image Coordinates → ＊ → texture (Vector): bends the coordinates with a curve"]),
    "nodes/vector_math": ("Vector arithmetic: add, subtract, multiply, divide, dot product, cross product, distance, length, scale, refract and more. Take the results of dot product, distance and length from the Value output, and the others from the Vector output.",
                          ["Image Coordinates (Uniform) → ＊ (operation Distance) (Value output) → Viewer: the distance to the middle of the frame, a round gradient"]),
    "nodes/vector_rotate": ("Rotates a vector about a center (axis angle, X / Y / Z axis, Euler XYZ). Use it to turn coordinates, and patterns turn with them. The field's angle is in degrees; a connected one is in radians.",
                            ["Image Coordinates → ＊ → texture (Vector): a rotated texture"]),
    "nodes/normalize": ("Stretches the brightness of the whole picture: the darkest becomes 0 and the brightest 1. For masks that are too faint or noise with too little contrast. A picture that is equally bright everywhere becomes all 0.", ["Noise Texture → ＊ → Viewer"]),
    "nodes/split": ("A line divides the frame in two, with image 1 on one side and image 2 on the other. The location is a point the line goes through and the rotation is its direction. Use it for before-and-after comparisons and wipes.",
                    ["Original → ＊ (Image 1); processed picture → ＊ (Image 2) → Viewer: before and after", "Value → ＊ (Location): a number moves the line"]),
    "nodes/switch": ("Picks one of two pictures: False is output when the switch is off, True when it is on. The wire that is not picked is not computed. The switch can take a number (above 0.5 is true).",
                     ["Picture A → ＊ (False); picture B → ＊ (True); Boolean → ＊ (Switch) → Viewer"]),
    "nodes/index_switch": ("An integer index picks which picture (counting from 0). Add inputs yourself by dragging a wire to the empty socket at the bottom; right-click an input to delete it. An index out of range gives no output.",
                           ["Integer → ＊ (Index); several pictures → ＊ → Viewer"]),
    "nodes/menu_switch": ("A menu picks a picture. Add options yourself (drag a wire to the empty socket at the bottom), rename them (right-click) and delete them. Use a menu Parameter input as the menu, and the Effects panel switches the whole effect at once.",
                          ["Parameter input (menu) → ＊ (Menu); differently processed pictures → ＊ → Viewer"]),
    # -- special nodes
    "special:input||": ("The clip's picture as the effect receives it; every node graph starts here. A graph has only one.", ["＊ → Blur → Viewer"]),
    "special:params||": ("Brings the effect's own parameters into the graph. Drag a wire to another node's parameter socket and that parameter becomes a field in the Effects panel, which you can adjust and keyframe; the kinds must match.",
                         ["＊ (a value) → Blur (Size X): the Effects panel gets a Size field"]),
    "special:soundsrc||": ("Takes the sound of a track, bus or Master (after effects and faders) for the analysis nodes. Choose the timeline and source on the node.", ["＊ → Level → value", "Parameter input (sound source) → ＊ (Source): each clip chooses its own in the Effects panel"]),
    "special:soundlevel||": ("Makes pictures move with sound: draw a box on the spectrum around the band to listen to (the low end of a kick drum, say), and the loudness in the box becomes 0～1. Connect the output to anything that takes a value; to change the range, add Map Range or Math.",
                             ["Sound source → ＊ → Exposure (Exposure)", "Sound source → ＊ → Map Range → Blur (radius)"]),
    "special:lfo||": ("Makes a number swing along a wave (sine, triangle, saw, square, a curve, random…) with the same settings as a clip number's LFO: double-click the node or right-click > Edit LFO…. With nothing linked into Time it uses the clip's time (seconds); link Scene Time or a number in and that number is the seconds, to speed it up, slow it down or hold it. Connect the output to anything that takes a value.",
                      ["＊ → Transform (Angle): swings back and forth", "Scene Time (Seconds) → Math (Multiply) → ＊ (Time) → Exposure (Exposure): flashes faster and faster"]),
    "special:source|waveform|": ("Puts the sound's waveform in the picture, moving with the sound. Connect a Sound source; the output is a picture with a transparent background.",
                                 ["Sound source → ＊ → Alpha Over (Foreground); Input → Alpha Over (Background)", "Sound source → ＊ → Glare → Viewer"]),
    "special:source|spectrum|": ("Puts the sound's spectrum (bars or a curve) in the picture. Connect a Sound source; the output is a picture with a transparent background.",
                                 ["Sound source → ＊ → Alpha Over (Foreground); Input → Alpha Over (Background)", "Sound source → ＊ → Mix (B): uses the shape of the spectrum to cover or add another picture"]),
    "special:source|spectrumdata|": ("Turns the loudness of each frequency into a black-and-white picture (low on the left, high on the right), so that other nodes can act on the spectrum.",
                                     ["Sound source → ＊ → Mix (Factor): the low frequencies on the left and the high ones on the right each control how much is mixed", "Sound source → ＊ → Exposure (Exposure): each column of the picture brightens with one frequency"]),
    "special:source|image|": ("Brings in a picture. It is placed and sized on the clip like a mask. Connect it to Mix or Alpha Over to lay it on top.", ["＊ → Alpha Over (Foreground); Input → Alpha Over (Background)"]),
    "special:source|video|": ("Brings in a video, placed like a mask.", ["＊ → Mix (B); Input → Mix (Image)"]),
    "special:source|compound|": ("Brings in a compound.", ["＊ → Mix (B)"]),
    "special:source|track|": ("Brings in a track of a timeline.", ["＊ → Mix (B)"]),
    "special:source|text|": ("Text: size, color, letter spacing, alignment, outline and so on. A string node can go into the Text socket and a font node into Font; it can also go into vector nodes as a vector outline.",
                             ["String → ＊ (Text); font → ＊ (Font) → Alpha Over (Foreground)", "＊ → Boolean (vector): cut holes with text"]),
    "special:source|image|svg": ("Reads an SVG picture and gives its vector outline, for vector nodes; it can also be used as a picture.", ["＊ → Boolean (vector, union)"]),
    "special:source|vector|add": ("Stacks several vectors (shapes, text, SVG, other vector nodes) into one. Add inputs yourself by dragging a wire to the empty socket at the bottom. Right-click any vector node and choose Convert to path clip: what it draws at the playhead becomes real path clips (one for every outline, with its colours) that the pen tool can edit; the node graph stays as it is.", ["Shape → ＊; text → ＊ → Alpha Over (Foreground)"]),
    "special:source|vector|boolean": ("Boolean operations on outlines: union, subtract, intersect, exclude. Use one shape to cut a hole in another.", ["Shape (large circle) → ＊ (input 1); shape (small circle) → ＊ (input 2, subtract): a ring"]),
    "special:source|vector|rotate": ("Rotates a vector, about its own center or the middle of the frame. The angle is a parameter and can take time.", ["Shape → ＊ → Viewer"]),
    "special:source|vector|move": ("Moves a vector.", ["Shape → ＊ → Viewer"]),
    "special:source|vector|scale": ("Scales a vector.", ["Shape → ＊ → Viewer"]),
    "special:source|vector|trim": ("Takes a stretch of every outline: Start and End are % of its length, and keyframes on them draw it stroke by stroke. A closed outline goes round with Offset and picks up on the other side of its start. The result is a line (the outline's own stroke, or its fill's colour); a width of 0 keeps the outline's own.", ["Shape (circle) → ＊ (End 0 → 100, keyframed) → Viewer: draws the circle"]),
    "special:source|vector|instance": ("Puts a copy of a shape on every point of Points along path: connect that to Points, and the shape to copy to Shape (its outline's centre is put on each point). Follow the direction turns the shape to the way the path goes; Scale and Turn more are added to every copy.", ["Shape (circle) → Points along path (Points 12) → ＊ (Points); Shape (star) → ＊ (Shape) → Viewer: a ring of stars"]),
    "special:source|vector|loop_out": ("The loop zone (like Blender's repeat zone): every node from the Loop start up to the Loop end is done again Rounds times: the first round takes what is connected before the start, every later round the result of the one before. The end's output is the last round's result; with Keep every round on, the results of all rounds are stacked. Any vector nodes can sit between the two (branches and booleans too), and loops can sit inside loops (starts and ends pair up like brackets). Rounds can be fed by another number. It does at most 200 rounds and stops once there are more than 4000 outlines.", ["Shape (star) → Loop start → Rotate (15°) → Scale (0.9) → Loop end (Rounds 12, Keep every round) → Viewer: a spiral"]),
    "special:source|vector|loop_in": ("The start of a loop zone: what is connected before it is the first round's input, and in every later round it gives the result of the round before. Use it with a Loop end after it; alone it only passes its input on.", ["See Loop end"]),
    "special:source|vector|line": ("A straight line through the middle (no input): Length, Rotation (clockwise), Colour and Width. The output goes into Scale, Wave, Trim path and the other path nodes, or into a Viewer or Output.", ["Line → Wave → Output: a wavy line"]),
    "special:source|vector|iteration": ("Gives a number: which round the loop is in (the first is 0), and 0 outside a loop. Use it to make every round different, for example into a rotation's angle or a wave's phase, or times a number into a scale.", ["Loop round → Math (multiply 10) → Rotate (Angle): each round turns 10 degrees more"]),
    "special:source|vector|iterate": ("The loop: copies a shape of copies. Every round the whole set is replaced by Maps copies of itself, each changed by its own scale, turn and place (place is a % of the shape's width and height, from the middle of the shape you started with), so the copies get copied too. Three maps of 50% scale with places at the lower left, lower right and top, on a triangle for 5 rounds, make a Sierpinski triangle. Rounds is how many times (Maps to the power of Rounds shapes, 4000 at most - it cuts the rounds to stay under that), and with Keep every round on every round's result stays, off only the last. With 1 map it makes a spiral.", ["Shape (triangle) → ＊ (Maps 3, Rounds 5) → Viewer: a Sierpinski triangle"]),
    "special:source|vector|measure": ("Gives one number of the outlines, as a value (a green round socket, not an outline): Length is all the outlines added up (px), Area what is filled (px², holes taken off), Width and Height the size of their box, Centre X and Y the box's centre (px from the middle of the frame, Y down), Points the path's own points and Outlines how many there are, Start X/Y and End X/Y where the first outline begins and ends. Split into and Which piece measure only one of the pieces: cut into letters / words / lines, piece 1 is the first, 2 the second... (past the last it starts over; 0 is all together); link Which piece to Loop count and every round of a loop measures the next piece; with a split, Outlines is the number of pieces. The number can go into any socket that takes one: a filter's parameters, and the number parameters of the path nodes too (a wave's height, a noise's amount…), with a Math node in between to adjust it. When the outline moves the number follows.", ["Shape (circle) → ＊ (Length) → Math (divide 100) → Wave (Wavelength): the bigger the circle the longer the waves", "Text → ＊ (Split into letters, Which piece 2, Centre X): where the second letter is, to place something else by"]),
    "special:source|vector|scatter": ("Scatters Points random points inside the outline's area (the same Seed always puts them in the same places); Minimum gap keeps them apart (fewer come out when there is no room). The output is like Points along path, so it can go into Instance on points.", ["Shape (circle) → ＊ (Points 40) → Instance on points (Points); Shape (star) → Instance on points (Shape): a circle full of little stars"]),
    "special:source|vector|grid": ("Lays a grid of Horizontal × Vertical spacing over the outline and takes its points; Grid turn turns the grid, and with Only those inside on only the points inside the outline stay. The output can go into Instance on points. A grid of more than twenty thousand points is spread out.", ["Shape (circle) → ＊ (spacing 50) → Viewer: a round dot grid"]),
    "special:source|vector|ripple": ("Repeats the outline Outlines times, each Distance per outline further out than the one before (negative: in), as lines of Line width in the outline's colour. The first is the outline itself.", ["Shape (star) → ＊ (Outlines 6, Distance -15) → Viewer: stars shrinking inwards"]),
    "special:source|vector|simplify": ("Drops the needless points of an outline: a point less than Tolerance from the line between its neighbours is taken away, and curves become straight pieces. For paths with too many points (SVG, after Noise displace), or a low-poly look.", ["Shape (circle) → ＊ (Tolerance 20) → Viewer: a polygon circle"]),
    "special:source|vector|taper": ("Turns the outline into a line whose width goes from Start width to End width, as a filled shape in the outline's colour. A closed outline becomes a ring whose width jumps where it started.", ["Shape (line) → ＊ (20 → 0) → Viewer: a pointed stroke"]),
    "special:source|vector|gradline": ("Draws the outline as a line whose colour goes from Start colour to End colour along it: it is cut into Pieces, each of one colour, so more pieces are smoother.", ["Shape (circle) → ＊ → Viewer: a coloured ring"]),
    "special:source|vector|bend": ("Bends a shape onto a path: connect the shape to bend to Shape and the path to follow to Path (the longest, if there are several). The shape's left-right runs along the path and its up-down goes away from it. Stretch to the path's length fits the shape's whole width onto the path; off, it keeps its own length. Offset along slides it along the path, Sideways offset pushes it away.", ["Rectangle (a bar) → ＊ (Shape); Shape (arc) → ＊ (Path) → Viewer: the bar bent into an arc"]),
    "special:source|vector|movepoints": ("Pushes the path's own points (where lines and curves start and end): Offset moves all of them together, Noise amount pushes each by a different amount (Seed picks the pattern, Move over time makes it wobble). The handles of curves go with their point, so curves stay curves. Apply from/to only pushes the points in that stretch of their order. While the node is selected, every point has a round handle on the preview (and on the picture behind the nodes): drag it to push the point by hand. A hand edit is added on top of the offset and noise and ignores Apply from/to; dragging it back removes it. With more than 400 points only the first have handles - put Simplify path before it.", ["Shape (star) → ＊ (Noise amount 30) → Viewer: a crooked star"]),
    "special:source|vector|vertices": ("Takes the path's own points: where its lines and curves start and end (the four corners of a rectangle, the ten corners of a star), not evenly spaced ones. Each is drawn as a dot and knows where it is and which way the path goes there, so Instance on points and Connect points can use them. Also take the curve handles draws the curves' control points too (smaller dots, not passed on).", ["Shape (star) → ＊ → Instance on points (Points): something on every corner"]),
    "special:source|vector|appearance": ("Changes how an outline looks without touching its shape. Colours only change when Change fill / Change outline is on (otherwise they stay); outline width -1 keeps the old one (4 px when there was no outline and you want one); Corner picks sharp, round or bevel.", ["Shape → ＊ (Change fill on, red) → Viewer"]),
    "special:source|vector|offset": ("Grows every outline outwards (positive) or shrinks it inwards (negative) by a distance; Corner picks sharp, round or bevel. Connect the distance to time to make it grow.", ["Shape (star) → ＊ (Distance 20) → Viewer: a fatter star"]),
    "special:source|vector|outline": ("Turns the outline's stroke (width 0 uses the stroke's own, or 4 px when there is none) into a filled shape in the stroke's colour, which you can then use in a boolean.", ["Shape (circle, outline only) → ＊ → Boolean: cut other shapes with the ring"]),
    "special:source|vector|round": ("Rounds every corner; the radius is at most half of the shorter side next to the corner. Smooth curves stay as they are. Apply from/to rounds only the corners in that stretch of the outline.", ["Shape (rectangle) → ＊ (Radius 40) → Viewer: a rounded rectangle"]),
    "special:source|vector|reverse": ("Runs every outline the other way round. Trim path, Points along path and dashes follow the outline, so they start from the other end.", ["Shape → ＊ → Trim path: drawn from the other end"]),
    "special:source|vector|mirror": ("Flips a vector left-right (or up-down, or both), about its own centre or the frame's. With Keep the original on, it stays and you get a symmetrical set; Both makes four.", ["Shape (half a heart) → ＊ (Left-right, about the frame) → Viewer: a whole heart"]),
    "special:source|vector|array": ("Makes Copies copies: each is moved, turned and scaled by the per-copy amounts more than the one before (about the middle of the whole set); the first is the original.", ["Shape (circle) → ＊ (Copies 6, Offset 50, Scale 90) → Viewer: a row of shrinking circles"]),
    "special:source|vector|random": ("Cuts the outline into pieces (letters, words, lines, or the outlines as they are) and gives every piece a random bit of its own: Offset ±, Turn ± and Scale ± are the most it can differ (either way), Lowest opacity makes some fainter, Hue ± and Lightness ± make the colours differ. Seed picks another set; the same seed always gives the same result, and linked to time it keeps jumping. On text, every letter tilts and gets a colour of its own.", ["Text clip → path effect Random per piece (Turn ± 10, Offset ± 6, Hue ± 40): every letter off by its own bit, in its own colour", "Shape (many small circles from Iterate) → ＊ (Scale ± 50, Lightness ± 30): dots of all sizes and colours"]),
    "special:source|vector|inked": ("Draws every outline as a line whose width and colour change together from the start through the middle to the end: the widths are Start, Middle and End width, Middle at sets where it is thickest (or thinnest), the colours are Start, Middle and End colour, more Steps make the colour smoother, and Offset along (linkable to time) makes width and colour flow along the line (round and round on a closed outline); turn Ease off for straight changes. Widths and the move take numbers.", ["Shape (circle) → ＊ (Start 2, Middle 30, End 0) → Viewer: a ring drawn in one brush stroke", "Path (a pen line) → ＊ (Offset along keyframed 0 → 100) → Viewer: flowing neon"]),
    "special:source|vector|stagger": ("Cuts the outline up and brings every piece into place one after the other. Split into picks letters (shapes), words, lines, or the outlines as they are; each piece starts from the state of Start offset, Start turn, Start scale and Start opacity, and Progress from 0 to 100 brings all into place; Spread sets the wait from one piece to the next (0: all at once), Random offset makes every start differ a little, From the last reverses the order. On a text clip, add the path effect Stagger and keyframe Progress 0 → 100 to fly the letters in one by one.", ["Text clip → path effect Stagger (Progress keyframed 0 → 100, Start offset 0, -60): the letters drop in one by one"]),
    "special:source|vector|twist": ("Turns the outline about a centre: Angle is how far the middle turns, less and less further out, and nothing at Reach (0 is half the outline's own size). Straight edges are bent. Centered on picks the outline's own middle or the frame's, Centre offset moves it.", ["Shape (rectangle) → ＊ (Angle 180) → Viewer: a swirled rectangle"]),
    "special:source|vector|bulge": ("As Illustrator's Pucker and Bloat: Amount over 0 bloats - the points of the outline move towards the centre and its curves bulge out (a rectangle becomes round petals, a star a soft flower); under 0 puckers - the points move out and the curves cave in (a rectangle becomes a sharp star). Straight edges are treated as curves. Every outline goes by its own centre; Centered on can make it the frame's, Centre offset moves it. The numbers get extreme fast; beyond ±100% even more.", ["Shape (rectangle) → ＊ (Amount 60) → Viewer: round puffy petals in a cross", "Shape (star) → ＊ (Amount -60) → Viewer: a sharp, caved-in star"]),
    "special:source|vector|wave": ("Pushes every outline sideways along a sine wave: Height is how far, Wavelength how long one wave is (a closed outline is fitted to a whole number of waves), Phase can follow time to make the wave flow. Apply from/to waves only the stretch of every outline between those percents, and Edge softness fades the ends.", ["Shape (circle) → ＊ (Height 10, Wavelength 40) → Viewer: a scalloped circle"]),
    "special:source|vector|noise": ("Pushes every point of the outline with smooth noise: Amount is the most it moves, Noise size how wide one bump is, Seed picks another pattern, and Move animated makes the outline boil. Apply from/to and Edge softness work as in Wave.", ["Shape (circle) → ＊ (Amount 8, Move 0 → 5 keyframed) → Viewer: a wobbling hand-drawn circle"]),
    "special:source|vector|connect": ("Joins the points of Points along path with a line, one after another (Closed goes back to the first), in the points' colour. Smooth turns the straight lines into a curve through every point; Fill fills it.", ["Shape (star) → Points along path (7) → ＊ → Viewer: a seven-pointed star"]),
    "special:source|vector|points": ("Takes Points points spaced evenly along every outline (Start and End limit the range), each drawn as a dot in the outline's colour. All the way round a closed outline the last point does not land on the first.", ["Shape (circle) → ＊ (Points 12) → Viewer: a ring of dots"]),
    "special:font||": ("Gives a font file; it only goes into a text node's Font.", ["＊ → Text (Font)"]),
    "special:string||": ("Gives a piece of text; it only goes into a text node's Text. To change the words, change this node without going into the text node.", ["＊ → Text (Text)"]),
    "special:viewer||": ("Connect any node's output to it and the editor's preview shows that node's result, handy for checking the steps in between. It is not exported; what is exported is always the Output node.",
                         ["Any node → ＊: see that node's result"]),
    "special:reroute||": ("A bend in a wire; the picture passes through unchanged. Use it to tidy long or messy wires, or to branch one output to several places.", ["Node → ＊ → several nodes"]),
    "special:frame||": ("Draws a frame around a group of nodes, with a title or note. Only for tidiness; it does not change the result.", []),
}

GUIDES = {**GUIDES_EDIT, **GUIDES_FX}

SECTIONS = {
    "sec:edit": ("Editing", "Arrange media on the timeline, place it in the preview and cut it the way you want. You need nothing about effects or nodes for this section.",
                 ["guide:controls", "guide:project", "guide:editing", "guide:preview", "guide:design", "guide:pen", "guide:compound",
                  "guide:sound"]),
    "sec:fx": ("Effects", "Add grading, blur, distortion and the like to clips, make them change over time, and even write new ones. You need nothing about nodes for this section.",
               ["guide:effects", "guide:keyframes", "guide:driven", "guide:expr", "fx", "format"]),
    "sec:nodes": ("Nodes", "Build effects piece by piece with nodes. Start with \"What are nodes\" and read in order; after that come the data types, the wiring rules and a description of every node, to look things up.",
                  ["guide:nodes", "guide:first", "guide:editor", "guide:sound_nodes", "guide:pathfx", "types", "rules", "guide:blender", "nodes"]),
}
