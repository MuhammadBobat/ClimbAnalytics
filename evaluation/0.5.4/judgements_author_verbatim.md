# Author's judgements of the 20 blind B-versus-C sheets (step 0.5.4), verbatim

Saved 2026-12-15 at the author's request, **before the panel key was opened**.
P1 and P2 are the panel labels on the sheets (`sheets/F01.png` to `F20.png`);
which arm is which was not known when this was written. Both blocks below are
copied word for word from the author's messages in the session (spelling and
wording unchanged). No rule for turning these into counts has been written.

## 1. Per-frame judgements (the author's pasted message)

```text
F01: P2 detects the volumes, whereas P1 does not. P1 also detects the person’s torso and head as 2 other holds, but all other holds (normal holds + descent are correct) P2 wins here.
F02: Very similar here, but P2 also detects part of the persons hand as a hold. P2 also loses 1 volume, treating it as a hold, but still better than P1 which picks up 0/3 volumes
F03: Exact same as F01. P1 picks up players torso as a hold. Both also dont recognise the hold that the persons hand is touching, but I assume this is okay since when we use the tool, we would start with just the wall. P1 also does not detect some small holds on volumes. It also does not detect the volumes first and foremost.
F04: This time, P2 detects torso as a hold. P2 also detects a volume as a hold this time, but picks up the other 2 volumes correctly. They both incorrectly detect the persons foot as a hold. P1 catches all 3 volumes this time, as well as the small screw on holds on top of them, and does not catch torso as a hold, which is good.
F05: Not sure which is better here. Both incorrectly detect the head of climber as a hold. P1 misses 2 volumes, but gets the other 3. It also misses the screw on holds on top of the 2 volumes that it treats as a normal hold. P2 misses a volume, and adds a false detection on top of another big hold that it detects.
F06: Same head problem on both. P1 again misses 2/5 volumes, and misses a screw on hold on one of those 2. P2 misses 2 volumes too, but one different one. All descent holds are fine so far.
F07: Same extra hold problem as on F05, but this time on P1. P1 also incorrectly detects part of the climbers leg as a volume, and other parts of the climber (3-4 parts) as holds. P2 is cleaner here, but misses a volume, treating it as a hold. P1 does the same for that volume specifically.
F08: P2 detects leg as being a hold. They both also miss a volume, but that volume is mostly cut out in the frame, so I don't think it matters that much. And they pick up on the 3 main volumes in the frame, as well as the holes on top of them. So this time they look quite equal. However, P2 does detect part of a hold that is obscured by the climber as being 2 holds.
F09: They both correctly detect the only volume in the frame. However, P2 only detects part of the volume and cuts part of it out because it is quite chalked in the footage, so it looks white. P1 also detects a hold, detects part of a hold twice, in the sense that there is a little weird shape on top of an existing hold detector. But for the rest of them, they are fine. However, P1 detects the player's torso and leg as a hold, and head, whereas P2 only detects the head incorrectly.
F10: In this one, P1 only detects part of that same volume, so it doesn't detect all of it as need be. P2 detects pretty much every part of the player as being a hold, both feet, both legs, the torso, the head, the arm. P1 detects the player's head, arm, and one of their legs and the foot as a hold incorrectly. Everything else is fine. The descent holds are fine for both.
F11: P1 detects most of the player as a hold. The thigh, the leg, the foot, the torso, 2 parts of the arm, the other arm, the head, and detects part of the other leg being a volume, as well as the other foot being a hold. This time P2 still has that partial issue of a volume. P2 also detects a colored hold as being a volume. It looks like a volume, but it is a colored hold, so therefore should be treated as part of the climb. The other holds are fine. In the far right corner, top right corner, P1 treats the hold as a volume, and it is a volume, whereas P2 treats it as a hold. But I don't think it's that important here because it is mostly off frame.
F12: P1 detects more of the climber as being a hold. It treats the head, part of their arm, their torso, and the bottom of their left leg as being a volume, as well as the foot as being a hold. P2 only treats part of the arm and the left foot as being a hold. P2 also misses 2 very small holds which exist on top of other holds. And it treats one of those 2 big holds being a volume when it is just a hold. Same problem as the previous frame. The same partial volume issue we see again in P2, but not in P1. And the same issue that we saw before of scrambly lines around a hold is present again in P1.
F13: Both do quite a good job here. There is one hold in play, which is detected by both P1 and P2. P1 also incorrectly detects a pink hold as being a volume. However, this frame is quite hard because the wall bends around the edge. The descent holds are fine. P1 also treats the climber's head and foot as being a hold, whereas P2 treats the head, foot, and right arm as being a hold. And they both miss a specific hold at the hand P2 misses the hold that the climber is currently touching with the left hand, and it also misses a small hold that is partially obscured by the climber's leg, but P1 picks it up.
F14: both P1 and P2 incorrectly detect the arm of the climber as being a hold. P2 also detects the head being a hold and the right bottom of the right leg being a volume, which is incorrect. P2 also adds an extra hold that is actually just the floor, it's the carpet. And it also detects a climber's foot being a hold. It also detects extra holds of people's head in the background.
F15: Both P1 and P2 capture the singular volume in the image. However, P2 mistakes a lot of the climber's body as holds. There are a lot of squiggly lines, and it also treats, there's also one extra squiggly line around one of the existing holds, and treats lots of the body as holds. Whereas P1 only has one squiggly line on a single extra hold, as well as some lines on the side that represent the wall behind, which is not that big of an issue, but in general. P2 also treats one of the descent holds as just a normal hold, whereas P1 notices both the descent holds inside of the image.
F16: P1 now detects part of the body, including the torso and the leg, as being holes and has a lot of squiggly lines surrounding the body. Whereas P2 accurately does not use the body as a hold, but it misses the top hold that the climber is holding. They both get the volume correct, and they both detect the one fully visible descent hold, and the other descent hold is treated as a normal hold, but that's because there's only a few pixels visible of it, as it is obstructed by the climber.
F17: P2 now has lots of squiggly lines between the 3 orange holes that are loosely close together, and lots of squiggly lines outside on other holes. It also completely misses the volume and treats it as a normal hold, whereas P1 still has quite a few squiggly lines on the orange holes, but accurately does not treat part of the body and torso as a hold like P2 does, but it still treats the feet and part of the feet as being holds.
F18:P1 has lots of squiggly lines that are around the volume because it's tried to get the volume, but it's extended it to part of the body and part of other holes, which is completely incorrect. Whereas P2 just fully does not even try to get the volume detected, and also has a lot of squiggly lines. They both also detect parts of the arm and head being a hold.
F19: This also has lots of squiggly lines for both of them. They both correctly get the descent holds. P1 completely misses the volume. P2 gets the volume, but then attributes other holds next to the volume to be part of the volume, even though they're not. It also has lots of squiggly lines surrounding the person's foot and a volume directly below the foot. But P1 has significantly more squiggly lines in the same position and also completely misses the volume. P2 also categorizes a colored hold as being a volume, even though it should just be a normal hold.
F20: Very similar issues here. P1 detects the volume but only part of it and has lots of squiggly lines around it. P2 just completely ignores the volume. P2 has lots of squiggly lines around the climber's hand connecting to one of the holds and is fully incorrect. It also misses a small hold above the climber's foot, and it also misses holds that exist on top of other holds, whereas P1 picks this up. P1 incorrectly determines a small part of that hold containing a volume which is incorrect, and associates the same volume from the last frame as being a volume when really it is a hold. They both also detect parts of the body. P2 detect the head, the left arm, the right foot as being holds, whereas P1 detects the head as being a hold.
```

## 2. The author's message about volumes (pasted, verbatim)

The author later quoted its opening words from memory as "my assumption is that
whole detection and volumes being bad ..."; the text actually sent, as below, is
what is saved here.

```text
My assumption is that hold detection on volumes being bad is not the worst thing in the world. The reason is because of colour segmentation. When a climber is climbing, they only climb a certain colour. If there are ‘volume-shaped’ holds of a certain colour (not grey) then they are automatically not allowed in the climb. If there is a volume (grey) treated as a hold by the model, we can just allow it since volumes are allowed in all climbs. Vet this idea/concept.
```

## 3. The author's observations about volumes (added 2026-12-15)

These are **the author's observations from looking at the sheets, not
measurements**, and not counted:

- A grey volume treated as a hold is harmless, because volumes are allowed in
  every climb.
- The only volume errors the author saw were neighbouring holds folded into a
  volume polygon, squiggly outlines, and one dark purple hold called a volume.
- The author never saw a white hold called a volume.

Note by the assistant, not the author's text: block 1 above also mentions volumes
missed or called holds, and in F11, F13, F19 and F20 a coloured or pink hold
called a volume. The observations in section 3 were written afterwards and are
recorded as the author gave them; nobody has reconciled the two.
