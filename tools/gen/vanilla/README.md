`player.json` is the game's own player definition (behavior pack), copied unchanged from Mojang's
[bedrock-samples](https://github.com/Mojang/bedrock-samples) (`behavior_pack/entities/player.json`, release 1.26.60).
`content.py` adds the add-on's player properties to it and writes it to `behavior_pack/entities/player.json`.
Update it from bedrock-samples when the game changes the player.

`player.entity.json` is the game's own first-person/third-person player client entity (resource pack), copied
unchanged from bedrock-samples (`resource_pack/entity/player.entity.json`, release 1.26.60). `content.py` adds one
line to its `pre_animation` (no attack swing while a gun is in hand) and writes it to
`resource_pack/entity/player.entity.json`.
