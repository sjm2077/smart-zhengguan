"""Offline character n-gram nearest-centroid classifier for analysis intent.

Only curated examples train the model. Predictions select a fixed instruction,
never authorize transmission. No student text is retained by the classifier.
"""
from collections import Counter
from math import sqrt
import re

MODEL = 'NGram-Centroid v2'
EXAMPLES = {
    'summary': (
        '报个总数 一共几位 有多少 进度如何 列一张表 比例多高 加起来几人 分布情况 全院概况 人数明细 统计一下 给个总览',
        '统计人数 汇总数据 查询数量 共有多少人 列出课程均分 查看在读人数',
        '展示各专业分布 列出培养进度 计算平均值 查看毕业人数 占比是多少',
        '查询毕业去向 汇总科研成果 统计逾期人数 学分完成情况 概述现状',
    ),
    'compare': (
        '比一比 哪个最高 谁更快 相差多少 多了几人 哪组更低 排一下名 哪边更多 差几个百分点 相比去年 谁领先 差距最大 高于其他组 哪一届更好 排在前面',
        '比较不同年级 对比各专业 分析差异 跨年级对比 比较培养进展',
        '对照各组表现 比较科研与实践 区别在哪里 分析差距 哪些组有差别',
        '分别比较在读与毕业 比较分布 有何不同 横向对比 各组差异',
    ),
    'advice': (
        '怎么做 怎么办 怎么推进 应该先做什么 该找谁 帮我安排 优先处理 跟谁沟通 如何解决 怎么提醒 给个办法 有什么招 先核实啥 应对措施 怎么催办',
        '给出建议 提出三条行动建议 如何改善 下一步安排 提供三条行动建议',
        '制定跟进方案 如何支持 提供具体建议 辅导措施 提出对策 如何改进',
        '给出后续建议 建议行动 制定计划 提出建议 需要核对什么 如何跟进',
    ),
}
INSTRUCTIONS = {
    'summary': '概述各组统计及数据覆盖范围。',
    'compare': '比较各组差异，区分在读与毕业，说明可比性限制。',
    'advice': '依据各组差异提出三条可核对的后续行动，说明数据限制。',
}


def features(text):
    return Counter(word[i:i+n] for word in re.findall(r'[\u4e00-\u9fff]+', text)
                   for n in (2, 3) for i in range(len(word)-n+1))


def unit(vector):
    norm = sqrt(sum(x*x for x in vector.values())) or 1
    return {k: v/norm for k, v in vector.items()}


CENTROIDS = {k: unit(features(' '.join(rows))) for k, rows in EXAMPLES.items()}


def classify(question):
    if re.search(r'建议|对策|跟进方案|怎么办|该准备|如何改善', question):
        return 'advice'
    if re.search(r'(?<!占)比(?!例|较)[^？。，]{1,16}(?:多|少|高|低)|相差|差几|差多少', question):
        return 'compare'
    vector = unit(features(question))
    scores = {k: sum(w * center.get(term, 0) for term, w in vector.items())
              for k, center in CENTROIDS.items()}
    label = max(scores, key=scores.get)
    # Unknown language defaults to descriptive statistics.
    return label if scores[label] else 'summary'


def route(question, eligible, topic=None):
    intent = classify(question)
    # A comparison alone can be calculated locally. Require explicit evidence
    # of a synthesis or planning request before considering external processing.
    text = re.sub(r'\s+', '', question)
    local_only = bool(re.search(r'不(?:要|用|需|必)(?:调用|使用|发给|上)?云|仅校内|只在本地|只(?:需|要)?统计|无需建议|不要建议', text))
    planning = re.search(r'建议|方案|措施|对策|取舍|优先|如何安排|怎么安排|怎么做|怎么办|如何改善|如何改进|如何跟进|如何支持|如何分配|怎么分配|制定|干预|辅导策略|行动计划|下一步安排|怎么催|怎么提醒|应对|工作坊.{0,12}主题', text)
    synthesis = re.search(r'综合研判|分析原因|原因分析|解释差异|可能原因|解读差异|分析差异|分析差距|权衡|交叉分析|可比性', text)
    simple = re.search(r'多少|几人|几位|几个|总数|人数|比率|占比|比例|排名|排序|最高|最低|最多|最少|相差|差几|高出|低于|统计|均分|求和|平均', text)
    complex_task = not local_only and bool(planning or synthesis or
        (intent == 'advice' and not simple and re.search(r'如何|怎么|安排|帮我拟|沟通|核实|跟进|催办', text)))
    if complex_task:
        intent = 'advice' if planning or intent == 'advice' else 'compare'
    elif intent == 'advice':
        intent = 'summary'
    instruction = INSTRUCTIONS[intent]
    workshop = bool(complex_task and topic in ('research','comparison')
                    and re.search(r'[两二2]场(?:科研|学术|实践)?工作坊', text))
    if workshop:
        instruction = ('规划两场工作坊，每场安排不同组别交流。结合校内算出的人均成果、实践时长和科研任务完成率，'
                       '先列具体主题、分享组和受邀组编号，再说明互补理由、活动产出和复核办法。')
    recommend = eligible and complex_task
    reason = ('隐私检查要求留在校内' if not eligible else
              '需综合研判，确认后可请求云端' if recommend else
              '按要求仅在校内处理' if local_only else '校内统计即可完成')
    return {'routingReason': reason, 'model': MODEL, 'intent': intent, 'instruction': instruction,
            'complex': complex_task, 'workshop': workshop,
            'recommendedMode': 'cloud' if recommend else 'local'}


