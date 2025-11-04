; Absolute minimal Game Boy ROM for testing
SECTION "Header", ROM0[$0100]
    nop
    jp Start

    ; Nintendo logo - will be patched by rgbfix
    ds $0150 - @

SECTION "Main", ROM0[$0150]
Start:
    ; Set breadcrumb immediately
    ld a, $AA
    ld [$C700], a

    ; Infinite loop
.loop:
    jr .loop
