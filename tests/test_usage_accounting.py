from types import SimpleNamespace

from llm_client import _extract_cache_info
from usage_accounting import normalized, aggregate


def test_known_zero_and_unknown():
    inputs = [{'prompt_tokens': 1000, 'prompt_cache_hit_tokens': 800},
              {'prompt_tokens': 1000, 'prompt_tokens_details': {'cached_tokens': 0}},
              {'prompt_tokens': 700}]
    info = [_extract_cache_info(SimpleNamespace(model_dump=lambda: {'usage': u})) for u in inputs]
    assert info == [(800, 1000), (0, 1000), None]
    assert aggregate(inputs) == {'input': 2700, 'hit': 800, 'miss': 1200, 'uncached': 1200}


def test_anthropic_reads_writes_and_unknowns():
    u = dict(input_tokens=60, cache_creation_input_tokens=10, cache_read_input_tokens=30,
             output_tokens=7)
    assert normalized(u) == dict(
        input=100, output=7, hit=30, miss=70, write=10, uncached=60, reasoning=None)
    assert normalized(dict(u, prompt_tokens=100)) == normalized(u)
    assert normalized({})['input'] is None
    assert normalized({'prompt_tokens': 10, 'prompt_cache_hit_tokens': 20})['hit'] is None


def test_openai_details_cache_creation_and_reasoning():
    u = {
        'prompt_tokens': 100,
        'prompt_tokens_details': {'cached_tokens': 25, 'cache_creation_input_tokens': 15},
        'completion_tokens': 30,
        'completion_tokens_details': {'reasoning_tokens': 12},
    }
    assert normalized(u) == dict(
        input=100, output=30, hit=25, write=15, miss=75, uncached=60, reasoning=12)

    # 显式 0 保留，不当作未知
    zero = {
        'prompt_tokens': 50,
        'prompt_tokens_details': {'cached_tokens': 0, 'cache_creation_input_tokens': 0},
        'completion_tokens': 10,
        'completion_tokens_details': {'reasoning_tokens': 0},
    }
    assert normalized(zero) == dict(
        input=50, output=10, hit=0, write=0, miss=50, uncached=50, reasoning=0)

    # 顶层 cache_creation_input_tokens 不覆盖 details 中的 cached_tokens
    mixed = {
        'prompt_tokens': 100,
        'prompt_tokens_details': {'cached_tokens': 30},
        'cache_creation_input_tokens': 10,
        'completion_tokens': 20,
    }
    assert normalized(mixed) == dict(
        input=100, output=20, hit=30, write=10, miss=70, uncached=60, reasoning=None)

    # 矛盾数据（hit + write > total 或 reasoning > output）置为未知
    bad_cache = {
        'prompt_tokens': 100,
        'prompt_tokens_details': {'cached_tokens': 70, 'cache_creation_input_tokens': 40},
        'completion_tokens': 10,
        'completion_tokens_details': {'reasoning_tokens': 15},
    }
    assert normalized(bad_cache) == dict(
        input=100, output=10, hit=None, write=None, miss=None, uncached=None, reasoning=None)

    # 非 int / 布尔 / 负数 / 非法对象均视为未知
    assert normalized('bad')['input'] is None
    assert normalized({
        'prompt_tokens': True,
        'completion_tokens': -1,
        'prompt_tokens_details': 'bad',
        'completion_tokens_details': [],
    }) == dict(
        input=None, output=None, hit=None, write=None, miss=None, uncached=None, reasoning=None)


def test_anthropic_native_unknown_hit_and_deepseek_miss_fallback():
    native = {'input_tokens': 40, 'cache_creation_input_tokens': 10, 'cache_read_input_tokens': None}
    n = normalized(native)
    assert n['input'] == 50 and n['hit'] is None and n['write'] == 10 and n['uncached'] == 40

    miss_only = {'prompt_cache_hit_tokens': 30, 'prompt_cache_miss_tokens': 70}
    m = normalized(miss_only)
    assert m['input'] == 100 and m['hit'] == 30 and m['miss'] == 70 and m['uncached'] == 70

    # top-level reasoning_tokens fallback
    r = normalized({'completion_tokens': 20, 'reasoning_tokens': 5})
    assert r['output'] == 20 and r['reasoning'] == 5

    # write > total invalidated
    w_bad = normalized({'prompt_tokens': 10, 'cache_creation_input_tokens': 20})
    assert w_bad['write'] is None

    # cache_write_tokens fallback
    cw = normalized({'prompt_tokens': 100, 'prompt_tokens_details': {'cache_write_tokens': 12}})
    assert cw['write'] == 12 and cw['hit'] is None and cw['uncached'] is None

    # aggregate with reasoning and write
    agg = aggregate([
        {'prompt_tokens': 100, 'prompt_tokens_details': {'cached_tokens': 20, 'cache_creation_input_tokens': 10},
         'completion_tokens': 30, 'completion_tokens_details': {'reasoning_tokens': 8}},
        {'prompt_tokens': 50, 'completion_tokens': 10},
    ])
    assert agg == {
        'input': 150, 'output': 40, 'hit': 20, 'write': 10,
        'miss': 80, 'uncached': 70, 'reasoning': 8,
    }
