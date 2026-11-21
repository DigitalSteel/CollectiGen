# cu130 candidate acquisition inventory

TRN-13A7 records one proposed wheel for each of the 86 packages in the A6 graph. The evidence identifies the filename, declared SHA-256, source, size and available license declaration for each wheel. Selection used the ordered Windows x64 CPython 3.11 compatibility tags and hashes from A6. The three cu130 records reuse A5. The other 83 use exact-version PyPI release metadata. [Inventory receipt](patches/TRN-13A7-acquisition-inventory.json)

The wheels total 2,259,154,618 bytes. The frozen model weights add 1,503,300,328 bytes, bringing the subtotal to 3,762,454,946 bytes. That leaves 532,512,350 bytes under the proposed 4 GiB acquisition ceiling before Python, the remaining model files and any other acquisition overhead. Installed disk use and GPU memory remain unmeasured. This work used published metadata. Payload verification and installation remain separate gates.

Ten records lack a usable license declaration in the consulted metadata. The receipt names them individually. The other declarations still require review against the exact distributions and bundled native libraries. The inventory gives Training Setup concrete sizes and source identities to show before a user approves acquisition.

The next step is to reconcile those ten license records and complete the acquisition total, including the isolated Python runtime and remaining model files. TRN-13A still requires native compatibility, tokenizer and loss-mask verification, and separately authorized pilot execution. Runtime delivery remains with the existing Training host and its package qualification.
