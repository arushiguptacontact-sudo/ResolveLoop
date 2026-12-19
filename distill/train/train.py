"""LoRA fine-tune of a small instruct model for Ferrow triage (Week 5, ADR 0006).

Runs inside the GPU training container (distill/train/Dockerfile) on one NVIDIA L4:

    python train.py --base unsloth/Llama-3.2-3B-Instruct --data /data --out /out --name llama3b

/data holds train.jsonl and val.jsonl (chat-format rows from resolveloop.distill.build_dataset).
/out receives:
  <name>/adapter/          LoRA adapter (small)
  <name>/merged/           16-bit merged model, served by vLLM
  <name>/val_metrics.json  JSON validity, product/issue accuracy, latency on the val split
  <name>/train_log.json    loss curve and run settings

Standalone on purpose: no resolveloop import, so the image stays small. The label sets are read
from product_map.yaml, copied into the image.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import yaml


def load_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open()]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--data", default="/data")
    ap.add_argument("--out", default="/out")
    ap.add_argument("--name", required=True)
    ap.add_argument("--epochs", type=float, default=2.0)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--max-len", type=int, default=3072)  # longest row ~2,060 tokens
    ap.add_argument("--val-limit", type=int, default=300)
    args = ap.parse_args()

    # Imported here so --help works without a GPU. Unsloth must come before trl/transformers.
    from unsloth import FastLanguageModel  # isort: skip
    from unsloth.chat_templates import train_on_responses_only  # isort: skip
    import inspect

    import torch
    from datasets import Dataset
    from trl import SFTConfig, SFTTrainer

    out = Path(args.out) / args.name
    out.mkdir(parents=True, exist_ok=True)
    tax = yaml.safe_load(Path("product_map.yaml").read_text())
    products, issues = set(tax["eu_products"]), set(tax["eu_issues"])

    model, tok = FastLanguageModel.from_pretrained(
        args.base, max_seq_length=args.max_len, load_in_4bit=True, dtype=None)
    model = FastLanguageModel.get_peft_model(
        model, r=args.rank, lora_alpha=args.rank, lora_dropout=0.0, bias="none",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj",
                        "down_proj"],
        use_gradient_checkpointing="unsloth", random_state=20261220)

    train = load_rows(Path(args.data) / "train.jsonl")
    val = load_rows(Path(args.data) / "val.jsonl")
    ds = Dataset.from_list([{"text": tok.apply_chat_template(r["messages"], tokenize=False)}
                            for r in train])

    # TRL renamed max_seq_length -> max_length and tokenizer -> processing_class; accept both.
    cfg_params = inspect.signature(SFTConfig.__init__).parameters
    len_key = "max_length" if "max_length" in cfg_params else "max_seq_length"
    cfg = SFTConfig(output_dir=str(out / "ckpt"), dataset_text_field="text",
                    per_device_train_batch_size=2, gradient_accumulation_steps=8,
                    num_train_epochs=args.epochs, learning_rate=args.lr,
                    lr_scheduler_type="cosine", warmup_ratio=0.03, logging_steps=10,
                    save_strategy="no", bf16=torch.cuda.is_bf16_supported(),
                    fp16=not torch.cuda.is_bf16_supported(), seed=20261220, report_to=[],
                    **{len_key: args.max_len})
    tr_params = inspect.signature(SFTTrainer.__init__).parameters
    tok_key = "processing_class" if "processing_class" in tr_params else "tokenizer"
    trainer = SFTTrainer(model=model, train_dataset=ds, args=cfg, **{tok_key: tok})
    # Loss on the assistant's JSON only, not on the long system prompt and complaint.
    instr, resp = _template_markers(tok)
    trainer = train_on_responses_only(trainer, instruction_part=instr, response_part=resp)
    t0 = time.time()
    result = trainer.train()
    train_seconds = round(time.time() - t0, 1)

    model.save_pretrained(str(out / "adapter"))
    tok.save_pretrained(str(out / "adapter"))

    # Validation: does it emit valid triage JSON, and does it match the CFPB labels?
    FastLanguageModel.for_inference(model)
    ok = prod = iss = 0
    secs = []
    for r in val[: args.val_limit]:
        prompt = tok.apply_chat_template(r["messages"][:2], tokenize=False,
                                         add_generation_prompt=True)
        gold = json.loads(r["messages"][2]["content"])
        ids = tok(prompt, return_tensors="pt").to(model.device)
        t1 = time.time()
        gen = model.generate(**ids, max_new_tokens=300, do_sample=False)
        secs.append(time.time() - t1)
        text = tok.decode(gen[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
        try:
            pred = json.loads(text.strip())
            valid = pred.get("product") in products and pred.get("issue") in issues
        except (json.JSONDecodeError, AttributeError):
            pred, valid = {}, False
        ok += valid
        prod += pred.get("product") == gold["product"]
        iss += pred.get("issue") == gold["issue"]
    n = min(len(val), args.val_limit)
    secs.sort()
    metrics = {"base": args.base, "name": args.name, "n_val": n,
               "json_valid": round(ok / n, 4), "product_accuracy": round(prod / n, 4),
               "issue_accuracy": round(iss / n, 4),
               "p50_generate_s": round(secs[n // 2], 3),
               "p95_generate_s": round(secs[int(n * .95)], 3),
               "train_seconds": train_seconds, "train_rows": len(train),
               "final_loss": round(result.training_loss, 4),
               "gpu": torch.cuda.get_device_name(0)}
    (out / "val_metrics.json").write_text(json.dumps(metrics, indent=2))
    (out / "train_log.json").write_text(json.dumps(
        {"args": vars(args), "log_history": trainer.state.log_history}, indent=2))
    print(json.dumps(metrics, indent=2))

    # Merged 16-bit weights for vLLM (no adapter plumbing at serving time).
    model.save_pretrained_merged(str(out / "merged"), tok, save_method="merged_16bit")


def _template_markers(tok) -> tuple[str, str]:
    """Header strings that start a user turn and an assistant turn in this model's template."""
    probe = tok.apply_chat_template(
        [{"role": "user", "content": "U"}, {"role": "assistant", "content": "A"}], tokenize=False)
    if "<|start_header_id|>" in probe:  # Llama 3.x
        return ("<|start_header_id|>user<|end_header_id|>\n\n",
                "<|start_header_id|>assistant<|end_header_id|>\n\n")
    if "<extra_id_1>" in probe:  # Nemotron-Mini
        return ("<extra_id_1>User\n", "<extra_id_1>Assistant\n")
    raise SystemExit(f"unknown chat template; set markers for this model:\n{probe[:400]}")


if __name__ == "__main__":
    main()
