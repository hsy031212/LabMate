"""Train or continue a LabMate Qwen3 LoRA adapter on validated JSONL."""

import argparse
import json
from pathlib import Path

from prepare_data import TOOLS, read_jsonl

BASE = "Qwen/Qwen3-0.6B"
BASE_REVISION = "f4863e37bee8eb683cd9261b13d9a87957ac7d88"
MAX_LENGTH = 4096


def encode(tokenizer, messages, max_length):
    options = {"tokenize": False, "tools": TOOLS, "enable_thinking": False}
    prompt = tokenizer.apply_chat_template(messages[:-1], add_generation_prompt=True, **options)
    complete = tokenizer.apply_chat_template(messages, **options)
    if not complete.startswith(prompt):
        raise ValueError("Qwen3 대화 템플릿에서 assistant 정답의 시작 위치를 찾지 못했습니다.")
    context = tokenizer(prompt, add_special_tokens=False)["input_ids"]
    target = tokenizer(complete[len(prompt):], add_special_tokens=False)["input_ids"]
    length = len(context) + len(target)
    if not target or length > max_length:
        raise ValueError(f"assistant 정답 길이 또는 전체 토큰 길이를 확인하세요 ({length}/{max_length}).")
    if messages[-1].get("tool_calls") and "<tool_call>" not in complete[len(prompt):]:
        raise ValueError("Qwen3 템플릿이 도구 호출 정답을 렌더링하지 못했습니다.")
    return {"input_ids": context + target, "labels": [-100] * len(context) + target}


def train(args):
    import torch
    from peft import LoraConfig, PeftModel, get_peft_model
    from transformers import (
        AutoModelForCausalLM, AutoTokenizer, DataCollatorForSeq2Seq, Trainer, TrainingArguments, set_seed,
    )

    revision = args.revision or (BASE_REVISION if args.base == BASE else None)
    set_seed(0)
    tokenizer = AutoTokenizer.from_pretrained(args.base, revision=revision)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    datasets = {}
    for split in ("train", "validation"):
        path = args.data / f"{split}.jsonl"
        rows = []
        for line, row in read_jsonl(path):
            try:
                rows.append(encode(tokenizer, row["messages"], args.max_length))
            except (KeyError, ValueError) as exc:
                raise ValueError(f"{path}:{line}: {exc}") from exc
        if not rows:
            raise ValueError(f"{path}에 예제가 없습니다.")
        datasets[split] = rows

    model = AutoModelForCausalLM.from_pretrained(
        args.base, revision=revision, dtype=torch.float32, attn_implementation="sdpa",
    )
    if args.adapter:
        model = PeftModel.from_pretrained(model, str(args.adapter), is_trainable=True)
    else:
        model = get_peft_model(model, LoraConfig(
            r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        ))
    model.config.use_cache = False
    model.print_trainable_parameters()
    cuda = torch.cuda.is_available()
    bf16 = cuda and torch.cuda.is_bf16_supported(including_emulation=False)
    trainer = Trainer(
        model=model,
        args=TrainingArguments(
            output_dir=str(args.output / "checkpoints"), seed=0, report_to="none",
            per_device_train_batch_size=args.batch, per_device_eval_batch_size=1,
            num_train_epochs=args.epochs, gradient_accumulation_steps=args.accum,
            max_steps=args.max_steps, learning_rate=args.lr, warmup_ratio=0.05,
            lr_scheduler_type="cosine", gradient_checkpointing=True,
            gradient_checkpointing_kwargs={"use_reentrant": False},
            bf16=bf16, fp16=cuda and not bf16, use_cpu=not cuda,
            eval_strategy="epoch", prediction_loss_only=True, save_strategy="epoch", save_total_limit=2,
            logging_steps=5,
        ),
        train_dataset=datasets["train"],
        eval_dataset=datasets["validation"],
        data_collator=DataCollatorForSeq2Seq(tokenizer=tokenizer, label_pad_token_id=-100, pad_to_multiple_of=8),
        processing_class=tokenizer,
    )
    trainer.train()
    model.config.use_cache = True
    model.save_pretrained(args.output / "adapter")
    tokenizer.save_pretrained(args.output / "adapter")
    report = {
        "base": args.base, "revision": revision, "initialized_from_adapter": str(args.adapter or ""),
        "max_length": args.max_length, "train": len(datasets["train"]), "validation": len(datasets["validation"]),
        "log": trainer.state.log_history,
    }
    (args.output / "training_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.merge:
        merged = model.merge_and_unload().to(dtype=torch.float16)
        merged.save_pretrained(args.output / "merged", safe_serialization=True)
        tokenizer.save_pretrained(args.output / "merged")
    print(f"저장 완료 {args.output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base", default=BASE, help="Hugging Face 모델 ID 또는 기존 HF 모델 폴더")
    parser.add_argument("--revision", help="베이스 모델 리비전")
    parser.add_argument("--adapter", type=Path, help="동일 베이스에서 학습한 기존 PEFT adapter 폴더")
    parser.add_argument("--max-length", type=int, default=MAX_LENGTH)
    parser.add_argument("--epochs", type=float, default=2)
    parser.add_argument("--batch", type=int, default=1)
    parser.add_argument("--accum", type=int, default=16)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--max-steps", type=int, default=-1)
    parser.add_argument("--merge", action="store_true", help="GGUF 변환 가능한 병합 HF 모델도 저장")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("출력 폴더가 이미 있습니다. 새 경로를 지정하세요.")
    if min(args.epochs, args.batch, args.accum, args.max_length, args.lr) <= 0:
        parser.error("epochs, batch, accum, max-length, lr은 양수여야 합니다.")
    if args.adapter and not (args.adapter / "adapter_config.json").is_file():
        parser.error("adapter_config.json을 포함한 PEFT 폴더를 지정하세요.")
    train(args)


if __name__ == "__main__":
    main()
