"""本机设置中的统计与定价，不镜像到 MCP。"""
import re
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..deps import get_state
from ..errors import ApiError
from ..local_access import local_only
from ..state import AppState


def _no_store(response: Response):
    response.headers['Cache-Control'] = 'no-store'


router = APIRouter(dependencies=[Depends(local_only), Depends(_no_store)])


class Rates(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    input: str | None = None
    output: str | None = None
    cache_read: str | None = None
    cache_write: str | None = None

    @field_validator('input', 'output', 'cache_read', 'cache_write')
    @classmethod
    def rate(cls, value: str | None) -> str | None:
        if not value:
            return None
        if not re.fullmatch(r'[0-9]{1,12}(?:\.[0-9]{1,12})?', value):
            raise ValueError('请填写非负十进制单价，整数和小数各最多 12 位')
        return value


class Period(Rates):
    start: str = Field(pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')
    end: str = Field(pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')


class Price(Rates):
    config: str = Field(min_length=1)
    model: str = Field(min_length=1)
    currency: str = Field(pattern='^[A-Z]{3}$')
    version: int = Field(strict=True, ge=0)
    effective_at: str | None = None
    scope: int | None = Field(default=None, strict=True, ge=0)
    overwrite_history: bool = Field(default=False, strict=True)

    periods: list[Period] = Field(default_factory=list, max_length=24)
    utc_offset: int | None = Field(default=None, strict=True, ge=-720, le=840, multiple_of=15)

    @model_validator(mode='after')
    def disjoint_periods(self):
        ranges = []
        for period in self.periods:
            start, end = period.start, period.end
            if start == end:
                raise ValueError('时段起止时间不能相同')
            if start < end:
                ranges.append((start, end))
            else:
                ranges.extend([(start, '24:00'), ('00:00', end)])
        ranges.sort()
        if any(prev[1] > curr[0] for prev, curr in zip(ranges, ranges[1:])):
            raise ValueError('计价时段不能重叠')
        return self


@router.get('/prices')
async def prices(state: AppState = Depends(get_state)) -> dict:
    def read_prices():
        configs = state.config_manager.load_all_configs()
        return state.app_db.usage_prices([(cfg.name, cfg.model.strip()) for cfg in configs])

    return {'items': await state.config_call(read_prices)}


@router.put('/prices')
async def set_price(price: Price, state: AppState = Depends(get_state)) -> dict:
    def save_checked():
        cfg = state.config_manager.get_config_by_name(price.config)
        if not cfg or cfg.model.strip() != price.model:
            raise ApiError(409, 'USAGE_MODEL_CHANGED', '模型配置已变更，请刷新后重新设置价格')
        return state.app_db.save_usage_price(price.model_dump())

    saved = await state.config_call(save_checked)
    if saved is None:
        raise ApiError(409, 'USAGE_PRICE_CONFLICT', '价格已变更，请刷新后重新设置')
    return saved


class UsageQuery(BaseModel):
    start: str = ''
    end: str = ''
    provider: str = ''
    model: str = ''
    project: str = ''
    config: str = ''
    task: str = ''
    status: str = Field(default='', pattern='^(success|error|[1-5][0-9]{2})?$')
    group: Literal['provider', 'model', 'project'] = 'provider'
    bucket: Literal['hour', 'day', 'month', 'year'] = 'day'
    hour: str = ''
    page: int = Field(default=1, ge=1)
    size: int = Field(default=20, ge=1, le=200)
    sort: Literal['time', 'cost', 'input', 'output', 'duration_ms'] = 'time'
    order: Literal['asc', 'desc'] = 'desc'

    @field_validator('group', 'bucket', 'page', 'size', 'sort', 'order', mode='before')
    @classmethod
    def optional(cls, value, info):
        return cls.model_fields[info.field_name].default if value == '' else value

    @field_validator('start', 'end')
    @classmethod
    def local_date(cls, value: str) -> str:
        if value and date.fromisoformat(value).isoformat() != value:
            raise ValueError('日期格式应为 YYYY-MM-DD')
        return value

    @field_validator('hour')
    @classmethod
    def local_hour(cls, value: str) -> str:
        if not value:
            return ''
        if not re.fullmatch(r'(?:[01]?[0-9]|2[0-3])(?::00)?', value):
            raise ValueError('小时范围为 0 至 23')
        return value.split(':')[0].zfill(2)


@router.get('/report')
async def usage_report(query: Annotated[UsageQuery, Query()], state: AppState = Depends(get_state)) -> dict:
    if query.start and query.end and query.start > query.end:
        raise ApiError(400, 'USAGE_DATE_RANGE', '开始日期不能晚于结束日期')
    result = await state.run_sync(state.app_db.usage_report, **query.model_dump())
    return dict(result, warning=state.api_log_error)
