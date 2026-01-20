roms := \
	pokered.gbc \
	pokeblue.gbc \
	pokeblue_debug.gbc

test_roms := \
	qr_test.gbc \
	qr_test_v3.gbc \
	qr_test_v5.gbc \
	qr_test_matrix.gbc
patches := \
	pokered.patch \
	pokeblue.patch

rom_obj := \
	audio.o \
	home.o \
	main.o \
	maps.o \
	ram.o \
	text.o \
	gfx/pics.o \
	gfx/sprites.o \
	gfx/tilesets.o

pokered_obj        := $(rom_obj:.o=_red.o)
pokeblue_obj       := $(rom_obj:.o=_blue.o)
pokeblue_debug_obj := $(rom_obj:.o=_blue_debug.o)
pokered_vc_obj     := $(rom_obj:.o=_red_vc.o)
pokeblue_vc_obj    := $(rom_obj:.o=_blue_vc.o)

# Test ROM has its own minimal object
qr_test_obj := qr_test_rom.o
qr_test_v3_obj := qr_test_rom_v3.o
qr_test_v5_obj := qr_test_rom_v5.o
qr_test_matrix_obj := qr_test_rom_matrix.o


### Build tools

ifeq (,$(shell command -v sha1sum 2>/dev/null))
SHA1 := shasum
else
SHA1 := sha1sum
endif

RGBDS ?=
RGBASM  ?= $(RGBDS)rgbasm
RGBFIX  ?= $(RGBDS)rgbfix
RGBGFX  ?= $(RGBDS)rgbgfx
RGBLINK ?= $(RGBDS)rgblink

RGBASMFLAGS  ?= -Weverything -Wtruncation=1
RGBLINKFLAGS ?= -Weverything -Wtruncation=1
RGBFIXFLAGS  ?= -Weverything
RGBGFXFLAGS  ?= -Weverything


### Build targets

.SUFFIXES:
.SECONDEXPANSION:
.PRECIOUS:
.SECONDARY:
.PHONY: \
	all \
	red \
	blue \
	blue_debug \
	red_vc \
	blue_vc \
	clean \
	tidy \
	compare \
	tools \
	test \
	test-qr \
	gen-qr-fixtures \
	test-rom \
	run-test-rom \
	test-rom-v3 \
	test-rom-v5 \
	test-rom-matrix \
	test-matrix-asm \
	gen-matrix-fixtures

all: $(roms)
red:        pokered.gbc
blue:       pokeblue.gbc
blue_debug: pokeblue_debug.gbc
red_vc:     pokered.patch
blue_vc:    pokeblue.patch
test-rom:   qr_test.gbc
test-rom-v3: qr_test_v3.gbc
test-rom-v5: qr_test_v5.gbc
test-rom-matrix: qr_test_matrix.gbc
test-rom-all: qr_test_v3.gbc qr_test_v5.gbc qr_test_matrix.gbc

clean: tidy
	find gfx \
	     \( -iname '*.1bpp' \
	        -o -iname '*.2bpp' \
	        -o -iname '*.pic' \) \
	     -delete

tidy:
	$(RM) $(roms) \
	      $(roms:.gbc=.sym) \
	      $(roms:.gbc=.map) \
	      $(roms:.gbc=.ram) \
	      $(test_roms) \
	      $(test_roms:.gbc=.sym) \
	      $(test_roms:.gbc=.map) \
	      $(test_roms:.gbc=.ram) \
	      $(patches) \
	      $(patches:.patch=_vc.gbc) \
	      $(patches:.patch=_vc.sym) \
	      $(patches:.patch=_vc.map) \
	      $(patches:%.patch=vc/%.constants.sym) \
	      $(pokered_obj) \
	      $(pokeblue_obj) \
	      $(pokered_vc_obj) \
	      $(pokeblue_vc_obj) \
	      $(pokeblue_debug_obj) \
	      $(qr_test_obj) \
	      $(qr_test_v3_obj) \
	      $(qr_test_v5_obj) \
	      $(qr_test_matrix_obj) \
	      rgbdscheck.o
	$(MAKE) clean -C tools/

compare: $(roms) $(patches)
	@$(SHA1) -c roms.sha1

tools:
	$(MAKE) -C tools/


RGBASMFLAGS += -Q8 -P includes.asm
# Create a sym/map for debug purposes if `make` run with `DEBUG=1`
ifeq ($(DEBUG),1)
RGBASMFLAGS += -E
endif


$(pokered_obj):        RGBASMFLAGS += -D _RED
$(pokeblue_obj):       RGBASMFLAGS += -D _BLUE
$(pokeblue_debug_obj): RGBASMFLAGS += -D _BLUE -D _DEBUG
$(pokered_vc_obj):     RGBASMFLAGS += -D _RED -D _RED_VC
$(pokeblue_vc_obj):    RGBASMFLAGS += -D _BLUE -D _BLUE_VC

%.patch: %_vc.gbc %.gbc vc/%.patch.template
	tools/make_patch $*_vc.sym $^ $@

rgbdscheck.o: rgbdscheck.asm
	$(RGBASM) -o $@ $<

# Build tools when building the rom.
# This has to happen before the rules are processed, since that's when scan_includes is run.
ifeq (,$(filter clean tidy tools,$(MAKECMDGOALS)))

$(info $(shell $(MAKE) -C tools))

# The dep rules have to be explicit or else missing files won't be reported.
# As a side effect, they're evaluated immediately instead of when the rule is invoked.
# It doesn't look like $(shell) can be deferred so there might not be a better way.
preinclude_deps := includes.asm $(shell tools/scan_includes includes.asm)
define DEP
$1: $2 $$(shell tools/scan_includes $2) $(preinclude_deps) | rgbdscheck.o
	$$(RGBASM) $$(RGBASMFLAGS) -o $$@ $$<
endef

# Dependencies for objects (drop _red and _blue from asm file basenames)
$(foreach obj, $(pokered_obj), $(eval $(call DEP,$(obj),$(obj:_red.o=.asm))))
$(foreach obj, $(pokeblue_obj), $(eval $(call DEP,$(obj),$(obj:_blue.o=.asm))))
$(foreach obj, $(pokeblue_debug_obj), $(eval $(call DEP,$(obj),$(obj:_blue_debug.o=.asm))))
$(foreach obj, $(pokered_vc_obj), $(eval $(call DEP,$(obj),$(obj:_red_vc.o=.asm))))
$(foreach obj, $(pokeblue_vc_obj), $(eval $(call DEP,$(obj),$(obj:_blue_vc.o=.asm))))

endif


pokered_pad        = 0x00
pokeblue_pad       = 0x00
pokered_vc_pad     = 0x00
pokeblue_vc_pad    = 0x00
pokeblue_debug_pad = 0xff
qr_test_pad        = 0x00

pokered_opt        = -jsv -n 0 -k 01 -l 0x33 -m MBC3+RAM+BATTERY -r 03 -t "POKEMON RED"
pokeblue_opt       = -jsv -n 0 -k 01 -l 0x33 -m MBC3+RAM+BATTERY -r 03 -t "POKEMON BLUE"
pokeblue_debug_opt = -jsv -n 0 -k 01 -l 0x33 -m MBC3+RAM+BATTERY -r 03 -t "POKEMON BLUE"
pokered_vc_opt     = -jsv -n 0 -k 01 -l 0x33 -m MBC3+RAM+BATTERY -r 03 -t "POKEMON RED"
pokeblue_vc_opt    = -jsv -n 0 -k 01 -l 0x33 -m MBC3+RAM+BATTERY -r 03 -t "POKEMON BLUE"
qr_test_opt      = -jsv -n 0 -k 01 -l 0x33 -m MBC1 -r 00 -t "QR ECC TEST"
qr_test_v3_opt   = -jsv -n 0 -k 01 -l 0x33 -m MBC1 -r 00 -t "QR V3 TEST"
qr_test_v5_opt   = -jsv -n 0 -k 01 -l 0x33 -m MBC1 -r 00 -t "QR V5 TEST"
RGBLINKFLAGS += -d
pokered.gbc:        RGBLINKFLAGS += -p 0x00
pokeblue.gbc:       RGBLINKFLAGS += -p 0x00
pokeblue_debug.gbc: RGBLINKFLAGS += -p 0xff
pokered_vc.gbc:     RGBLINKFLAGS += -p 0x00
pokeblue_vc.gbc:    RGBLINKFLAGS += -p 0x00

RGBFIXFLAGS += -jsv -n 0 -k 01 -l 0x33 -m MBC3+RAM+BATTERY -r 03
pokered.gbc:        RGBFIXFLAGS += -p 0x00 -t "POKEMON RED"
pokeblue.gbc:       RGBFIXFLAGS += -p 0x00 -t "POKEMON BLUE"
pokeblue_debug.gbc: RGBFIXFLAGS += -p 0xff -t "POKEMON BLUE"
pokered_vc.gbc:     RGBFIXFLAGS += -p 0x00 -t "POKEMON RED"
pokeblue_vc.gbc:    RGBFIXFLAGS += -p 0x00 -t "POKEMON BLUE"

%.gbc: $$(%_obj) layout.link
	$(RGBLINK) $(RGBLINKFLAGS) -l layout.link -m $*.map -n $*.sym -o $@ $(filter %.o,$^)
	$(RGBFIX) $(RGBFIXFLAGS) $@

# Special rule for test ROM (uses different layout)
qr_test.gbc: $(qr_test_obj) test_layout.link
	$(RGBLINK) -p $(qr_test_pad) -d -m qr_test.map -n qr_test.sym -l test_layout.link -o $@ $(filter %.o,$^)
	$(RGBFIX) -p $(qr_test_pad) $(qr_test_opt) $@

# Special rules for version-specific test ROMs
qr_test_v3.gbc: $(qr_test_v3_obj) test_layout.link data/qr/test_fixtures_v3.asm
	$(RGBLINK) -p $(qr_test_pad) -d -m qr_test_v3.map -n qr_test_v3.sym -l test_layout.link -o $@ $(filter %.o,$^)
	$(RGBFIX) -p $(qr_test_pad) $(qr_test_v3_opt) $@

qr_test_v5.gbc: $(qr_test_v5_obj) test_layout.link data/qr/test_fixtures_v5.asm
	$(RGBLINK) -p $(qr_test_pad) -d -m qr_test_v5.map -n qr_test_v5.sym -l test_layout.link -o $@ $(filter %.o,$^)
	$(RGBFIX) -p $(qr_test_pad) $(qr_test_v5_opt) $@

qr_test_matrix.gbc: $(qr_test_matrix_obj) test_layout.link data/qr/test_fixtures_v3.asm data/qr/test_matrix_fixtures.asm
	$(RGBLINK) -p $(qr_test_pad) -d -m qr_test_matrix.map -n qr_test_matrix.sym -l test_layout.link -o $@ $(filter %.o,$^)
	$(RGBFIX) -p $(qr_test_pad) $(qr_test_opt) $@

# Build rule for test ROM object file (without includes.asm)
qr_test_rom.o: qr_test_rom.asm
	$(RGBASM) -Q8 -Weverything -Wtruncation=1 -o $@ $<

qr_test_rom_v3.o: qr_test_rom_v3.asm data/qr/test_fixtures_v3.asm
	$(RGBASM) -Q8 -Weverything -Wtruncation=1 -o $@ $<

qr_test_rom_v5.o: qr_test_rom_v5.asm data/qr/test_fixtures_v5.asm
	$(RGBASM) -Q8 -Weverything -Wtruncation=1 -o $@ $<

qr_test_rom_matrix.o: qr_test_rom_matrix.asm data/qr/test_fixtures_v3.asm data/qr/test_matrix_fixtures.asm
	$(RGBASM) -Q8 -P includes.asm -Weverything -Wtruncation=1 -o $@ $<


### Misc file-specific graphics rules

gfx/battle/move_anim_0.2bpp: tools/gfx += --trim-whitespace
gfx/battle/move_anim_1.2bpp: tools/gfx += --trim-whitespace

gfx/intro/blue_jigglypuff_1.2bpp: RGBGFXFLAGS += --columns
gfx/intro/blue_jigglypuff_2.2bpp: RGBGFXFLAGS += --columns
gfx/intro/blue_jigglypuff_3.2bpp: RGBGFXFLAGS += --columns
gfx/intro/red_nidorino_1.2bpp: RGBGFXFLAGS += --columns
gfx/intro/red_nidorino_2.2bpp: RGBGFXFLAGS += --columns
gfx/intro/red_nidorino_3.2bpp: RGBGFXFLAGS += --columns
gfx/intro/gengar.2bpp: RGBGFXFLAGS += --columns
gfx/intro/gengar.2bpp: tools/gfx += --remove-duplicates --preserve=0x19,0x76

gfx/credits/the_end.2bpp: tools/gfx += --interleave --png=$<

gfx/slots/red_slots_1.2bpp: tools/gfx += --trim-whitespace
gfx/slots/blue_slots_1.2bpp: tools/gfx += --trim-whitespace

gfx/tilesets/%.2bpp: tools/gfx += --trim-whitespace
gfx/tilesets/reds_house.2bpp: tools/gfx += --preserve=0x48

gfx/trade/game_boy.2bpp: tools/gfx += --remove-duplicates


### Catch-all graphics rules

%.2bpp: %.png
	$(RGBGFX) --colors dmg $(RGBGFXFLAGS) -o $@ $<
	$(if $(tools/gfx),\
		tools/gfx $(tools/gfx) -o $@ $@ || $$($(RM) $@ && false))

%.1bpp: %.png
	$(RGBGFX) --colors dmg $(RGBGFXFLAGS) --depth 1 -o $@ $<
	$(if $(tools/gfx),\
		tools/gfx $(tools/gfx) --depth 1 -o $@ $@ || $$($(RM) $@ && false))

%.pic: %.2bpp
	tools/pkmncompress $< $@


### File extensions that are never generated and should be manually created

%.asm: ;
%.inc: ;
%.png: ;
%.pal: ;
%.bin: ;
%.blk: ;
%.bst: ;
%.rle: ;

### QR Code Testing

test: test-qr
	@echo "All tests passed!"

test-qr:
	@echo "Running QR Code test suite..."
	python3 -m pytest tests/qr/ -v --tb=short

gen-qr-fixtures: gen-qr-fixtures-v3

gen-qr-fixtures-v3:
	@echo "Generating QR Code test fixtures for V3..."
	python3 tools/qr_gen_fixtures.py --version 3

gen-qr-fixtures-v5:
	@echo "Generating QR Code test fixtures for V5..."
	python3 tools/qr_gen_fixtures.py --version 5

gen-qr-fixtures-all: gen-qr-fixtures-v3 gen-qr-fixtures-v5

gen-qr-tables: data/qr/qr_versions.asm

data/qr/qr_versions.asm: tools/qr_gen_descriptors.py tools/qr_version_metadata.py
	@echo "Generating QR version descriptor tables..."
	python3 tools/qr_gen_descriptors.py

gen-matrix-fixtures:
	@echo "Generating QR matrix test fixtures..."
	python3 tools/qr_gen_matrix_test.py

data/qr/test_matrix_fixtures.asm: tools/qr_gen_matrix_test.py
	@echo "Generating QR matrix test fixtures..."
	python3 tools/qr_gen_matrix_test.py

### QR Test ROM

run-test-rom: qr_test.gbc
	@echo "Running QR ECC test ROM in SameBoy..."
	/Applications/SameBoy.app/Contents/MacOS/SameBoy qr_test.gbc

### QR Matrix Integration Test

test-matrix-asm: qr_test_matrix.gbc
	@echo "Running QR matrix integration test with PyBoy..."
	python3 -m pytest tests/qr/test_asm_matrix_generation.py -v -s

test-qr-full: test-qr test-matrix-asm
	@echo "All QR tests passed!"
