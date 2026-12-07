LED Court, revision A
5 mm 16 x 24 LED table tennis in through-hole 74LS TTL

Start with LED-Court-guide.pdf for controls, mechanics, circuits and bench checks.
Open KiCad/LED-Court.kicad_pro in KiCad 9, then open the top-level schematic.
Keep all KiCad files and the Court library together in the same directory.
LED-Court-schematic.pdf is the full drawing set.
LED-Court-BOM.csv lists parts and orderable references.
LED-Court-pins.csv lists physical pins and their nets. D2 through D385 have X/Y locations.

The checks directory records schematic ERC and ideal digital checks.
The two Python files in checks run the digital model on a computer for verification.
The hardware runs entirely in 74LS TTL. Bench validation and PCB routing are pending.
