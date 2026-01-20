# Pokémon QR Red and Blue [![Build Status][ci-badge]][ci]

This is a disassembly of Pokémon Red and Blue.

It builds the following ROMs:

- Pokemon Red (UE) [S][!].gb `sha1: ea9bcae617fdf159b045185467ae58b2e4a48b9a`
- Pokemon Blue (UE) [S][!].gb `sha1: d7037c83e1ae5b39bde3c30787637ba1d4c48ce2`
- BLUEMONS.GB (debug build) `sha1: 5b1456177671b79b263c614ea0e7cc9ac542e9c4`
- dmgapae0.e69.patch `sha1: 0fb5f743696adfe1dbb2e062111f08f9bc5a293a`
- dmgapee0.e68.patch `sha1: ed4be94dc29c64271942c87f2157bca9ca1019c7`

To set up the repository, see [**INSTALL.md**](INSTALL.md).

## QR Code Library

This fork includes a **portable QR code generation library** for Game Boy (DMG) that can generate scannable QR codes at runtime. The library is designed to be reusable in any Game Boy game.

|||
| :---: | :---: |
| <img src="examples/images/qr-red-intro.gif" width="320" alt="QR Red Intro"> | <img src="examples/images/bulbasaur-v3.gif" width="320" alt="Pokedex"> |
| <img src="examples/images/qr-trainer-profile.gif" width="320" alt="Trainer Card"> | <img src="examples/images/qr-test-v3.gif" width="320" alt="development v3 qr"> |

### Status

This project is experimental and entirely inoperable due to the next level up of QR code maintenance.

### Features

- **V3-L QR Codes:** 29×29 modules, 77 char QR spec capacity (63 char practical limit), Level L error correction
- **Portable:** Zero Pokemon dependencies, configuration-driven integration
- **Compact:** 300 bytes RAM standard (284-353 configurable), ~5.5 KB ROM
- **Fast:** ~4-5 seconds generation time on DMG hardware
- **Flexible:** Customizable VRAM regions, screen position, URL format, and buffer sizes

### Quick Start

```bash
# Build and test the QR library
make test-rom-v3      # Build V3 QR test ROM
make run-test-rom     # Run in SameBoy emulator
make test-qr          # Run Python test suite
```

### Using in Your Game

1. Copy library files: `engine/qr/`, `data/qr/`, `ram/qr_wram.inc`
2. Configure: Edit `data/qr/qr_config.asm` (10 constants)
3. Integrate: Include QR files in your build
4. Generate: Call QR pipeline functions

See **[docs/QR_LIBRARY_INTEGRATION.md](docs/QR_LIBRARY_INTEGRATION.md)** for complete integration guide.

### Example Configurations

- **Pokemon:** 300 bytes RAM, 17-byte payload (`examples/qr_config_pokemon.asm`)

## See also

- [**Wiki**][wiki] (includes [tutorials][tutorials])
- [**Symbols**][symbols]
- [**Tools**][tools]

You can find us on [Discord (pret, #pokered)](https://discord.gg/d5dubZ3).

For other pret projects, see [pret.github.io](https://pret.github.io/).

[wiki]: https://github.com/pret/pokered/wiki
[tutorials]: https://github.com/pret/pokered/wiki/Tutorials
[symbols]: https://github.com/pret/pokered/tree/symbols
[tools]: https://github.com/pret/gb-asm-tools
[ci]: https://github.com/pret/pokered/actions
[ci-badge]: https://github.com/pret/pokered/actions/workflows/main.yml/badge.svg

#### pokered implementation:

Question: is it
  feasible for our QR code generator to be able to show a QR code
  dynamically for each pokemon in the pokedex?
  Answer: it’s feasible—the QR engine already fits in WRAM, and per-Pokémon data adds negligible overhead. The main things to budget are
  exclusive use of the wTileMapBackup union during generation, VRAM tile reloading when you return to the Pokédex, and mapping Pokémon
  identifiers into the allowed 63-character alphanumeric payload. Next steps could be (1) decide on the exact payload format (name vs.
  dex ID) given the character-set rules, and (2) prototype the Pokédex menu flow using SaveScreenTilesToBuffer2 to prove the union handoff
  is clean.