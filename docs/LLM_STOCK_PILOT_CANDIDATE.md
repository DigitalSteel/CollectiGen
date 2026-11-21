# First language-training stock pilot candidate

TRN-13A2 research boundary, 2026-11-04. Extends the
[stock contract](LLM_STOCK_ADAPTER_CONTRACT.md) with exact metadata and a generated
raw fixture. **This is not a resolved environment or authorized execution request.**
TRN-13A and its stock proof remain open; no model weights or software wheels were downloaded.

## Pinned model and template decision

Candidate: [Qwen/Qwen3-0.6B at c1899de289a04d12100db370d81485cdf75e47ca](https://huggingface.co/Qwen/Qwen3-0.6B/tree/c1899de289a04d12100db370d81485cdf75e47ca).
Official metadata records Qwen3ForCausalLM, Apache-2.0 and no gating. It lists
one model.safetensors payload of 1,503,300,328 bytes. The receipt retains its LFS
hash, tokenizer/config file identities and the exact model commit. These are
metadata observations, not loaded model identity or license clearance of an
entire environment. The small model is a pipeline candidate, not a product ceiling.

The [pinned tokenizer configuration](https://huggingface.co/Qwen/Qwen3-0.6B/blob/c1899de289a04d12100db370d81485cdf75e47ca/tokenizer_config.json)
contains an enable_thinking branch and EOS <|im_end|>, but no generation-mask
blocks. There is no separate .jinja file in the pinned model's file list. Do not
assume assistant-only loss is available from that unmodified template.
Candidate projection: preserve raw records, render the user prompt exactly once
with proposed enable_thinking=False, then explicitly train completion tokens and
EOS. Verify exact prefix/target boundaries, labels, special tokens and token
lengths with the chosen tokenizer before training. No template patch, automatic
role flattening or inferred deployment/context/quality support is admitted.

## Candidate software inputs

| Package | Candidate version |
| --- | --- |
| Unsloth Core | 2026.11.1 |
| TRL | 1.15.0 |
| Torch | 2.14.0 |
| Transformers | 5.17.0 |
| PEFT | 0.21.2 |
| bitsandbytes | 0.50.2 |

Versioned official PyPI metadata exposes one selected Python3.11/Windows-amd64
or pure-Python wheel for each direct candidate. The receipt pins names, URLs,
SHA-256 and sizes. Their combined 206,257,501 bytes are a direct-input subtotal,
not total installation/download size. Nine selected direct dependency checks
pass; **37 active dependencies are unresolved**. This is not a full resolver lock.
In particular, wheel tags do not prove a CUDA-enabled build or Blackwell kernels.
A separately reviewed acquisition must resolve the full native/runtime graph
and exact CUDA channel before import, model download or GPU execution.

## Generated fixture and proposed bounded run

The receipt embeds32synthetic records with stable example/group/source IDs,
permissions, raw projection and deterministic splits:16train,8validation,8test.
The task returns a small JSON color label. The raw JSONL checksum is
`77569b4d72284fd2e2800c06c66ea96d61d5afe8291cf6e22b065305ef58bd43`. Raw examples remain separate from rendered
prompt/completion/EOS and unmaterialized token/loss masks. No private data,
provider conversation or Local Only content was inspected.

This is a toy plumbing smoke; shared task structure is not generalization or
usefulness evidence. A base model may already answer it perfectly. Actual pilot
proof must verify trainable tensor changes and fresh-loaded adapter parameter
identity, not merely identical easy-task answers or decreasing loss.

Proposed draft: native Windows/Python3.11, one selected GPU, completion-only SFT,
packing off, max training length256, microbatch1, accumulation1, four steps,
seed42, LoRA rank8/alpha16/dropout0 on verified q_proj/v_proj, adamw_torch.
Quantized-base compute dtype and kernel compatibility remain admission inputs.
Training length is independent of the model's deployment context.

Proposed ceilings:300seconds runtime,6GiB additional GPU memory, at least8GiB
free before loading,4GiB acquisition and8GiB isolated disk. These limits are
unmeasured and not execution approval. The complete lock and actual device
headroom must fit them; stop/retain evidence rather than silently enlarge them,
change quality settings or unload another model. Use an isolated environment,
model/cache and output scope; never mutate CollectiGen's managed environment or
the currently active model. No cloud, hub publication or automatic restarts.

## Resume point and delivery

Resolve the37remaining dependencies, CUDA wheel channel, licenses/hash inventory,
actual paths and resource admission. Then prepare the separately required exact
stock-pilot decision under TRN-13A. That execution must prove load/quantization,
train/verified save/fresh reload/evaluation and owned stop/checkpoint/cleanup.
Retain unknown effects and partial outputs; an inference adapter is not a resume
checkpoint. No supported tuple or Training host is admitted by this research.

No software/module version, binary or README release refresh is created. Existing
Trainer host/public-composition and original C3A/fixture/Root/Reader limits remain.
Do not repeat this unchanged metadata campaign while execution admission is open;
continue independent dependency-safe roadmap work.
