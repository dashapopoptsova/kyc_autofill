from __future__ import annotations
from pathlib import Path
import argparse

from .filler import fill
from .utils import load_json, save_json, flatten_canon_keys
from .llm_or_analyzer import analyze_template_with_openrouter


def cmd_run(args):
    out_dir = Path(args.out or "outputs")
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.use_llm:
        # LLM (OpenRouter): сразу получаем bindings по канону
        bj = analyze_template_with_openrouter(args.template, args.canon, model=args.model)
        save_json(bj, out_dir / "bindings.json")
        print(f"[run/llm-or] bindings saved: {out_dir / 'bindings.json'}")
    else:
        # локальный путь (fallback)
        from .analyzer import analyze
        from .mapper import map_to_canon
        aj = analyze(args.template)
        save_json(aj.model_dump(by_alias=True), out_dir / "analyzer.json")
        canon = load_json(args.canon)
        canon_keys = flatten_canon_keys(canon)
        bj_model = map_to_canon(aj, canon_keys)
        save_json(bj_model.model_dump(by_alias=True), out_dir / "bindings.json")

    values = load_json(args.values)
    bindings = load_json(out_dir / "bindings.json")
    out_file = fill(args.template, bindings, values, str(out_dir))
    print(f"[run] filled file: {out_file}")


def main():
    p = argparse.ArgumentParser("KYC Autofill")
    sub = p.add_subparsers(required=True)

    r = sub.add_parser("run", help="Analyze → Map (LLM/OpenRouter or local) → Fill")
    r.add_argument("template")
    r.add_argument("--canon", default="data/canon.json")
    r.add_argument("--values", default="data/company_values.json")
    r.add_argument("--out", default="outputs")
    r.add_argument("--use-llm", action="store_true")
    r.add_argument("--model", default="openai/gpt-4o-mini")
    r.set_defaults(func=cmd_run)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
