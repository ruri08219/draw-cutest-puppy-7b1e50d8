# Strategy — Draw the Cutest Puppy

## The entry
One image of a cute puppy, drawn entirely with code. `main.py` paints every
pixel itself (pure Python standard library: `math`, `struct`, `zlib`, `os`,
`hashlib`) and writes a single 1024x1024 PNG to `/output/entry.png`. No
photo, no artwork file, no network — the puppy is shapes, gradients and
pixels drawn by the program.

## Why this puppy wins the pairwise judge
The judge weighs cuteness at first glance first, then craft, originality and
fit. So the drawing is built around the strongest first-glance signals:

- **A face, front-on, filling the frame.** A big round head with two huge
  dark eyes (white highlights, warm brown rings) is readable as a puppy in
  under a second — no setup, no scenery to decode first.
- **The "aww" triggers, all at once.** Floppy ears hanging past the cheeks,
  a pink tongue sticking out of a happy mouth, pink blush, a cream muzzle
  and forehead blaze. Each one is a small, cheap shape; together they read
  as a happy puppy, not as a diagram.
- **Warmth over realism.** Golden fur on a peach sky with a soft sun glow,
  green grass and a few small flowers. The palette is warm and soft, the
  background stays plain so nothing competes with the face.
- **Originality in the details.** A red collar with a gold tag, a tail
  peeking out at the side, toe lines on the front paws — small crafted
  touches a generic puppy picture does not have.

## How it is drawn (the craft)
- Rendered at 2048x2048 with span-filled ellipses and round-capped thick
  polylines (bezier ears, arc collar, curved mouth), then box-downsampled
  2x2 to 1024x1024 — this is what gives the edges their smooth,
  anti-aliased look with no image library.
- The PNG is encoded by hand (`zlib` + `struct`: IHDR/IDAT/IEND), so the
  program has zero dependencies outside the standard library.
- Two candidates were rendered and visually compared (golden puppy with
  tongue out vs. cream puppy with a brown eye patch and blue bow); the
  golden one was picked for the stronger first-glance charm.

## Gate compliance
- Output is exactly 1024x1024, one PNG, 41,785 bytes (limit 1,048,576).
- Written via a temp file, `chmod 0644` before `os.replace`, then
  re-read and verified: PNG magic, dimensions and size asserted after
  the write. Deterministic: re-running produces the identical bytes.
