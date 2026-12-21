"""离线估算合成样例的提示词开销，不发送请求。运行 python scripts/translation_baseline.py。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from llm_client import bind_request_context
from prompts import build_system_prompt, build_ui_system_prompt, build_batch_user_prompt
from token_budget import estimate_messages_tokens, tokenizer_mode
from translator import _submit_translations_tools


def measure(content_type, size, extract):
    rows = [dict(original_text=f'Welcome to Harbor, [player]! {i}', character='a')
            for i in range(size)]
    with bind_request_context(extra={'term_extract': extract, 'stage': content_type}):
        system = build_ui_system_prompt if content_type == 'ui' else build_system_prompt
        messages = [{'role': 'system', 'content': system('Harbor → 港口')},
                    {'role': 'user', 'content': build_batch_user_prompt(rows, None, content_type)}]
        return estimate_messages_tokens(messages, _submit_translations_tools())


if __name__ == '__main__':
    print(json.dumps({'tokenizer': tokenizer_mode(), 'sample': 'harbor-v1',
                      'cases': [dict(task=kind, size=n, terms_on=measure(kind, n, True),
                                     terms_off=measure(kind, n, False))
                                for kind in ('dialogue', 'ui') for n in (1, 20, 50)]}))
