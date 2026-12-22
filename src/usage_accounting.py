"""按实际发送的请求归一化计量，未知值不能当成零。"""

_AGGREGATE_KEYS = ('input', 'output', 'hit', 'write', 'miss', 'uncached', 'reasoning')


def _first_present(mapping: dict, *keys: str):
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return None


def normalized(usage) -> dict:
    """将各协议的 usage 字典归一化为统一的 token 字段，未知项返回 None。

    - input: 总输入 tokens（含缓存读取、缓存创建和普通输入）
    - output: 总输出 tokens（含思考量 reasoning）
    - hit: 缓存读取 tokens
    - write: 缓存创建 tokens
    - miss: input - hit（兼容旧字段）
    - uncached: 普通输入 tokens（不含缓存读取和已上报的缓存创建）
    - reasoning: 输出中的思考 tokens
    """
    u = usage or {}
    if not isinstance(u, dict):
        u = {}

    def count(value):
        return value if type(value) is int and value >= 0 else None

    raw_input = count(_first_present(u, 'prompt_tokens', 'input_tokens'))
    total = raw_input
    output = count(_first_present(u, 'completion_tokens', 'output_tokens'))
    detail = u.get('prompt_tokens_details') or u.get('input_tokens_details') or {}
    if not isinstance(detail, dict):
        detail = {}
    out_detail = u.get('completion_tokens_details') or u.get('output_tokens_details') or {}
    if not isinstance(out_detail, dict):
        out_detail = {}

    if 'cache_read_input_tokens' in u:
        hit = count(u.get('cache_read_input_tokens'))
    else:
        raw_hit = _first_present(u, 'prompt_cache_hit_tokens')
        if raw_hit is not None:
            hit = count(raw_hit)
        else:
            hit = count(_first_present(detail, 'cached_tokens'))

    raw_write = _first_present(u, 'cache_creation_input_tokens')
    if raw_write is not None:
        write = count(raw_write)
    else:
        write = count(_first_present(detail, 'cache_creation_input_tokens', 'cache_write_tokens'))

    anthropic_native = (
        'prompt_tokens' not in u
        and ('cache_read_input_tokens' in u or 'cache_creation_input_tokens' in u)
    )
    if anthropic_native and total is not None:
        total += (hit or 0) + (write or 0)

    miss = count(u.get('prompt_cache_miss_tokens'))
    if total is None and hit is not None and miss is not None:
        total = hit + miss

    if total is None or hit is None or hit > total:
        hit = None
    if total is None or write is None or write > total:
        write = None
    if total is not None and hit is not None and write is not None and hit + write > total:
        hit = None
        write = None

    uncached = None
    if hit is not None:
        uncached = total - hit - (write or 0)
    elif anthropic_native and raw_input is not None:
        uncached = raw_input

    raw_reasoning = _first_present(out_detail, 'reasoning_tokens')
    if raw_reasoning is not None:
        reasoning = count(raw_reasoning)
    else:
        reasoning = count(_first_present(u, 'reasoning_tokens'))
    if output is not None and reasoning is not None and reasoning > output:
        reasoning = None

    return dict(
        input=total,
        output=output,
        hit=hit,
        write=write,
        miss=total - hit if hit is not None else None,
        uncached=uncached,
        reasoning=reasoning,
    )


def aggregate(usages) -> dict:
    """汇总多条 usage；某字段全部未知时不包含该键，避免把未知当成零。"""
    rows = [normalized(u) for u in usages]
    return {
        key: sum(row[key] for row in rows if row[key] is not None)
        for key in _AGGREGATE_KEYS
        if any(row[key] is not None for row in rows)
    }
