# chain.py  —— 直接覆盖此文件
import os
import re
import json
from decimal import Decimal, getcontext

getcontext().prec = 78  # 大整数/小数精度

# 尝试引入 web3；没有则置为不可用
try:
    from web3 import Web3
    _USE_WEB3 = True
except Exception:
    _USE_WEB3 = False

# ---------- 工具 ----------

def _clean_addr(addr: str) -> str:
    if isinstance(addr, str) and re.fullmatch(r"0x[0-9a-fA-F]{40}", addr or ""):
        return addr
    return ""

_ABI_CACHE = None
def _load_abi():
    """读取并缓存同目录下 StakePass.abi.json"""
    global _ABI_CACHE
    if _ABI_CACHE is None:
        abi_path = os.path.join(os.path.dirname(__file__), "StakePass.abi.json")
        with open(abi_path, "r", encoding="utf-8") as f:
            _ABI_CACHE = json.load(f)
    return _ABI_CACHE

def _get_contract():
    """返回 (w3, contract) 或 (None, None)"""
    if not _USE_WEB3:
        return None, None
    rpc = os.getenv("RPC") or ""
    contract_addr = _clean_addr(os.getenv("CONTRACT", ""))
    if not rpc or not contract_addr:
        return None, None
    w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 30}))
    contract = w3.eth.contract(address=Web3.to_checksum_address(contract_addr), abi=_load_abi())
    return w3, contract

# ---------- 业务函数 ----------

def stake_amount(address: str) -> dict:
    """
    返回当前地址的质押总额（基于 balanceOf(address)）：
    { "raw": "uint256", "unit": "uint256", "formatted": "字符串小数" }
    """
    address = _clean_addr(address)
    if not address:
        return {"raw": "0", "unit": "1", "formatted": "0"}

    w3, c = _get_contract()
    if not c:
        # web3 不可用或环境变量缺失
        return {"raw": "0", "unit": "1", "formatted": "0"}

    a = Web3.to_checksum_address(address)
    amt = int(c.functions.balanceOf(a).call())

    # 读取单位：优先 unit()，其次 UNIT()，最后兜底 1e18
    try:
        unit = int(c.functions.unit().call())
    except Exception:
        try:
            unit = int(c.functions.UNIT().call())
        except Exception:
            unit = 10 ** 18

    formatted = str(Decimal(amt) / Decimal(unit)) if unit else str(amt)
    return {"raw": str(amt), "unit": str(unit), "formatted": formatted}

def isActive(address: str) -> bool:
    """
    是否解锁：balanceOf(address) >= unit
    与合约 StakePassFixed::isActive 等价
    """
    info = stake_amount(address)
    try:
        return int(info["raw"]) >= int(info["unit"])
    except Exception:
        return False
