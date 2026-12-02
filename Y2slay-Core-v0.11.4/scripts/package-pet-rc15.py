#!/usr/bin/env python3
"""Create the trusted, separate RC1.5 install package from supplied source."""
import sys, zipfile, json
from pathlib import Path
source, output=map(Path,sys.argv[1:])
manifest={'integration_api':1,'milestone':13,'pet_version':'0.13.6','release':'RC1.5','native_core_min':'0.11.4h'}
with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for d in ('pet','data','catalog','art/runtime','art/cries','starter_assets'):
        for path in sorted((source/d).rglob('*')):
            if path.is_file():z.write(path,'PokemonPet/'+path.relative_to(source).as_posix())
    for pattern in ('Y2slay-Pet-Integration-*.md','Y2slay-RC1-Firmware-Handoff.md','art/credits-gen9.txt','art/source/expedition_tiles/CREDITS.txt'):
        for path in sorted(source.glob(pattern)):z.write(path,'PokemonPet/'+path.relative_to(source).as_posix())
    z.writestr('PokemonPet/core-package.json',json.dumps(manifest,indent=2)+'\n')
    z.writestr('PokemonPet/launch.sh','#!/bin/sh\nexec /usr/bin/python3 /usr/share/y2slay/pet-frontend.py\n')
    z.writestr('ENABLE-POKEMON-PET.txt','')
    z.writestr('READ-ME-FIRST.txt','RC1.5 / v0.13.6. Requires Core v0.11.4h for native scroll cadence and journal input. Back up PetData including journey.save and .bak. Remove enable marker, reboot, replace entire PokemonPet directory, copy enable marker, reboot. Never merge packages or copy while service runs. Keep desktop and firmware saves separate. See Core PET-RC15.md. Source tiles and desktop tools stay in original source ZIP; credits retained. Asset redistribution permissions unverified.\n')
