# cu130 candidate wheel license metadata

TRN-13A8 reconciled ten missing license declarations from the acquisition inventory. Each record joins the selected wheel filename and declared wheel hash to core metadata verified against its declared SHA-256. The review used nine PyPI index records and the retained xformers metadata from A5. This gives Training Setup clearer evidence to present during acquisition review. [Evidence receipt](patches/TRN-13A8-license-metadata.json)

Seven wheels declare a license family through classifiers. Colorama, Jinja2 and xformers declare BSD. markdown-it-py and mdurl declare MIT. Safetensors and tokenizers declare Apache. These are classifier labels and leave the exact terms and bundled notices for review. The other three wheels, cut-cross-entropy, hf-transfer and torchao, reference a `LICENSE` file without declaring its terms in the sidecar. All ten lack a `License-Expression` field.

The next independent step is to complete the acquisition budget with the isolated Python runtime and remaining model files. Exact license texts and bundled notices remain an acquisition gate. TRN-13A also retains native compatibility, tokenizer and loss-mask checks, separate pilot approval, and Training host package qualification.
