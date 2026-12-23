"""模型调用与只读目录共用的协议，不接受项目或全局覆盖。"""
import json

CONNECTION_TEST = 'Hello, this is a test.'
NAME_MARKERS = '\n人名标记必须逐字保留，允许调整语序，不得增删、翻译或写入术语表：\n'


def translation_tools() -> list:
    """批翻译的 submit_translations 工具 schema（按 id 对齐提交全部译文）

    schema 必须对所有调用字节一致：OpenAI/DeepSeek 的 prompt 缓存按
    token 0 起严格前缀匹配且 tools 段计入前缀（通常还在 messages 之前
    渲染）——此前把批次大小 n 插进 description/minItems/maxItems，
    整批与重试子批的 schema 不同，从 token 0 就断掉全部缓存前缀。
    条数要求由 user prompt 文本承载（build_batch_user_prompt 的
    "共 n 条"），解析层按 id 对齐、容忍部分覆盖，不依赖 schema 强约束。
    """
    tools = [{
        "type": "function",
        "function": {
            "name": "submit_translations",
            "description": "按 id 提交本批全部译文，以及原文中新出现的游戏专有名词术语",
            "parameters": {
                "type": "object",
                "properties": {
                    "translations": {
                        "type": "array",
                        "description": "本批全部译文，每条用 id 对应输入条目的 text 译文",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "integer", "description": "输入条目的 id"},
                                "translation": {"type": "string", "description": "该条 text 的译文"},
                            },
                            "required": ["id", "translation"],
                        },
                    },
                    "terms": {
                        "type": "array",
                        "description": "原文中新出现且术语表中没有的游戏专有名词，没有则为空数组",
                        "items": {
                            "type": "object",
                            "properties": {
                                "en_term": {"type": "string"},
                                "cn_term": {"type": "string"},
                            },
                            "required": ["en_term", "cn_term"],
                        },
                    },
                },
                "required": ["translations"],
            },
        },
    }]
    from prompts import omit_extraction
    if omit_extraction():
        fn = tools[0]['function']
        fn['description'] = '按 id 提交本批全部译文'
        del fn['parameters']['properties']['terms']
    return tools


# agentic 精审工具 schema
SCREENER_TOOLS = [
    {"type": "function", "function": {
        "name": "read_code",
        "description": "读取游戏源码文件的一段（按行区间，带行号返回）。用于查看字符串候选周边的完整上下文（函数定义、数据结构、屏幕布局等）。",
        "parameters": {"type": "object", "properties": {
            "file": {"type": "string", "description": "相对游戏 game/ 目录的文件路径，如 definitions/phone.rpy"},
            "start_line": {"type": "integer", "description": "起始行（1-based）"},
            "end_line": {"type": "integer", "description": "结束行（含），单次最多 200 行"}},
         "required": ["file", "start_line", "end_line"]}}},
    {"type": "function", "function": {
        "name": "search_code",
        "description": "在游戏全部源码中做子串搜索，返回匹配行及前后各 2 行上下文（文件:行号:内容）。用于查清一个字符串在哪里被使用、是否会被显示给玩家。注意：是纯子串匹配（短词会命中更长的字符串），结果超过 20 处时会显示总数并截断，此时应用更长或带引号的 query 重搜。",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "搜索子串（建议用候选的完整原文，短词容易误命中）"}},
         "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "trace_symbol",
        "description": "追踪一个符号（变量/screen/函数名）的定义点与全部引用点，每个引用点带用途分类（display=显示/nondisplay=逻辑/容器传递/函数参数等）。用于回答『这个字符串经过变量传递最终流向了哪里』——比反复 search_code 拼数据流更直接。",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string", "description": "符号名（标识符），如 mood_text、stats_screen"}},
         "required": ["name"]}}},
    {"type": "function", "function": {
        "name": "submit_verdicts",
        "description": "提交本批候选字符串的最终判定",
        "parameters": {"type": "object", "properties": {
            "verdicts": {"type": "array", "items": {"type": "object", "properties": {
                "id": {"type": "integer"},
                "keep": {"type": "boolean", "description": "true=玩家可见应当翻译，false=噪音不翻译"},
                "reason": {"type": "string", "description": "One sentence in the requested analysis language"},
                "evidence": {"type": "string", "description": "判定依据的代码位置（file:line，可空格分隔多个），必须来自工具实际查到的代码"},
                "apply": {"type": "string", "enum": ["table", "wrap"], "description": "可选。仅当你有明确证据表明该字符串会被拼接/格式化进更大文本（翻译表整串匹配会失效）时填 wrap；其余情况不要填"}},
             "required": ["id", "keep", "reason", "evidence"]}}},
         "required": ["verdicts"]}}},
]


def protected_entries():
    def schema(tools):
        return json.dumps(tools, ensure_ascii=False, indent=2)

    return {
        'protected.translation': ('批翻译提交工具', '批量对话与界面翻译按 ID 回填，术语字段随提取设置变化。', schema(translation_tools())),
        'protected.screener': ('精审工具', '内嵌预筛精审读取代码、查询上下文并提交判决。', schema(SCREENER_TOOLS)),
        'protected.markers': ('人名标记保护', '翻译含人名标记的条目时附加，保护回填位置。', NAME_MARKERS),
        'protected.connection': ('连接测试', '仅在测试模型连接时使用。', CONNECTION_TEST),
    }
