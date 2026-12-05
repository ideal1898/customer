"""企业微信审批状态回调：URL 验证 + 消息解密。

企微回调是 AES-256-CBC 加密的 XML，用 EncodingAESKey（43 字符 base64）作密钥，
签名 = SHA1(sort(token, timestamp, nonce, encrypt))。服务器已装 cryptography，
无需新增依赖。
"""

import base64
import hashlib
import re
import struct
import xml.etree.ElementTree as ET

from app.core.config import settings


class CallbackError(Exception):
    pass


def _aes_key() -> bytes:
    key = (settings.WECOM_APPROVAL_AES_KEY or "").strip()
    if len(key) != 43:
        raise CallbackError("回调 EncodingAESKey 未配置或长度不为43")
    return base64.b64decode(key + "=")


def verify_signature(msg_signature: str, timestamp: str, nonce: str, encrypt: str) -> bool:
    token = settings.WECOM_APPROVAL_TOKEN or ""
    if not token:
        raise CallbackError("回调 Token 未配置")
    parts = sorted([token, timestamp or "", nonce or "", encrypt or ""])
    digest = hashlib.sha1("".join(parts).encode("utf-8")).hexdigest()
    import hmac
    return hmac.compare_digest(digest, msg_signature or "")


def _decrypt(encrypt: str) -> str:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    aes_key = _aes_key()
    iv = aes_key[:16]
    try:
        cipher = Cipher(algorithms.AES(aes_key), modes.CBC(iv))
        decryptor = cipher.decryptor()
        data = decryptor.update(base64.b64decode(encrypt)) + decryptor.finalize()
    except Exception as exc:
        raise CallbackError(f"回调解密失败: {exc}") from exc
    pad = data[-1]
    if pad < 1 or pad > 32:
        raise CallbackError("回调解密 padding 非法")
    data = data[:-pad]
    # 前 16 字节随机 + 4 字节消息长度(网络序) + 消息体 + corpid
    if len(data) < 20:
        raise CallbackError("回调解密结果过短")
    msg_len = struct.unpack(">I", data[16:20])[0]
    xml = data[20:20 + msg_len].decode("utf-8")
    from_corpid = data[20 + msg_len:].decode("utf-8", "ignore")
    expected = settings.WECOM_CORP_ID or ""
    if expected and from_corpid and from_corpid != expected:
        raise CallbackError("回调 corpid 不匹配")
    return xml


def decrypt_verbose(msg_signature: str, timestamp: str, nonce: str, body: bytes) -> dict:
    """解析加密 XML，验签 + 解密，返回明文 XML 解析后的 dict。"""
    text = body.decode("utf-8", "ignore")
    m = re.search(r"<Encrypt><!\[CDATA\[(.*?)\]\]></Encrypt>", text, re.S)
    if not m:
        m = re.search(r"<Encrypt>(.*?)</Encrypt>", text, re.S)
    if not m:
        raise CallbackError("回调体缺少 Encrypt 节点")
    encrypt = m.group(1).strip()
    if not verify_signature(msg_signature, timestamp, nonce, encrypt):
        raise CallbackError("回调签名校验失败")
    xml = _decrypt(encrypt)
    root = ET.fromstring(xml)
    result = {child.tag: (child.text or "") for child in root}
    # 企微把 SpNo / SpNoStr / SpStatus / TemplateId 等放在 <ApprovalInfo> 子节点里，
    # 必须展开到顶层，否则回调路由取不到 sp_no / sp_status。
    info = root.find("ApprovalInfo")
    if info is not None:
        for child in info:
            result[child.tag] = (child.text or "")
    return result


def verify_url_echo(msg_signature: str, timestamp: str, nonce: str, echostr: str) -> str:
    """企微配置回调 URL 时的 GET 验证：解密 query 里的 echostr 并原样返回明文。"""
    encrypt = (echostr or "").strip()
    if not encrypt:
        raise CallbackError("URL 验证缺少 echostr")
    if not verify_signature(msg_signature, timestamp, nonce, encrypt):
        raise CallbackError("URL 验证签名失败")
    return _decrypt(encrypt)
