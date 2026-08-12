"""双模型路由决策

路由策略：
1. 领域关键词独立命中 → RAG 知识库（制度咨询类问题）
2. 通用关键词 + 至少一个领域关键词同时命中 → RAG（如"怎么报销"）
3. 仅通用关键词命中（无领域词） → CLOUD 云端大模型（如"怎么学Python"）
4. 所有关键词都不命中 → CLOUD 云端大模型

关键词覆盖人事、薪酬、财务、行政四大领域，与 rag_kb/documents/ 内容一致。
"""
from dataclasses import dataclass
from enum import Enum
from typing import Any, FrozenSet

from loguru import logger


class RouteTarget(str, Enum):
    CLOUD = "cloud"
    RAG = "rag"


@dataclass
class RouteDecision:
    target: RouteTarget
    reason: str
    matched_keyword: str = ""
    matched_domain: str = ""


# ── 通用问答关键词（必须搭配领域词才路由到 RAG） ─────────────────
_GENERAL_KW = frozenset([
    "为什么", "怎么", "如何", "怎样", "什么是", "是什么", "是多少",
    "解释", "说明", "解释一下", "介绍一下", "有哪些",
    "建议", "推荐", "规定", "政策", "办法", "标准",
])

# ── 人事制度领域关键词 ─────────────────────────────────────
_HR_KW = frozenset([
    # 考勤
    "年假", "病假", "婚假", "产假", "陪产假", "丧假", "请假", "休假", "调休",
    "加班", "打卡", "考勤", "迟到", "旷工", "补卡", "工时", "午休",
    # 晋升考核
    "晋升", "考核", "绩效", "转正", "试用期", "述职", "答辩",
    # 离职入职
    "辞职", "离职", "辞退", "解雇", "交接", "补偿金", "入职", "报到",
    "劳动合同", "合同续签", "合同变更", "合同解除",
    # 薪酬相关但属于人事范畴
    "工龄", "职级", "组织架构",
    # 福利
    "福利", "体检", "商业保险", "补充医疗", "意外险",
    "哺乳假", "哺乳时间", "育儿假", "护理假",
    "团建", "节日福利", "生日福利", "婚育", "贺礼",
    "工伤",
    # 纪律行为
    "处分", "警告", "记过", "行为规范", "信息安全", "保密",
    # 竞业
    "竞业限制", "保密协议",
])

# ── 薪酬制度领域关键词 ─────────────────────────────────────
_SALARY_KW = frozenset([
    # 薪酬结构
    "工资", "薪资", "薪酬", "薪水", "月薪", "年薪",
    "基本工资", "岗位津贴", "绩效工资", "餐补", "交通补贴",
    "通讯补贴", "住房补贴", "高温补贴",
    # 奖金
    "奖金", "年终奖", "项目奖", "推荐奖", "全勤奖",
    # 社保
    "社保", "公积金", "五险一金", "五险", "一金",
    "个税", "个人所得税", "专项扣除", "专项附加扣除",
    # 发放查询
    "发薪", "工资条", "发工资", "收入证明", "薪资证明", "在职证明",
    "调薪", "涨薪", "普调", "薪酬调整",
    # 特殊情况
    "实习生", "实习", "离职结算", "经济补偿",
    # 保密
    "薪酬保密",
])

# ── 财务制度领域关键词 ─────────────────────────────────────
_FINANCE_KW = frozenset([
    # 报销
    "报销", "发票", "票据", "凭证", "报账",
    "电子发票", "增值税", "税号",
    # 差旅
    "差旅费", "住宿费", "招待费", "交通费", "餐饮费",
    "出差补助", "差旅补贴", "出差",
    # 国际
    "国际差旅", "签证", "境外", "出国",
    # 借款付款
    "借款", "备用金", "差旅借款", "项目借款",
    "对公付款", "对公转账", "付款申请",
    # 预算
    "预算", "预算科目", "预算执行", "预算超支",
    # 审批
    "审批", "财务审核", "出纳",
    # 软件采购
    "软件订阅", "SaaS", "云服务",
    # 办公
    "办公用品采购",
])

# ── 行政制度领域关键词 ─────────────────────────────────────
_ADMIN_KW = frozenset([
    # 会议室
    "会议室", "预约",
    # 公告
    "公告", "通知",
    # 工卡访客
    "访客", "门禁", "工卡", "前台",
    # 安全
    "消防安全", "消防演练", "保洁", "绿植",
    "灭火器", "安全出口", "消防",
    # 茶水间
    "饮水机", "茶水间", "卫生间", "吸烟",
    # 快递
    "快递", "收发", "寄件", "顺丰",
    # 车辆
    "车辆", "用车", "加油", "停车", "停车位", "私车公用",
    # 设备IT
    "办公设备", "电脑", "显示器", "打印机", "墨盒",
    "网络", "VPN", "WiFi", "WIFI", "密码", "账号",
    "报修", "IT", "IT运维", "杀毒软件",
    # 资产
    "资产", "固定资产", "盘点", "采购申请",
    # 印章证照
    "印章", "公章", "证照", "用印",
    # 工装着装
    "工装", "制服", "着装", "名片",
    # 应急
    "停电", "火灾", "应急预案",
    # 通勤
    "通勤", "班车",
    # 卫生
    "清洁", "废纸", "耗材", "硒鼓",
])

# 所有领域关键词的并集
_ALL_DOMAIN_KW: FrozenSet[str] = _HR_KW | _SALARY_KW | _FINANCE_KW | _ADMIN_KW


def _match_keywords(message: str, keywords: FrozenSet[str]) -> list[str]:
    """返回 message 中命中的关键词列表（按长度降序，长词优先）"""
    hits = [kw for kw in keywords if kw in message]
    hits.sort(key=len, reverse=True)
    return hits


def route_by_keywords(message: str) -> tuple[str | None, str | None, str | None]:
    """执行路由判定，返回 (命中词, 命中的领域, 额外详情)

    策略：
    1. 如果命中领域关键词 → 直接判定为 RAG
    2. 如果仅命中通用关键词且命中领域关键词 → RAG
    3. 如果仅命中通用关键词无领域词 → CLOUD
    4. 都不命中 → CLOUD
    """
    # 检测领域关键词
    for domain_name, domain_kws in [
        ("人事制度", _HR_KW),
        ("薪酬管理", _SALARY_KW),
        ("财务报销", _FINANCE_KW),
        ("行政管理", _ADMIN_KW),
    ]:
        domain_hits = _match_keywords(message, domain_kws)
        if domain_hits:
            best = domain_hits[0]
            return best, domain_name, None

    # 无精确领域词 → 检测通用关键词
    general_hits = _match_keywords(message, _GENERAL_KW)
    if general_hits:
        logger.debug("仅命中通用关键词「{}」，路由到云端模型", general_hits[0])
        return None, None, f"通用词「{general_hits[0]}」但无领域词交集"

    return None, None, None


async def route(message: str) -> RouteDecision:
    """执行路由判定"""
    matched, domain, extra = route_by_keywords(message)
    if matched and domain:
        return RouteDecision(
            target=RouteTarget.RAG,
            reason=f"命中「{matched}」→ {domain}（RAG知识库）",
            matched_keyword=matched,
            matched_domain=domain,
        )
    reason = extra or "开放问答 → 云端大模型"
    return RouteDecision(target=RouteTarget.CLOUD, reason=reason)


async def resolve_target(force_model: str, message: str) -> RouteDecision:
    """统一入口：手动指定与自动路由的分流"""
    if force_model == "auto":
        return await route(message)
    target = RouteTarget(force_model)
    return RouteDecision(target=target, reason=f"用户手动指定: {force_model}", matched_keyword="")
