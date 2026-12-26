Context: robot-01..13.svg in this directory. Client feedback so far:
- 01–07 too cartoony/generic, thick outlines. 08–10 right mood (serious, sleek, flat tonal shading, no outlines) but too detailed. 11–13 too bare; 13 was closest.

Research takeaways (Octocat, Android Bugdroid, Go Gopher, mascot design guides):
1. The mark lives or dies by ONE distinctive silhouette that is recognisable filled solid black at 32px.
2. Mascots are modular: a few clear components (head, face plate, ear, antenna/hat) with no ornament.
3. Medium detail: ~15–25 shapes. Form comes from 3 flat tones (light, shade plane, dark), plus one or two signature details. No screws, vents, labels or seams for decoration.
4. The silhouette should carry meaning about the product, here AI security.

So each robot's silhouette must itself be a security symbol. Draw robot-14.svg … robot-16.svg:
- robot-14 "Keyhole": circular helmet head on a trapezoid torso, so the whole robot outline is a keyhole. Dark visor across the head with two thin eye bars, one of them yellow. Ear discs on both sides of the head.
- robot-15 "Padlock": the head is a padlock body (rounded rect), and the shackle arc on top doubles as the robot's antenna or handle. Dark faceplate with an angled lower cut (like robot-09's), two eye bars. The Santa hat hangs hooked on the shackle.
- robot-16 "Shield": an android helmet whose outline is a shield (flat top, sides tapering to a soft point at the chin). Dark faceplate following the shield shape, two eye bars, a short neck and a shoulder line underneath.

Shared rules:
- Palette: face #F9FAFC, shade plane #D5DBE3, deep shade #B9C0CA, dark #23262C / #16181D, hat red #D8343A, hat shade #B3242A, hat trim and pom-pom #F9FAFC. Yellow #E2B714 on exactly ONE element.
- Light from top-left: one flat shade plane on the right side of the head and hat, plus at most one highlight facet on the faceplate (a #3A3F48 sliver).
- Santa hat: about 1/3 of the head width, slightly askew, clearly readable at 32px, with a curved tip and a pom-pom.
- Serious, calm, competent: no smile, no cheeks, no arms waving.
- No outlines, gradients, filters, shadows, <text>, raster. viewBox 0 0 512 512, <title>, transparent background, robot fills ~80% of the canvas, centred.
Process: render with rsvg-convert at 512 and 32 px, plus a solid-black silhouette test (fill everything #000). Iterate until the silhouette reads as keyhole / padlock / shield AND robot, and the 512 version looks like polished brand art. Delete any PNGs you create. Append one line per robot to CONCEPTS.md.
