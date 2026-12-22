# TASK-050 evidence: the picture request and connector (I-002 SLICE-012)

Base: main 1ff3f9e. Made-up data and the stand-in or a local fake inside the test
process only. No key exists; nothing was sent to the picture company.

## What was added

| File | What it holds |
|---|---|
| `apps/planner/picture_request.py` | The fixed texts, the 3 subjects, the builder and its field guard |
| `apps/planner/picture_client.py` | The one connector, the answer classes, the two alerts |
| `apps/planner/picture_standin.py` | The stand-in: records requests, fixed made-up "test picture" (384 x 256 jpeg, 1,337 bytes), made-up `model` and `usage` |
| `tests/test_planner_task050_request.py`, `..._client.py` | AC1 to AC5 |
| `tests/data_task050/` | Copies of TASK-047's recorded sha256 values and round 3 request bodies, each naming its source |

No existing file, test line, wording entry, list, setting, dependency or migration changed.

## Field list check (AC1)

A request holds exactly: `model`, `prompt`, `n` (1), `size` (1536x1024), `quality`
(medium), `complexity` (money settings), `output_format` (jpeg),
`output_compression` (40). No `user`, no `safety_identifier`, no file. The
connector refuses a request with any other field. The builder reads only the
plan's bird types, the birds it is laid out for and the county, plus the language
passed in; it refuses a county, type or language outside the fixed lists.

The house count is `fit_engine`'s house rule, always for day-old chicks (komy,
2026-12-22). With the made-up tables the counts are larger than the "1 house" and
"2 houses" of TASK-047's fixtures (for example 1,200 layers: 4 houses). The fixed
texts are unchanged; the pictures SPIKE-012 measured named 1 or 2 houses only.

## Recorded requests per fixture (stand-in form)

TASK-047's five fixtures, both languages. `layers-only-twin` differs from
`layers-only` only in other answers, which the builder never reads; the byte-identical
rule is tested on paired plans (AC2). The full body of each follows from the fixed
texts below; the three bodies of the mix plan in English are printed after the table.
The mix pictures 2 and 3 cutaway hashes equal TASK-047's recorded prompts.

| fixture | language | picture | subject | houses named | prompt sha256 |
|---|---|---|---|---|---|
| layers-only | en | 1 | whole farm | layers 4 | `8d8556bc856dda4a925883ccd5486e1bf87e879a6d645deaa77075a0a87bdabf` |
| layers-only | en | 2 | layers cutaway | - | `59babb58c1c4f9586bfae443968d5dfa8b8ac7b1d58b120a17816e06b8eb9633` |
| layers-only | en | 3 | layers inside | - | `4516cd5a6a151af16599dd40bac4e760b3173a8a6684387b88f6aeaa23a8a81a` |
| layers-only | sw | 1 | whole farm | layers 4 | `2dbf0e4eb5303f4665a67945f4ab6946b8527b700f856d14693d4c5359ff51b0` |
| layers-only | sw | 2 | layers cutaway | - | `001d723978d29263c5c8a7a23a74b79672209d540ee88d7d73709224036e9573` |
| layers-only | sw | 3 | layers inside | - | `39e8b498eb11255191f86030b97786aad26571db4644bb8ce7a9c9c1aee98969` |
| broilers-only | en | 1 | whole farm | broilers 3 | `4e7c30246dd8896ce2d220e101be78f1bf169e9b8b102640f4576ffbaa4c3f57` |
| broilers-only | en | 2 | broilers cutaway | - | `1d82e3c2cc550cbe01da4f905a21f86803dff58da8f40780c08cb2318b7e69f7` |
| broilers-only | en | 3 | broilers inside | - | `e0a5e3bd937282b5f694c6ddb14a6575263216e1d8a146670512c45d69a7de8c` |
| broilers-only | sw | 1 | whole farm | broilers 3 | `ecada40128daea33ede3b517f767c08416b5016699f35bf2585d54161380ae03` |
| broilers-only | sw | 2 | broilers cutaway | - | `c3fd709cf968d9d36482fe3603eeb81263c7478863a7c5da1f50d12fdf684627` |
| broilers-only | sw | 3 | broilers inside | - | `dfced73ad4d0e04863d8ee52bff0738d67909ede901a16f1d60bb8b01d8ddc3f` |
| kienyeji-only | en | 1 | whole farm | kienyeji 4 | `fa64e0f5cbbc7e96ea45843111504631caad26748fafc53eca02a4e8cf25b969` |
| kienyeji-only | en | 2 | kienyeji cutaway | - | `1f60b8894af768ff99ff49ae92c8a77a767b8aad8e59201e23102c8a9df53cff` |
| kienyeji-only | en | 3 | kienyeji inside | - | `035a197d46066b2cd146e2107d62e13dd6385a315189e71305df029b8bdb0728` |
| kienyeji-only | sw | 1 | whole farm | kienyeji 4 | `30f0749789928e8fc8fc7d46f981e3bdeda8c1f555d29323a3ad7403d64dbe87` |
| kienyeji-only | sw | 2 | kienyeji cutaway | - | `8126fb664447b65149184d31d98f441f410080bbaa71030a9e0f0dd770311a64` |
| kienyeji-only | sw | 3 | kienyeji inside | - | `e2ba450815b52b22a81fc9dd47cb5a560b00d9b44da14cb10b2fc499002e25cb` |
| mix | en | 1 | whole farm | layers 4, broilers 3, kienyeji 4 | `cc67474b00b49011ef399a2fa7e3dd5864ae1e8f364b4ebdf1c908d7153eb751` |
| mix | en | 2 | layers cutaway | - | `2420919a514431ca91ff35d5ecd95d7e95bf24a28e6a7a97d02b1813fa0f2def` |
| mix | en | 3 | broilers cutaway | - | `f9eb0775e194ffc398acf2d2579d092062addf87556497e866073411d94fd9a3` |
| mix | sw | 1 | whole farm | layers 4, broilers 3, kienyeji 4 | `3d10333ebe725e8d48f3bb1ebdfacf38b611c1e3e359e636145774bd58f6dc46` |
| mix | sw | 2 | layers cutaway | - | `f285b4f25d75f38bcec87cc8a2fc76d0ceaf583d99257d2c9ff7f67c41f2b180` |
| mix | sw | 3 | broilers cutaway | - | `276890c06ef1bc3167f6639d54f7d6b3fb50d820925b1a377219f335b6419f8a` |
| large-flock | en | 1 | whole farm | layers 16 | `173ec2c3f180ac52315997eed84fbf5d9df56f44fe4cc71d0cdf6f03c6a5af33` |
| large-flock | en | 2 | layers cutaway | - | `f7d9732830c102289b38d6e039f51355e18810def17507ff4965a1bcf406beee` |
| large-flock | en | 3 | layers inside | - | `75809100af1d6683406e25f1d7c9c860cb4192514f786c7985eec88d1b0f407b` |
| large-flock | sw | 1 | whole farm | layers 16 | `60bb8cb45a9458814c9bf9240657a7c192cc743433a1c14ab119a5568207af10` |
| large-flock | sw | 2 | layers cutaway | - | `1fa6caca8020296f58a2e7fc6c309aac2661964235b6927afacbecf90b9f71fa` |
| large-flock | sw | 3 | layers inside | - | `53caea9a2833e1a84acd68db1987fe43c9df4540d96595fb6034db55b2373714` |

```json
{
 "model": "gpt-image-2.6-flare",
 "prompt": "Make one photo-like, labelled 3D view of a whole small poultry farm, seen from above and to one side, standing on plain open ground. Each house has a wooden frame, an iron-sheet roof, mesh walls and a block dwarf wall. Birds are inside, with feeders and drinkers, and the floor is not crowded. Also show a feed store, a water point, a manure shed and a clean entry with a footbath.\nShow the timber frame only at the corners, the door, the eave and the ridge, with mesh panels between, and no row of evenly spaced posts or rafters.\nNo numbers, no measurements, labels are part names only. Any figure in this request is for you to read and must not be written in the picture.\nWrite each label exactly as quoted in the list below, spelled as quoted, once each, and no other text anywhere in the picture.\nDraw everything new; copy nothing from any picture, logo or reference.\nLayers type: 4 houses with 1200 birds. Labels for this type: \"layer house\", \"feeders\", \"drinkers\", \"layer hens\".\nBroilers type: 3 houses with 2000 birds. Labels for this type: \"broiler house\", \"feeders\", \"drinkers\", \"broiler chickens\".\nKienyeji type: 4 houses with 800 birds. Labels for this type: \"kienyeji house\", \"feeders\", \"drinkers\", \"kienyeji chickens\".\nLabels for the farm's places: \"feed store\", \"water point\", \"manure shed\", \"clean entry with footbath\".\nThe farm is in Kisumu County, Kenya.",
 "n": 1,
 "size": "1536x1024",
 "quality": "medium",
 "complexity": "medium",
 "output_format": "jpeg",
 "output_compression": 40
}
```

```json
{
 "model": "gpt-image-2.6-flare",
 "prompt": "Make one photo-like, labelled 3D cutaway view of one poultry house with part of the roof and one wall cut away. The house has a wooden frame, an iron-sheet roof, mesh walls and a block dwarf wall. Birds are inside, with feeders and drinkers, and the floor is not crowded.\nShow the timber frame only at the corners, the door, the eave and the ridge, with mesh panels between, and no row of evenly spaced posts or rafters.\nNo numbers, no measurements, labels are part names only. Any figure in this request is for you to read and must not be written in the picture.\nWrite each label exactly as quoted in the list below, spelled as quoted, once each, and no other text anywhere in the picture.\nDraw everything new; copy nothing from any picture, logo or reference.\nBird type: layers, 1200 birds. Labels for the layers house: \"layer house\", \"iron-sheet roof\", \"mesh wall\", \"block dwarf wall\", \"feeders\", \"drinkers\", \"layer hens\".\nThe farm is in Kisumu County, Kenya.",
 "n": 1,
 "size": "1536x1024",
 "quality": "medium",
 "complexity": "medium",
 "output_format": "jpeg",
 "output_compression": 40
}
```

```json
{
 "model": "gpt-image-2.6-flare",
 "prompt": "Make one photo-like, labelled 3D cutaway view of one poultry house with part of the roof and one wall cut away. The house has a wooden frame, an iron-sheet roof, mesh walls and a block dwarf wall. Birds are inside, with feeders and drinkers, and the floor is not crowded.\nShow the timber frame only at the corners, the door, the eave and the ridge, with mesh panels between, and no row of evenly spaced posts or rafters.\nNo numbers, no measurements, labels are part names only. Any figure in this request is for you to read and must not be written in the picture.\nWrite each label exactly as quoted in the list below, spelled as quoted, once each, and no other text anywhere in the picture.\nDraw everything new; copy nothing from any picture, logo or reference.\nBird type: broilers, 2000 birds. Labels for the broilers house: \"broiler house\", \"iron-sheet roof\", \"mesh wall\", \"block dwarf wall\", \"feeders\", \"drinkers\", \"broiler chickens\".\nThe farm is in Kisumu County, Kenya.",
 "n": 1,
 "size": "1536x1024",
 "quality": "medium",
 "complexity": "medium",
 "output_format": "jpeg",
 "output_compression": 40
}
```

## Fixed instructions per type and subject, sha256 (AC3, S15)

Each value equals `evidence/I002-TASK-047/instructions.md` (file sha256
`8e6f773727b2373c9adecdfb17cef106aaa5853a080ae78a6bb683715fb393d1`). The test compares
them, and builds all 22 recorded round 3 requests byte for byte (house counts given as
TASK-047 sent them). The `Bird type: <t>, <n> birds. ` line has no sha256 of its own
and is covered by that whole-request comparison. Part names come from the wording
list's `picture.part.*` entries and are inside these hashes. Label language: the
farmer's (K4).

| Text | sha256 |
|---|---|
| s1.head | `5929732b3c1d632182ee39638ddb42f7fb776e26eed56eddcb36e9a580d0b42e` |
| s2.head | `38f565c0d4c2f9e2224062278750faa73b27c0700119668a9e09cf7de7e2a8b0` |
| s3.head | `bedb45e46076c84ae0a8c68d7948b24fdb58695f9dec24c0588a4f1610afed86` |
| rule.frame | `7e38237ada5753f958627b7e81496ce8caf2a2323c3506115e6d4b953837320d` |
| rule.numbers | `14a8cac4c69ad0b3a379c0b3585be9b37fb6c71b3f2a966fbe8266443e90a6e1` |
| rule.labels | `53a716bb353ab01fd57c7e6ec26a1c1eceb0e6865e77cb65f4551db7f7f98665` |
| rule.new | `6d45ff0e37afde233d952f799c558cbea2d8c21d0971131f43ea7a876b441c71` |
| s1.places.en | `6246c74b4b91ee8749a0f517746c5cfb4e94eb3a4500da099a7ee052bbdf762d` |
| s1.type.layers.en | `1df48e15c9e3d86c3415f6ec19ffeac867b64a43a9fda4c5abbf78783aff837e` |
| s2s3.type.layers.en | `7de506cc6289f8501f23920595e48923c540fe78b022fab5572b774a8782a5f1` |
| s1.type.broilers.en | `051993d44043e13ebc584d07290f97a18b52799e624ead3d4316e91e8c6e348d` |
| s2s3.type.broilers.en | `0296e87197e20111edacc8953f5abf77b8c2072ba425c6ee695f1a0ff7fc7c6b` |
| s1.type.kienyeji.en | `2fd55eba812cdbed2fc6e2e60e35721bbfc7b5ab6578f72b0c6b02947875018c` |
| s2s3.type.kienyeji.en | `86b17c67d0b9f95a5e17fe3b28e37695bbe8d066669ffa630d9e7e5d60a209c9` |
| s1.places.sw | `d93f6d20f528d19643628b8f6317768aa648cc8fa6dbc7f8c9b8c95a7295d3fd` |
| s1.type.layers.sw | `afdba2ed4294d0438eb383b28dd0df13983236549b782b973a38672dcea83c4e` |
| s2s3.type.layers.sw | `4bb31850604d9c2aa945ee037bf9aff0922827481de85e9db7ac8b2ed4b16de0` |
| s1.type.broilers.sw | `403823840e40bb20e37940b54ac776098035c1393ae9d3268a055dbc714bac15` |
| s2s3.type.broilers.sw | `07e581f38506dd8b1d911abf84835742d0fc945c1557baa2ccbf763c6af0be78` |
| s1.type.kienyeji.sw | `d10087baed8e3cf307eed5c9a7070261db81a1192c23f490566b4ccb2b55e6b4` |
| s2s3.type.kienyeji.sw | `ceb874682dfff2dbc9431c782ebc5770fce931f39b9f3b5632415140b0e150af` |
| county | `571f4ac011a516796e217de0ad6559c19c34d41b9aceeff65347c74d26b1741f` |
| s1.type.layers.en.1 (sent form) | `6542f338f0dce26f792eb5c4fff55e6f1813aeb379d99923a1efda7eafb20a71` |
| s1.type.layers.en.2 (sent form) | `9ac27bf7c16796352beba49387e4bc71f7fd7fd57a4d7b2382e06c92e7c7008c` |
| s1.type.broilers.en.1 (sent form) | `75b59781a106f6ecdb56c2a093e8967f053743225b8e751d5bb2fd8898c95060` |
| s1.type.broilers.en.2 (sent form) | `9af346d7601c11631d0c34010de9c83d9de9acda34f71507f0eb97297011ee83` |
| s1.type.kienyeji.en.1 (sent form) | `9d6f2acde43475ca81f22366794bd4115d789d0aeb61bc81d4041b44d13e9688` |
| s1.type.kienyeji.en.2 (sent form) | `fd7d5189017ce36f9140bc3fa620a82aa9e08b59b0d94cc355f23f2d26cb6368` |
| s1.type.layers.sw.1 (sent form) | `0aafd2eece2647bbbf1cddd4dfa8733cbe3b9f26c9fb8b7608495aa1dc38cf7d` |
| s1.type.layers.sw.2 (sent form) | `029df0f8c08075f201a46642115d64395f3a23b5f3d723d00d5e64c54cae1191` |
| s1.type.broilers.sw.1 (sent form) | `3773aef5d9855206fcbd656acbbca809ab4f4d65a81dd68f1392993ec3fbdec0` |
| s1.type.broilers.sw.2 (sent form) | `4875d72d5f3ade7e8a81e7b4f7891ef124912e961854c33fa3f1dbb9f6d6f0a3` |
| s1.type.kienyeji.sw.1 (sent form) | `015468317c8fe2b85603b7a07a848a659ca777deb9e026f6704dafda50d85422` |
| s1.type.kienyeji.sw.2 (sent form) | `e053acc1b977be85dd09b17dc119e437bb63499a8a318365099143f12a41bd19` |

## Answer classes (AC4)

| Answer | Class | Alert to komy |
|---|---|---|
| 200 with a picture | success | model change only |
| 200 without a readable picture | no picture (counted not made) | model change only |
| 401, 403, unknown or unmatched status (redirects not followed) | lasting | lasting refusal |
| 429 without `Retry-After` | lasting | lasting refusal |
| code or type naming quota, billing, usage, hard limit or spend (any status but 200, and not a content refusal) | lasting | lasting refusal |
| 429 with `Retry-After`, not a quota or billing one | short | none |
| 500, 502, 503, 504, no answer within 150 s, no connection | short | none |
| 400 `moderation_blocked` or `content_policy_violation` | content refusal | none |
| production, gate not "allowed" (no key, not yet, stopped) | not sent | none |

**Unverified against OpenAI:** the content-refusal codes, the quota and billing
words and the use of `Retry-After` are from general knowledge of OpenAI's API
(TASK-047 saw no failure). Anything unmatched is lasting.

Alerts: `picture_lasting_refusal` (status and code; once per status and code, then
at most once in 6 hours) and `picture_model_version_changed` (old and new value;
the newest such alert holds the last recorded value, else the money settings'
version; a missing `model` is "none"). The model check runs on every 200 answer.
Logs hold class, status and code only; no automatic retry.

A content refusal is tested before the money words. An alert that cannot be
raised is logged with its error (`log.exception`) and the answer is still
returned. If the alert row was already written when the email or text failed,
that alert is not sent again (the model value counts as recorded; a lasting
refusal waits out its 6 hours). The model alert passes no `dedupe_hours` on
purpose, so a change back to an earlier value is recorded.

## For TASK-051's settle

The 150-second limit binds the caller, not the socket: after it, `send` returns
"short" while the call thread may stay open until the socket times out. The
request may still finish and be billed, with no `usage` seen here.

## Not covered here

Admission, holds, storage, settle, retries, the 15-minute pause and the cost and
usage alerts (TASK-051); checking the returned bytes' format and size (TASK-051);
pages (TASK-052); the production key (SLICE-016).

## Test runs

Local PostgreSQL 16, Python 3.13 (a scratch virtual environment from
`requirements.txt`). Implementer's own runs, informational; not the tester's evidence.

- `python -m pytest tests/test_planner_task050_*.py`: 107 passed.
- `python -m pytest --create-db -rs` (full suite): **6523 passed, 6 skipped, 0 failed**
  in 2266.99 s (review pass 2 code). CI base: 6415 passed, 7 skipped; the 107 new tests plus the 360-pixel
  browser test, which runs locally and is skipped in CI, make the difference. Skips:
  three long timed runs, two opt-in gunicorn runs, and no logrotate on the PATH.
