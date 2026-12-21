"""按实际发送的请求归一化计量，未知值不能当成零。"""


def normalized(usage):
    u = usage or {}
    if not isinstance(u, dict):
        u = {}

    def count(value):
        return value if type(value) is int and value >= 0 else None

    total = count(u.get('prompt_tokens', u.get('input_tokens')))
    output = count(u.get('completion_tokens', u.get('output_tokens')))
    detail = u.get('prompt_tokens_details') or u.get('input_tokens_details') or {}
    if not isinstance(detail, dict):
        detail = {}
    hit = count(u.get('prompt_cache_hit_tokens', detail.get('cached_tokens')))
    write = count(u.get('cache_creation_input_tokens', detail.get('cache_write_tokens')))
    if 'cache_read_input_tokens' in u or 'cache_creation_input_tokens' in u:
        hit = count(u.get('cache_read_input_tokens'))
        if 'prompt_tokens' not in u and total is not None:
            total += (hit or 0) + (write or 0)
    miss = count(u.get('prompt_cache_miss_tokens'))
    if total is None and hit is not None and miss is not None:
        total = hit + miss
    if total is None or hit is None or hit > total:
        hit = None
    return dict(input=total, output=output, hit=hit, write=write,
                miss=total - hit if hit is not None else None)


def aggregate(usages):
    rows = [normalized(u) for u in usages]
    return {key: sum(row[key] for row in rows if row[key] is not None)
            for key in ('input', 'output', 'hit', 'write', 'miss')
            if any(row[key] is not None for row in rows)}
