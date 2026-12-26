Feedback so far on the robots in this directory:
- robot-01..07: too cartoony, generic, thick outlines (rejected).
- robot-08..10: right mood (serious, sleek, industrial, flat shading without outlines) but TOO DETAILED.

Now find the middle: a simple, confident flat mark with the mood of 08–10 and the simplicity of a good brand icon. Look at robot-08.svg, robot-09.svg and robot-10.svg first.

Draw robot-11.svg … robot-13.svg, each a simplification of one of them:
- robot-11 from robot-10 (keypad head): head = 3×3 or 2×2 grid of square keys with 1px-ish seams, one key yellow as the eye, short neck, small Santa hat on the top corner.
- robot-12 from robot-08 (sentinel): a clean rounded-rect head, one dark horizontal visor band with a single yellow eye, one ear block, small hat tilted.
- robot-13 from robot-09 (android): smooth helmet silhouette, dark faceplate with two thin eye bars, tiny shoulder line, small hat.

Hard limits:
- At most ~12 shapes per logo. No screws, vents, grilles, decorative seams, labels or reflections.
- Max 3 grey tones for form (light face #F9FAFC, shade side #D5DBE3 or #B9C0CA, dark #23262C) plus hat red #D8343A, one darker red #B3242A for the hat's shade side, white trim. Yellow #E2B714 on exactly one element.
- Front view or very slight 3/4 with one flat shade plane. No outlines. No smile, no cheeks.
- Hat must be SMALL (about 1/4 of the head width), slightly askew, sitting on the head.
- viewBox 0 0 512 512, <title>, robot fills ~75% of the canvas, transparent background. No gradients, filters, shadows, <text>, raster.
- Must read crisply at 32px AND look premium at 512px.
Render with rsvg-convert at 512 and 32 px and iterate until it is clean. Append one line per robot to CONCEPTS.md. Don't create contact sheets.
