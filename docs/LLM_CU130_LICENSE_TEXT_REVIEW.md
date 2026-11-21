# License texts for three cu130 candidate wheels

TRN-13A11 verified the full SHA-256 and declared byte size of the three frozen wheels whose sidecars listed license files without declaring their terms. Each archived `METADATA` hash matched A8. The review read the declared entries in memory. It used the legacy `.dist-info/LICENSE` location for cut-cross-entropy and the `licenses` subdirectory for hf-transfer and torchao. [Packaging specification](https://peps.python.org/pep-0639/) · [Evidence receipt](patches/TRN-13A11-license-text.json)

| Wheel | Bundled text |
| --- | --- |
| cut-cross-entropy 25.1.1 | Apple software terms. The text addresses acceptance by use or installation and includes a patent-rights limitation. Carry the exact terms into the pilot approval record. |
| hf-transfer 0.1.9 | Apache License 2.0 text. |
| torchao 0.18.0 | Three-clause BSD-form text with Meta and Arm copyright notices. |

The receipt preserves each entry's path, length and digest, plus a filename inventory of notice-like entries. This closes the three missing text identifications. The notices and terms for the wider environment still need review before acquisition or distribution. The next step is a concrete pilot approval packet covering exact artifact identities, the bounded native sequence, stop and cleanup criteria, and the remaining license and hardware gates. Training host qualification and signed delivery remain open.
