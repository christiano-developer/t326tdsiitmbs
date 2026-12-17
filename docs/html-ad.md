# 10-second animated ad in one HTML file

A general workflow for a short, silent, self-contained ad that plays in a browser with no internet.

Build it in two passes:

1. **Version 1, SVG:** simple drawn shapes. Use it to get the story and timing right.
2. **Version 2, realistic:** the same story, with rendered pictures in place of the drawings. This pass is optional.

A clear story matters more than realism. If time is short, stop after version 1.

---

## 1. Read the rules and write them down

Fill this in before designing anything.

| Question | Your answer |
|---|---|
| Maximum file size, in bytes | |
| Frame size, in pixels | |
| How many seconds will viewers see? | |
| Is sound allowed? | |
| Is the internet available when it plays? | |
| Are clicks or scrolling allowed? | |
| What must not appear (name, ID, requests for votes)? | |
| Exact product facts you were given | |
| Deadline | |

**Use only the product facts you were given.** Check each line of text against them. "Long-lasting" does not mean "permanent", and words like "best", "free" or "guaranteed" are new claims.

## 2. Find one idea

Finish this sentence:

> Everyone hates it when ______, and this product fixes it.

- Choose a problem your audience has actually had.
- Skip the first idea everyone will think of.
- Use one problem and one fix. Ten seconds has no room for more.
- If there is no sound, turn sounds into words on screen.

## 3. Plan the timeline

| Time | Purpose | On-screen text |
|---|---|---|
| 0–2 s | Set the scene | 3–4 words |
| 2–5 s | Show the problem | 3–4 words |
| 5–6 s | Reveal the brand name | The name |
| 6–8 s | Show the product fixing the problem | One key fact |
| 8–10 s | Name, key fact and price | Hold still so people can read it |

Keep the text large. Phones may show the frame at about half size.

## 4. Build version 1 with SVG

### The structure

```text
HTML file
├── <style>    CSS: the font, and filling the screen
├── <svg>      the drawing: one group per scene
└── <script>   JavaScript: the clock that moves everything
```

| Part | Job |
|---|---|
| SVG | What you see |
| CSS | Page setup |
| JavaScript | What moves, and when |

### A working starter file

Save this as `ad.html` and open it in a browser.

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>My ad</title>
<style>
  html, body { margin: 0; height: 100%; overflow: hidden; background: #123; }
  svg { display: block; width: 100vw; height: 100vh; }
  text { font-family: sans-serif; font-weight: 800; }
</style>
</head>
<body>
<svg viewBox="0 0 600 600">
  <g id="scene1">
    <rect width="600" height="600" fill="#27357A"/>
    <text id="line1" x="300" y="300" text-anchor="middle" font-size="64" fill="#fff">The problem</text>
  </g>
  <g id="scene2">
    <rect width="600" height="600" fill="#FFC914"/>
    <circle id="product" r="90" fill="#D5145F"/>
    <text x="300" y="130" text-anchor="middle" font-size="64" fill="#123">Brand name</text>
    <text x="300" y="540" text-anchor="middle" font-size="44" fill="#123">One key fact</text>
  </g>
</svg>
<script>
  const $ = id => document.getElementById(id);
  // progress from 0 to 1 between times a and b
  const P = (t, a, b) => Math.min(1, Math.max(0, (t - a) / (b - a)));
  // value between a and b at progress k
  const L = (a, b, k) => a + (b - a) * k;
  // easing: goes slightly too far, then settles
  const back = k => 1 + 2.7 * (k - 1) ** 3 + 1.7 * (k - 1) ** 2;
  const show = (id, on) => $(id).style.display = on ? "" : "none";

  // Draw the ad exactly as it looks at t seconds
  function render(t) {
    show("scene1", t < 5);
    show("scene2", t >= 5);
    $("line1").setAttribute("transform", `translate(0 ${L(-400, 0, back(P(t, 0.1, 0.5)))})`);
    $("product").setAttribute("transform", `translate(300 320) scale(${back(P(t, 5.2, 5.6))})`);
  }

  let start = null;
  function loop(now) {
    if (start === null) start = now;
    render((now - start) / 1000);
    requestAnimationFrame(loop);
  }
  render(0);
  requestAnimationFrame(loop);
</script>
</body>
</html>
```

### Why use one `render(t)` function?

- One clock controls everything, so the scenes stay in sync.
- The picture depends only on the time, so you can jump to any moment and check it.
- If viewers look away and come back, the ad is still at the right point.

### Useful techniques

- **Easing:** movement that slows down or overshoots slightly looks natural. Constant speed looks robotic.
- **Overlapping scenes:** start the next scene just before the last one ends, so it can slide or wipe over it.
- **Front and back layers:** draw a container in two pieces and put the object between them. It will look like it goes inside.
- **Speeding up:** make repeated events come faster to build tension.
- **Holding the end:** keep the last frame on screen instead of looping.

## 5. Check version 1

Ask someone who hasn't seen it to watch once, then ask:

1. What is the product called?
2. What problem does it solve?
3. What does it cost?

If they miss one, fix the story or timing now. Changes are much cheaper at this stage.

## 6. Build version 2 with realistic pictures

Keep the timeline, text and `render(t)` function. Replace only the drawings.

### The new structure

```text
HTML file
├── <style>    CSS: the canvas and the SVG both fill the screen
├── <canvas>   bottom layer: pictures and live effects
├── <svg>      top layer: the text, always sharp
└── <script>   the pictures stored as text, plus the animation
```

- **SVG** is like paper cut-outs: the shapes stay there and you move them.
- **Canvas** is like a whiteboard: JavaScript repaints it every frame.

### Steps

1. **Make the pictures.** Model the objects in a 3D tool such as Blender, which is free. Python scripts can drive it. Photos you took yourself also work.
2. **Render objects separately** with transparent backgrounds, so you can move them independently.
3. **Crop** the empty space around each picture.
4. **Compress** to WebP.
5. **Convert to base64**, which turns the picture into text that can live inside the file.
6. **Draw** the pictures on the canvas inside `render(t)`.

### Putting a picture inside the file

Python, to convert the picture:

```python
import base64
from PIL import Image

Image.open("picture.png").save("picture.webp", quality=50, method=6)
text = base64.b64encode(open("picture.webp", "rb").read()).decode()
print(len(text), "bytes once inside the HTML")
```

JavaScript, to use it:

```js
const img = new Image();
img.onload = () => startAd();   // start the clock only after the pictures load
img.src = "data:image/webp;base64," + text;
// then, inside render(t):
ctx.drawImage(img, x, y, width, height);
```

Fonts can be stored the same way. Use an open-licence font and keep only the letters you need.

### What to store and what to draw live

| Store as a picture | Draw with code |
|---|---|
| Products, people, backgrounds | Rain, water, sparks, dust |
| Anything needing realistic light | Shadows, gradients, film grain |
| A few frames of a complex movement, played like a flipbook | Simple movement, rotation and scaling |

Effects drawn with code cost very little file size.

## 7. Fit the size limit

Base64 makes pictures about **33% bigger**, so plan for it:

```text
space for pictures = (size limit - code - fonts - safety margin) x 0.75
```

If the file is too big, try these in order:

1. Save blurred or fast-moving pictures at a lower resolution. Nobody will notice.
2. Lower the WebP quality on backgrounds first, and on the main product last.
3. Use fewer flipbook frames.
4. Minify the JavaScript with a tool such as Terser. Keep a readable copy.
5. Remove unused letters from the font.

Leave 1–2% of the limit free. Measure **bytes**, not characters: `wc -c ad.html`.

## 8. Test it

- Plays by itself when opened
- Works with the internet off
- Makes sense with no sound
- Text is readable at phone size (about 320 px wide)
- The final message stays on screen for at least 1.5 seconds
- Every claim matches the given facts
- No name, ID or request for votes
- File is under the byte limit
- No errors in the browser console
- Looks right on a real phone
- Looks right in the official preview, if there is one

**Test inside a restricted frame.** An ad may be shown in a sandbox that blocks some features. This page copies that setup:

```html
<iframe sandbox="allow-scripts" src="ad.html" width="600" height="600"></iframe>
```

**Check single moments.** Take screenshots at about 12 different times and look at them side by side. Problems that flash past in motion are obvious in a still.

## 9. Problems we ran into

| Problem | Fix |
|---|---|
| An object looked like something else | Show it to someone without context and change its outline |
| One object moved before another had finished | Check frames 0.1 s apart and shift the start time |
| The realistic version went over the size limit | Shrink the fast-moving frames first |
| Small details vanished after compression | Make them darker and thicker before rendering |
| Text was hard to read over a busy background | Move background objects away from the text |
| Effects contradicted the message | Watch each scene asking "does this picture agree with the words?" |
| A catchy line promised more than the facts | Rewrite it to say what the product is for |

## 10. Prompts for an AI tool

Check first that AI tools are allowed, and check everything they produce.

**Version 1:**

```text
Make a [10]-second silent ad as ONE HTML file under [size limit] bytes.
It is shown at [width]x[height], offline, with no clicks or scrolling, and starts by itself.

Product facts (use ONLY these, do not invent any): [facts]
Audience: [who]
Story:
- 0-2s: [scene]
- 2-5s: [problem]
- 5-6s: [brand name reveal]
- 6-8s: [product fixes the problem]
- 8-10s: [name, key fact, price]

Use inline SVG, CSS and JavaScript. Control everything with one render(t) function.
Make the text readable on a phone. Hold the last frame.
Show me screenshots at several times, and tell me the file size in bytes.
```

**Version 2** (the tool must be able to run code):

```text
Keep the same story, timing and text. Replace the drawings with realistic 3D renders.
Render the objects separately with transparent backgrounds, compress them as WebP,
and embed them as base64. Draw them on a canvas, with the SVG text on top.
Draw effects such as [rain, shadows] live with code.
Stay under [size limit] bytes. Test it offline in a sandboxed iframe.
```

**Final check:**

```text
Check this ad against these rules: [paste rules].
List every claim it makes, in words or pictures, and whether the given facts support it.
```

## 11. Explain it in 20 seconds

> "It's one HTML file. SVG is the text and drawings, CSS makes it fill the screen, and JavaScript is the clock. For every frame, one function draws the ad for that exact second. In the realistic version, the pictures are converted to text and stored inside the same file, so it works with no internet."
