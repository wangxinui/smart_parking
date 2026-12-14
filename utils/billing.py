"""停车计费纯函数。

计费规则（可配置，规则值来自数据库 BillingRule）：
- 免费时长：停车总时长 <= free_minutes 分钟免费；
- 首小时收费 first_hour_price 元；
- 之后按 subsequent_hour_price 元/小时计费，时长按 round_unit_minutes 分钟向上取整；
- 单日封顶 daily_cap 元；
- 跨天按自然日分别计算，各自然日单独封顶。

rule 字典键：free_minutes / first_hour_minutes / first_hour_price /
subsequent_hour_price / round_unit_minutes / daily_cap
"""
import math
from datetime import timedelta


def split_by_day(entry_time, exit_time):
    """按自然日把 [entry, exit) 切分为多段，返回 [(日期, 分钟数)]。"""
    segments = []
    cur = entry_time
    while cur < exit_time:
        day_end = cur.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        if day_end > exit_time:
            day_end = exit_time
        minutes = round((day_end - cur).total_seconds() / 60.0, 6)
        if minutes > 0:
            segments.append((cur.date(), minutes))
        cur = day_end
    return segments


def day_fee(minutes, rule):
    """计算单个自然日内的费用，返回 (金额, 明细文本)。"""
    if minutes <= 0:
        return 0.0, ''

    first_minutes = rule['first_hour_minutes']
    first_price = rule['first_hour_price']
    subsequent_price = rule['subsequent_hour_price']
    unit = rule['round_unit_minutes']
    daily_cap = rule['daily_cap']

    fee = float(first_price)
    detail = f'{minutes:.0f}分钟: 首小时{first_price:.2f}元'
    if minutes > first_minutes:
        extra = round(minutes - first_minutes, 6)
        units = math.ceil(extra / unit)
        extra_fee = units * (subsequent_price * unit / 60.0)
        fee += extra_fee
        detail += f' + 超出{extra:.0f}分钟({units}个{unit}分钟)×{subsequent_price:.2f}元/时={extra_fee:.2f}元'
    if fee > daily_cap:
        detail += f'，超日封顶按{daily_cap:.2f}元'
        fee = float(daily_cap)
    return round(fee, 2), detail


def calculate_fee(entry_time, exit_time, rule):
    """计算停车费。返回 dict: total_minutes / amount / detail / free。"""
    if exit_time <= entry_time:
        return {'total_minutes': 0.0, 'amount': 0.0, 'detail': '', 'free': True}

    total_seconds = (exit_time - entry_time).total_seconds()
    total_minutes = round(total_seconds / 60.0, 6)
    free_minutes = rule['free_minutes']

    if total_minutes <= free_minutes:
        return {
            'total_minutes': round(total_minutes, 1),
            'amount': 0.0,
            'detail': f'停车{total_minutes:.1f}分钟，未超过免费{free_minutes}分钟，免费',
            'free': True,
        }

    segments = split_by_day(entry_time, exit_time)
    amount = 0.0
    parts = []
    for date, minutes in segments:
        d_fee, d_detail = day_fee(minutes, rule)
        amount += d_fee
        parts.append(f'{date} {d_detail}')

    amount = round(amount, 2)
    detail = f'停车{total_minutes:.1f}分钟；' + '；'.join(parts) + f'；合计{amount:.2f}元'
    return {
        'total_minutes': round(total_minutes, 1),
        'amount': amount,
        'detail': detail,
        'free': False,
    }
