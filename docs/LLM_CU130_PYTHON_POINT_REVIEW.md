# CPython 3.11.18 wheel metadata review

TRN-13A10 checked the 86 frozen Windows x64 wheel candidates against the CPython 3.11.18 archive selected in A9. All 86 filenames carry compatible tags. Metadata tied to 84 selected wheels declares Python ranges that include 3.11.18. The mpmath and torchao records have no declared Python range in the consulted metadata. Neither is counted as a declared-range pass. [Evidence receipt](patches/TRN-13A10-python-point.json)

The review reused twelve retained core metadata sidecars and joined the other 74 exact-version PyPI responses to the selected wheel filename, URL and declared SHA-256. The receipt identifies whether the range comes from core metadata, the PyPI file record or release metadata. This helps Training Setup explain the remaining uncertainty before acquisition. The declared ranges and filename tags establish a static result. Payload verification, native imports, bundled license review, tokenizer and loss-mask checks, separate pilot approval and signed Training host qualification remain open.

Next, review the exact license texts for the three remaining A8 declaration gaps and record any bundled notices that require inspecting the selected payloads. Carry mpmath and torchao into the eventual native qualification plan with their absent Python ranges explicit.
