"""精选和全量工具共用的确认答案说明。提示只引用字段名，不复制译本内容。"""

_SINGLE = '未提供 candidates 时，answer 为 {action: keep|delete|cancel}。'
_KEEP = ('candidates 非空时，用 {action: keep, selected: [...]} 导入所选译本。'
         'selected 须为非空数组，填写本次候选的字符串 id，不能重复。'
         '省略 selected 只导入 exact 和 alias 译本，自定义译本须显式选中。')
_DELETE = '仅 can_delete=true 时可用 {action: delete, selected: [...]} 删除工作副本中的译本，须列出全部候选 id 各一次。'
_SKIP = '仅无目标译本（has_target=false）时可用 {action: skip} 跳过导入。'
_CANCEL = '用 {action: cancel} 取消任务。'

ANSWER_RULES = (
    'question.type=confirm 时查看 question.payload。' + _SINGLE + _KEEP + _DELETE
    + 'has_target 表示是否有目标译本，字段缺省时检查是否有 kind 为 exact 或 alias 的候选。'
    + _SKIP + _CANCEL
    + 'embedded_review 时使用 {action?: recheck|refine_all|cancel, chosen_ids, row_ids}。')


def confirmation_hint(payload: dict) -> str:
    candidates = payload.get('candidates')
    if candidates is None:
        return _SINGLE
    # 只有存在待核对的其他语言时，确认问题才单独下发 has_target。
    has_target = payload.get('has_target') or any(c.get('kind') in ('exact', 'alias') for c in candidates)
    hint = _KEEP if candidates else ''
    if candidates and payload.get('can_delete') is True:
        hint += _DELETE
    if not has_target:
        hint += _SKIP
    return hint + _CANCEL
