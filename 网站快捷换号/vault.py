# -*- coding: utf-8 -*-
"""vault.py — 账号 cookie 快照的加密存储（Windows DPAPI）。

安全规则（对应 AGENTS.md §5）:
  · cookie 明文**永不落盘**、永不进日志/对话/md
  · 只用 Windows DPAPI（当前用户 + 本机）加密；缺少 win32crypt 时**拒绝写入**，
    绝不退化成明文文件
  · 存储目录固定为 `网站快捷换号/accounts/`（已进 .gitignore）

文件格式: `<label>.dpapi` = DPAPI 加密后的 UTF-8 JSON。
"""
import json
import os
import re

try:
    import win32crypt
except ImportError:  # 允许 import（测试可跑），但拒绝任何写/读操作
    win32crypt = None

HERE = os.path.dirname(os.path.abspath(__file__))
ACCOUNTS_DIR = os.path.join(HERE, "accounts")

# CRYPTPROTECT_UI_FORBIDDEN：禁止弹窗，避免无人值守时卡住
CRYPT_FLAGS = 0x01
ENTROPY = b"qqbrowser-accswitch-v1"
DESCRIPTION = "qqbrowser-accswitch"


class VaultError(RuntimeError):
    """存储层错误（缺加密能力 / 文件不存在 / 解密失败）。"""


def _require_crypto():
    if win32crypt is None:
        raise VaultError(
            "缺少 win32crypt（pywin32），拒绝以明文保存 cookie。\n"
            "请先安装: python -m pip install pywin32")


def encrypt(obj) -> bytes:
    """对象 → DPAPI 密文（当前用户可解）。"""
    _require_crypto()
    data = json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return win32crypt.CryptProtectData(
        data, DESCRIPTION, ENTROPY, None, None, CRYPT_FLAGS)


def decrypt(blob: bytes):
    """DPAPI 密文 → 对象。"""
    _require_crypto()
    try:
        _desc, data = win32crypt.CryptUnprotectData(
            blob, ENTROPY, None, None, CRYPT_FLAGS)
    except Exception as e:
        raise VaultError(
            f"解密失败（该文件可能由其他用户/其他机器加密）: {e}") from e
    return json.loads(data.decode("utf-8"))


def safe_label(label: str) -> str:
    """把 label 变成安全文件名（禁路径穿越、禁保留字符）。"""
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", (label or "").strip())
    if not cleaned or cleaned in (".", ".."):
        raise VaultError("label 不能为空")
    return cleaned[:80]


def path_for(label: str) -> str:
    return os.path.join(ACCOUNTS_DIR, safe_label(label) + ".dpapi")


def save(label: str, payload: dict) -> str:
    os.makedirs(ACCOUNTS_DIR, exist_ok=True)
    path = path_for(label)
    with open(path, "wb") as f:
        f.write(encrypt(payload))
    return path


def load(label: str) -> dict:
    path = path_for(label)
    if not os.path.exists(path):
        raise VaultError(f"没有这个账号快照: {label}")
    with open(path, "rb") as f:
        return decrypt(f.read())


def exists(label: str) -> bool:
    try:
        return os.path.exists(path_for(label))
    except VaultError:
        return False


def remove(label: str) -> bool:
    path = path_for(label)
    if not os.path.exists(path):
        return False
    os.remove(path)
    return True


def list_labels() -> list:
    if not os.path.isdir(ACCOUNTS_DIR):
        return []
    return sorted(f[:-6] for f in os.listdir(ACCOUNTS_DIR)
                  if f.endswith(".dpapi"))
