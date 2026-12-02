# Y2slay Core v0.10.6 · Pokémon Pet Integration Foundation

Cumulative experimental source release based on v0.10.5. Adds a fixed foreground pet handoff and disables the old prototype by default without changing its save files. The actual current Pokémon pet project is NOT included or ported yet because its latest source archive was not accessible. Read PET-INTEGRATION.md for the exact contract, next input and limitations.

R2 opens a Pokémon virtual pet installation panel until a trusted `PokemonPet/launch.sh` adapter is installed and `ENABLE-POKEMON-PET.txt` is present in the Y2slay directory. Installed adapters take the display after the heart transition and exclusive audio handoff; exiting recreates the Home launcher. Legacy simulation is explicitly opt-in (`ENABLE-LEGACY-TAMA.txt`), not a second running engine. The actual pet game remains the sole future authority for its saves and simulation. No Pokémon game assets, mechanics or save migration in this release.

22 focused host tests passed (six new, 16 prior); see HOST-TESTS-PET.log. No actual pet gameplay tested. No full combined suite or MIPS target build result. Automatic shutdown remains disabled. No changes to stock power, emulator sources or audio decoder. Background listening and in-game global R2 are pending. Do not flash until GitHub report review. HANDOFF.md is updated.
