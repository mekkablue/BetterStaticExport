# Better Static Export

Plug-in for Glyphs 3 and 4 that post-processes statically exported fonts. The counterpart to [Better VF Export](https://github.com/mekkablue/BetterVFExport) for static instances.

* Runs automatically after every static export (OTF, TTF, WOFF, WOFF2). Variable font exports are ignored.
* Rebuilds name IDs 1 and 2 (RIBBI) from name IDs 16 and 17: ID 2 becomes `Regular`, `Italic`, `Bold` or `Bold Italic`, and every other style word moves into ID 1.
* Falls back to the full name (ID 4) if a font has no name IDs 16 and 17.
* Converts `Oblique` to `Italic` in name IDs 1 and 2.
* Sets the RIBBI style bits in `OS/2` (`fsSelection`) and `head` (`macStyle`) to match the new name ID 2.
* Adds an empty `fvar` and an empty `DSIG` table to TTF exports if they are missing.
* Saves a font only if something changed, so exporting again is harmless.
* Reports what it changed in the Macro Window.

## Which exports it processes

After each export of a static instance, the plug-in opens every exported font file ending in `.otf`, `.ttf`, `.woff` or `.woff2`, fixes it, and saves it again in place. Exports of variable font settings are ignored; use Better VF Export for those. There is nothing to configure.

## Name IDs 1 and 2 (RIBBI)

Name ID 16 (Typographic Family Name) and 17 (Typographic Subfamily Name) are the source of truth. The plug-in rewrites the legacy names from them:

* Name ID 2 (Subfamily Name) becomes one of `Regular`, `Italic`, `Bold` or `Bold Italic`.
* Name ID 1 (Family Name) becomes the typographic family name plus every style word that does not fit into RIBBI.
* Name IDs 16 and 17 are never touched.

| ID 16 | ID 17 | → ID 1 | → ID 2 |
|---|---|---|---|
| Family | Regular | Family | Regular |
| Family | Italic | Family | Italic |
| Family | Regular Italic | Family | Italic |
| Family | Bold Italic | Family | Bold Italic |
| Family | Medium Italic | Family Medium | Italic |
| Family | Semibold | Family Semibold | Regular |
| Family | Extra Bold | Family Extra Bold | Regular |
| Family | Condensed Bold | Family Condensed | Bold |
| Family | Light Oblique | Family Light | Italic |

Details:

* Every platform and language that has both name IDs 16 and 17 is handled on its own (Windows and Macintosh, localized names too).
* `Bold` only counts as Bold if it is not part of another weight name: `Semi Bold`, `Demi Bold`, `Extra Bold`, `Ultra Bold` and `Super Bold` stay in name ID 1.
* `Oblique` is converted to `Italic` in name IDs 1 and 2, because RIBBI has no Oblique: it never stays in ID 1, and ID 2 says `Italic`.
* `Regular` next to other style words is dropped (`Condensed Regular` gives `Family Condensed`).
* If a platform has only one of name IDs 16 and 17, it is skipped and a warning is printed.

## No name IDs 16 and 17: the full name

If a platform has no name IDs 16 and 17, name IDs 1 and 2 are derived from the full name (ID 4) the same way: everything that is not RIBBI (`Bold`, `Italic`, `Oblique`, `Regular`) stays in ID 1, the rest goes into ID 2. A full name like `Family Medium Oblique` gives `Family Medium` and `Italic`.

Caveat: this looks at all words of the full name, so a family name that itself contains `Bold` or `Italic` is misread. Platforms without name ID 4 are left alone.

## RIBBI style bits in OS/2 and head

After the names, the plug-in sets the RIBBI style bits to match the new name ID 2 (of the Windows English name if there is one):

| ID 2 | `fsSelection` italic (bit 0) | bold (bit 5) | regular (bit 6) | `macStyle` bold (bit 0) | italic (bit 1) |
|---|---|---|---|---|---|
| Regular | off | off | on | off | off |
| Italic | on | off | off | off | on |
| Bold | off | on | off | on | off |
| Bold Italic | on | on | off | on | on |

All other bits (e.g., *Use Typo Metrics*) are kept.

## Empty fvar and DSIG tables for TTF

For `.ttf` exports, the plug-in adds an empty `fvar` table (no axes, no instances) and an empty `DSIG` table (no signatures) if the font does not have them yet. Existing tables are kept, and other formats (`.otf`, `.woff`, `.woff2`) are not touched.

## Report in the Macro Window

The plug-in prints one entry per font file to the Macro Window, listing every change (`name ID 2: ‘Regular’ → ‘Italic’`, `OS/2 fsSelection: …`, `added empty DSIG table`) or `nothing to fix`. If a file cannot be processed, the plug-in prints the error with the file name, opens the Macro Window, and carries on with the other files.

## Installation

1. Open *Window > Plugin Manager* and install the *Better Static Export* plug-in. It requires the installation of the *Python* and *FontTools* modules. (Or copy `BetterStaticExport.glyphsPlugin` into `~/Library/Application Support/Glyphs 3/Plugins/` or the `Glyphs 4` equivalent.)
2. Restart Glyphs.

After the restart you should see a note at the bottom of your *File* menu that confirms that Better Static Export is active.

## Usage

Export as usual with *File > Export > OTF/TTF.* The plug-in does its work right after the export. Check the Macro Window for the report.

## Requirements

The plugin works in Glyphs 4, and in Glyphs 3.3 or later.

## License

Copyright 2025 Rainer Erich Scheichelbauer (@mekkablue).

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

http://www.apache.org/licenses/LICENSE-2.0

See the License file included in this repository for further details.
