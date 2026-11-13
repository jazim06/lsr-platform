# Fonts for generated PDFs

Used by `app/services/report_service.py` so that the LSR and the bank letter print Tamil (P1-08).

**Hind Madurai** covers Tamil and Latin (plus ₹, dashes and quotes) in one font. One font matters:
ReportLab mis-shapes a word that mixes two fonts (tried with Noto Sans + Noto Sans Tamil: "தெரு,"
lost its comma, "பட்டா.pdf" lost ".pdf"). Tamil is shaped with HarfBuzz (`uharfbuzz`, in
requirements.txt); without shaping, Tamil vowel signs print in the wrong order, so the service
refuses to print Tamil rather than print it wrongly.

| File | Source | SHA-256 |
|---|---|---|
| HindMadurai-Regular.ttf | https://github.com/google/fonts/tree/main/ofl/hindmadurai | 8bd56d6002d4fe4f5f378dd29f9ad382dbbd03a2bf16da24599aabe33f9b55b3 |
| HindMadurai-Bold.ttf | same | 842086c4312100a032494dcb43fa7afc69ad5772fe004865e0761f92165910a1 |

Licence: SIL Open Font License 1.1 (`OFL-HindMadurai.txt`), Copyright (c) 2015 Indian Type Foundry.
It allows bundling and redistribution with software. Downloaded 2026-11-07.
