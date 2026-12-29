# Daytona atlas bank provenance

The accepted `atlas-bank.txt` is the R299 bank carried unchanged into
R300 and R302. The SHA-256 is
`0f313cc39f3f22d0ad8bf81079d6541d266ba1c9994c05adbe8f7c7c69c74d70`.
The file contains decimal counts and hexadecimal material keys. It has
no texture, ROM, or audio bytes.

R165 captured renderer atlas-layout metadata during owner-ROM replay runs.
The source records one common attract capture, one Beginner training
capture, three Expert training captures, and two Intermediate training
captures. The capture manifest is `build/daytona/r165-results/inputs.tsv`
and the recording commands are in that directory's replay scripts and
logs. Keep the reference runs, any local checkpoints, and the ROMs out
of the source tree. The corrected three course scripts in `tools/acm`
served as holdouts. They did not contribute keys. The recorded R300
comparison ran three scripted courses from boot with local NVRAM.

Run from the repository root with those local captures available:

```sh
python tools/acm/owner-setup/build-atlas-bank.py build/daytona/r165-results atlas-bank.txt
```

The builder counts how many eligible training captures contain each key,
including the attract capture. It sorts by decreasing count, decreasing
packed texture area, and increasing key. It writes blocks in Beginner,
Expert, Intermediate order and verifies the complete accepted hash.
The reconstructed bank matched the archived R299 and R302 bytes.
