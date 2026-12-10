"""Basics: the English wiki's new pages of the second level - the same pages, with the same parts, as wikibasic.py."""

GUIDES_BASIC = {
    "guide:text_style": ("Text styles", """<h1>Text styles</h1>
<p>An outline, a shadow or a box behind the letters keeps text readable on any picture. Once you have a look you like, you can save it and use it every time.</p>
<h3>Outline, shadow, box</h3>
<p>Select a text clip and pick the <b>Look</b> tab at the top of the Properties panel:</p>
<ul>
<li><b>Fill and outline</b>: Fill is the colour of the letters; tick Enabled under Outline to draw a line around their edges, with its colour, width, whether it sits inside or outside the letters, and dashed styles. White letters with a black outline show on light and dark pictures alike.</li>
<li><b>Shadow</b>: tick Enabled for a shadow behind the letters; set its colour (with transparency), which way it falls and how blurred it is.</li>
<li><b>Background</b>: tick Enabled for a box behind the text (like a caption bar); the padding is the room between the letters and the edge of the box, the radius rounds its corners.</li>
</ul>
<p align="center"><img src="shot:basic_text_look"></p>
<p>Every setting has its ◆ for keyframes, so the outline can fade in, for example (see [[guide:keyframes|Your first animation: keyframes]]).</p>
<h3>Ready-made styles</h3>
<ol>
<li>Open the Basic objects panel and pick Text.</li>
<li>It holds White, Black outline, Black box, Shadow…, and moving ones too (Fade up by letter, Typewriter and so on).</li>
<li>Drag a style onto the timeline: it becomes a new text clip with that look; just change the words.</li>
</ol>
<h3>Saving your own style</h3>
<ol>
<li>Select the text clip you set up on the timeline.</li>
<li>At the top of the Basic objects panel switch to My Library and pick Text style.</li>
<li>Press Save current text and give it a name. The font, colours, outline, shadow and box are all kept.</li>
</ol>
<p>Then right-click the style: Apply to the selected text gives the selected text clips this look; Add text with this style adds a new one at the playhead. Styles live in the Library, so every project can use them.</p>
<h3>Try it yourself</h3>
<ol>
<li>Make a title in white letters with a 4 px black outline and a soft shadow.</li>
<li>Save it as My title.</li>
<li>Add another text clip and give it the same look with Apply to the selected text.</li>
</ol>
<p>More typesetting (letter and line spacing, text boxes) comes in Intermediate, in [[guide:text_layout|Typesetting text]].</p>"""),

    "guide:transitions": ("Making transitions", """<h1>Making transitions</h1>
<p>A <b>transition</b> is how one clip turns into the next: a slow cross-fade, a push, a flash. KiaseCut has <b>no</b> list of transitions to drop between two clips yet; you make them yourself with keyframes and effects. It is not hard, and any look you want can be made.</p>
<h3>Cross-fade (the most used)</h3>
<p>The first picture fades out while the second one fades in.</p>
<ol>
<li>Put the <b>second</b> clip on the <b>track above</b> the first, so the two overlap a little (say 1 second).</li>
<li>Select the second clip and put the playhead at its start.</li>
<li>In the Properties panel's Look tab set Opacity % to 0 and press its ◆.</li>
<li>Move the playhead 1 second on ({{key:play.forward_second|Shift+→}}) and set the opacity to 100. A value that already has keyframes gets one at the playhead by itself when changed; no need to press ◆.</li>
<li>Play it: during the overlap the second picture slowly covers the first.</li>
</ol>
<p>Why the track above? Upper tracks cover lower ones: as it goes from clear to solid, the picture below is slowly covered.</p>
<h3>Push and zoom in</h3>
<p>The same way, with other values:</p>
<ul>
<li><b>Push in from the right</b>: at the start of the second clip set Position X to 2 and press ◆ (0 is the middle of the picture, 1 its right edge, so 2 is outside it); half a second later set it back to 0 (a keyframe is added by itself).</li>
<li><b>Zoom in</b>: Scale from 0 to 1 (1 is the original size).</li>
<li><b>Fade in from black</b>: opacity 0 at the start of the clip, 100 a second later, with nothing underneath: it fades in from black.</li>
</ul>
<h3>Transitions made of effects</h3>
<p>Effects work as transitions too: a moment of blur or a white flash around the cut.</p>
<ol>
<li>Put the playhead a little before the cut between the two clips.</li>
<li>Effects menu ▸ Add effect clip (at playhead) ▸ pick an effect (Blur or Flash, say). It is an <b>effect clip</b> on the timeline that works on every picture below it.</li>
<li>Stretch the effect clip to cover a little before and after the cut.</li>
<li>Select it, and in the Effects panel set Effect mix % to 0 at its start and press ◆, then change it to 100 at the cut and 0 at its end (keyframes are added by themselves).</li>
</ol>
<p>The built-in Shatter effect has Reverse (reassemble): one picture breaks apart and the next one comes together, which also makes a good transition.</p>
<h3>Using one again</h3>
<p>A finished transition (an effect clip on an upper track, for example) can be wrapped in a [[guide:compound|compound]] and saved with right-click ▸ Save to Library, ready to drag into any project.</p>
<p>Transitions in drafts imported from CapCut are not imported; make them again in KiaseCut.</p>
<h3>Try it yourself</h3>
<ol>
<li>Make a 1 second cross-fade between two pictures.</li>
<li>Push a third picture in from the right.</li>
<li>Fade the end of the video out to black over 2 seconds.</li>
</ol>"""),

    "guide:speed": ("Speed", """<h1>Speed</h1>
<p>Fast forward, slow motion, holding one frame: select a video (or sound, or compound) clip and pick the <b>Time</b> tab at the top of the Properties panel.</p>
<h3>Faster, slower</h3>
<ul>
<li><b>Rate</b>: 2 × is twice as fast, and the clip becomes half as long; 0.5 × is half as fast, and the clip twice as long. Drag it or type a number (from 0.01 × to 100 ×).</li>
<li><b>Length</b>: type the seconds you want and the rate follows, to fit a 12 second video into an 8 second gap, for example.</li>
<li><b>Keep pitch</b>: when ticked, the sound does not go higher or lower with the speed (unlike a tape). Untick it and fast sound gets squeaky, slow sound deep.</li>
</ul>
<p align="center"><img src="shot:basic_speed"></p>
<p>The same footage is always played, only faster or slower, so changing the rate changes the length of the clip; the clips after it do not move by themselves.</p>
<h3>Speed curve</h3>
<p>Tick <b>Speed curve</b> and a curve appears below it: the left is the start of the clip, the right its end; higher is faster.</p>
<ul>
<li>Double-click to add a point and drag points to change the speed; right-click a point to remove it.</li>
<li>Low in the middle and high at the sides, for example: fast at both ends, slow motion in between.</li>
<li>While you drag, the new length of the clip is shown below; it only changes when you let go.</li>
</ul>
<h3>Freeze frame: holding one frame</h3>
<p>Tick <b>Freeze frame</b> and the whole clip stays on one frame, like a picture (with no sound). The frame box beside it picks which frame, or put the playhead on the picture you want and press Playhead.</p>
<p>To stop a video halfway: split it with {{key:edit.split|Ctrl+B}} where it should stop and freeze the second half.</p>
<h3>Reverse</h3>
<p>KiaseCut cannot play a clip backwards yet.</p>
<h3>Preview playback speed is something else</h3>
<p>{{key:play.slower|J}} / {{key:play.pause|K}} / {{key:play.faster|L}}: {{key:play.slower|J}} slows the preview down, {{key:play.pause|K}} pauses, {{key:play.faster|L}} speeds it up (0.25 × to 4 ×); the preview's Playback settings have them too. This only helps you watch faster or more closely; it <b>does not change</b> the clips or the export.</p>
<h3>Try it yourself</h3>
<ol>
<li>Set a video to 2 × and listen with and without Keep pitch.</li>
<li>Make a video exactly 5 seconds long with Length.</li>
<li>Make a speed curve that is slow in the middle.</li>
<li>Hold the last frame of a video for 2 seconds (split + freeze frame).</li>
</ol>"""),

    "guide:subtitles": ("Subtitles", """<h1>Subtitles</h1>
<p>In KiaseCut, subtitles are <b>a row of text clips on one track</b>, one per line. The Subtitles panel changes the words of all of them at once.</p>
<h3>Making subtitles</h3>
<ol>
<li>Keep one track for subtitles. Make the first line with {{key:edit.text|Ctrl+T}} and set its font, size and place (usually low in the picture); the Black box [[guide:text_style|text style]] works well.</li>
<li>Stretch it to as long as that line is spoken.</li>
<li>Select it, press {{key:edit.duplicate|Shift+D}} to duplicate it, drag the copy to the next line's time and stretch it to fit. Do every line like this; leave the words for later.</li>
</ol>
<p>This way every line looks the same.</p>
<h3>Changing all the words at once</h3>
<ol>
<li>Select every text clip on the subtitle track: right-click the track's name ▸ Select all clips on the track (or Ctrl / Shift + click, or drag a box).</li>
<li>Open the Subtitles panel: each clip's words are one line, in time order.</li>
<li>Type your changes. A line break inside one clip is written <code>\\n</code>.</li>
<li>Press Apply (Ctrl+Enter). It only works when there are exactly as many lines as clips; Revert drops your changes.</li>
</ol>
<p>This is the fastest way to paste in a script: time the clips first, then paste every line at once.</p>
<h3>Good to know</h3>
<ul>
<li>The Subtitles panel only changes <b>text clips</b> on <b>one track</b>; when other clips or other tracks are selected, it says so.</li>
<li>Subtitle files such as SRT cannot be imported or exported yet. Subtitles in drafts imported from CapCut become ordinary text clips, which the Subtitles panel edits just the same.</li>
</ul>
<h3>Try it yourself</h3>
<ol>
<li>Make one subtitle and {{key:edit.duplicate|Shift+D}} two more.</li>
<li>In the Subtitles panel change all three to your own lines and press Ctrl+Enter.</li>
</ol>"""),

    "guide:smooth": ("A choppy preview: proxies and preview quality", """<h1>A choppy preview: proxies and preview quality</h1>
<p>With big footage (4K, very long videos) or many effects, the preview may stutter. These settings only make the <b>preview</b> smoother; <b>the export looks the same</b>.</p>
<h3>Preview quality</h3>
<p>The 1× menu under the preview:</p>
<ul>
<li><b>1×</b>: drawn at the project's full resolution, the sharpest and the hardest work.</li>
<li><b>1/2×, 1/4×</b>: drawn at half or a quarter of the size, much faster. While editing you rarely see a difference.</li>
<li><b>Auto</b>: follows the size of the preview: a small preview is drawn smaller.</li>
</ul>
<h3>Proxies</h3>
<p>Some videos (long ones from phones and cameras above all) only hold a whole picture every few seconds, so moving the playhead means working forward from the last one, which is slow. A <b>proxy</b> is a small temporary copy KiaseCut makes of such a video in the background; the preview reads it when you jump around, and it is smooth again.</p>
<ul>
<li>Nothing to do by hand: videos of 720 lines or more with a whole picture less than once a second get one in the background after import; until it is ready, the original is used.</li>
<li>Proxies are at most 540 lines high, so they are only used at preview quality 1/2× or 1/4×; at 1× the original is read.</li>
<li>The export always uses the originals.</li>
<li>The switch is [[set:system/preview_proxy|Preview proxies for long videos in File ▸ Settings… ▸ System]]; {{setting:preview_proxy|it is on by default}}.</li>
</ul>
<h3>RAM preview cache</h3>
<p>Drawn frames stay in memory, so they show at once when played again or scrubbed to. The <b>green line</b> under the timeline's ruler shows what is ready. While nothing plays, KiaseCut draws the frames after the playhead (or the chosen range) ahead of time. How much memory it may use is set in [[set:system/ram_share|Settings… ▸ System]].</p>
<h3>A big cache</h3>
<p>Waveforms, proxies and drawn pictures are kept in the project's cache. When it takes too much room, File ▸ Clear project cache… removes them; your media and the project are untouched, and they are made again when needed.</p>
<h3>Still choppy</h3>
<p>Look at In use under [[set:system/gpu_used|Settings… ▸ System]]: a name like llvmpipe means the CPU is drawing; see the graphics card part of [[guide:settings|Settings]].</p>
<h3>Try it yourself</h3>
<ol>
<li>Set the preview quality to 1/2× and play the same part again: is it smoother?</li>
<li>Play a part with effects twice and watch the green line under the ruler.</li>
</ol>"""),

    "guide:sound_basic": ("Sound: detach, normalize, noise reduction", """<h1>Sound: detach, normalize, noise reduction</h1>
<p>The three things you do with sound most often: take a video's sound out, make every clip equally loud, and remove a hiss in the background. All of it works on the Edit page.</p>
<h3>Detach audio</h3>
<p>A video clip's sound goes with its picture. To edit the sound on its own (cut the picture but keep the sound, or let the sound start a little before the picture), take it apart:</p>
<ol>
<li>Right-click the video clip ▸ <b>Detach audio</b>.</li>
<li>The sound becomes a clip on an audio track below, at the same place and length; the video clip goes silent. Its volume and the volume's keyframes go with the sound.</li>
</ol>
<p>Recordings with several sound tracks (two microphones, say) show Detach all audio tracks instead, and each becomes a clip of its own.</p>
<h3>Normalize</h3>
<p>Sound recorded at different times is not equally loud. <b>Normalize</b> brings the part of the sound a clip uses to one target by itself:</p>
<ol>
<li>Select a sound clip (or a video clip with sound) and tick Normalize in the Properties panel's Sound tab.</li>
<li>Pick how: <b>Peak</b> brings the loudest point to a number of dB; <b>Loudness (LUFS)</b> makes the whole clip <b>sound</b> equally loud, which suits speech better.</li>
<li>The ▾ holds common targets: YouTube / Spotify −14 LUFS, Podcast −16, broadcast −23.</li>
</ol>
<p>The volume still works as before, on top of the normalizing. To make all the speech in a video equally loud, give every spoken clip the same LUFS target.</p>
<h3>Noise reduction</h3>
<p>A steady noise under a recording (hiss, air conditioning, hum) can be pushed down with the <b>Noise reduction</b> effect:</p>
<ol>
<li>Select the noisy clip: the Effects panel shows the effects of its sound.</li>
<li>Drag Noise reduction from the Sound effect presets panel onto the clip (or press + Add effect in the Effects panel ▸ Voice ▸ Noise reduction).</li>
<li>Play and listen, then set Reduction (how far down), Sensitivity (higher removes more; too high and voices get thin) and Smooth.</li>
</ol>
<p>Noise reduction finds the noise itself, with no sample needed: for each pitch it takes the quietest sound of the last 1.5 seconds or so as the noise, so it is still learning in the first second or two, and a sound that stays exactly the same for a long time (a held note, a hum) is taken for noise too.</p>
<p>The other sound effects (EQ, compressor, reverb…) and the whole mixer are in Intermediate's [[guide:sound|The Sound page and the mixer]].</p>
<h3>Try it yourself</h3>
<ol>
<li>Detach a video's sound, then shorten the video and keep the sound.</li>
<li>Normalize two recordings of different loudness to −16 LUFS and listen: are they equally loud now?</li>
<li>Put noise reduction on a recording with a hiss and compare it on and off (the switch beside the effect).</li>
</ol>"""),
}
