from types import SimpleNamespace

from llm_client import _extract_cache_info
from usage_accounting import normalized, aggregate


def test_known_zero_and_unknown():
    inputs = [{'prompt_tokens': 1000, 'prompt_cache_hit_tokens': 800},
              {'prompt_tokens': 1000, 'prompt_tokens_details': {'cached_tokens': 0}},
              {'prompt_tokens': 700}]
    info = [_extract_cache_info(SimpleNamespace(model_dump=lambda: {'usage': u})) for u in inputs]
    assert info == [(800, 1000), (0, 1000), None]
    assert aggregate(inputs) == {'input': 2700, 'hit': 800, 'miss': 1200}


def test_anthropic_reads_writes_and_unknowns():
    u = dict(input_tokens=60, cache_creation_input_tokens=10, cache_read_input_tokens=30,
             output_tokens=7)
    assert normalized(u) == dict(input=100, output=7, hit=30, miss=70, write=10)
    assert normalized(dict(u, prompt_tokens=100)) == normalized(u)
    assert normalized({})['input'] is None
    assert normalized({'prompt_tokens': 10, 'prompt_cache_hit_tokens': 20})['hit'] is None
