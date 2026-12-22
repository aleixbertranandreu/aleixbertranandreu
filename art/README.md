# The picture on the profile

The room, the cow and everything on the table are signed distance functions in Python, turned
into meshes and rendered with Blender. The projector's light is real: each slide lights the room
in its own colour, and the fades between them are done in linear light.

```sh
python3 art/slides.py                                   # what the projector shows
blender -b -P art/room.py -- /tmp/room                  # the room, once per slide
blender -b -P art/room.py -- /tmp/room --px 1200 --tile 0   # one object, 0 to 3
python3 art/cards.py /tmp/room
python3 art/hero.py /tmp/room
```

`sdf.py` and `models.py` come from [PodStudio](https://github.com/aleixbertranandreu/podstudio/tree/main/art).
The map is [Natural Earth](https://www.naturalearthdata.com), public domain. The type is
[Archivo](https://github.com/Omnibus-Type/Archivo), under the SIL Open Font License.
