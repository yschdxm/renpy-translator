"""本机配额管理。路由包含 /quota 前缀，不加入 MCP 的 OpenAPI 镜像。"""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..access import require_local
from ..deps import get_state
from ..state import AppState


def _no_store(response: Response) -> None:
    response.headers['Cache-Control'] = 'no-store'


router = APIRouter(prefix='/quota', include_in_schema=False,
                   dependencies=[Depends(require_local), Depends(_no_store)])

Amount = Annotated[str, Field(pattern=r'^[0-9]{1,18}(\.[0-9]{1,18})?$')]
Currency = Annotated[str, Field(pattern='^[A-Z]{3}$')]
Name = Annotated[str, Field(min_length=1, max_length=256)]
Version = Annotated[int, Field(ge=0, le=2**53 - 1)]


class _Input(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, str_strip_whitespace=True)


class _Rates(_Input):
    concurrency: int = Field(ge=0, le=512)
    rpm: int = Field(ge=0, le=1_000_000)
    tpm: int = Field(ge=0, le=10**12)


class Limit(_Rates):
    scope: Literal['group', 'model']
    key: Name
    # 用户核实的供应商硬上限（含消息、工具、缓存），不能从启发式分批窗口推导。
    input_cap: int | None = Field(default=None, gt=0, le=100_000_000)


class Budget(_Input):
    scope: Literal['global', 'group', 'project', 'job']
    key: str = Field(max_length=256)
    currency: Currency
    period: Literal['day', 'month', 'all']
    utc_offset: int = Field(ge=-720, le=840, multiple_of=15)
    mode: Literal['strict', 'warn']
    limit: Amount


class Policies(_Rates):
    version: Version
    concurrency: int = Field(ge=1, le=512)
    groups: dict[Name, Name] = Field(max_length=1024)
    limits: list[Limit] = Field(max_length=256)
    budgets: list[Budget] = Field(max_length=256)

    @model_validator(mode='after')
    def distinct(self):
        if any((b.scope == 'global') != (b.key == '') for b in self.budgets):
            raise ValueError('只有全局预算的范围标识应为空')
        if any(lim.scope != 'model' and lim.input_cap is not None for lim in self.limits):
            raise ValueError('仅模型可设置计费输入上界')
        if (len({(lim.scope, lim.key) for lim in self.limits}) != len(self.limits)
                or len({(b.scope, b.key, b.currency, b.period) for b in self.budgets}) != len(self.budgets)):
            raise ValueError('不能重复设置同一范围的限额或周期预算')
        return self


class Reconciliation(_Input):
    version: Version
    idempotency_key: Name
    evidence: str = Field(min_length=1, max_length=1024)
    actual: Amount
    currency: Currency


@router.get('/policies')
async def policies(state: AppState = Depends(get_state)) -> dict:
    return await state.run_sync(state.quota.policies)


@router.put('/policies')
async def put_policies(data: Policies, state: AppState = Depends(get_state)) -> dict:
    return await state.run_sync(state.quota.save_policies, data.model_dump())


@router.get('/ledger')
async def ledger(page: int = Query(1, ge=1, le=10**9), size: int = Query(20, ge=1, le=200),
                 status: Literal['', 'reserved', 'sending', 'pending', 'settled', 'released'] = '',
                 project_id: str = Query('', max_length=256), state: AppState = Depends(get_state)) -> dict:
    return await state.run_sync(state.quota.ledger, page, size, status, project_id)


@router.post('/ledger/{send_id}/reconcile')
async def reconcile(send_id: str, data: Reconciliation, state: AppState = Depends(get_state)) -> dict:
    return await state.run_sync(state.quota.reconcile, send_id, **data.model_dump())
