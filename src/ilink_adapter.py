"""
iLink 微信对话开放平台 适配器
基于实际API文档实现：登录、收消息（长轮询）、发消息
"""

import json
import time
import uuid
from pathlib import Path
from typing import Optional
import requests

from src.config import DATA_DIR


class iLinkAdapter:
    """
    iLink微信开放平台适配器
    处理微信消息的接收和发送
    """

    # API 路径
    API_QRCODE = "/ilink/bot/get_bot_qrcode"
    API_QR_STATUS = "/ilink/bot/get_qrcode_status"
    API_GET_UPDATES = "/ilink/bot/getupdates"  # 注意：文档中是getupdates（无下划线）
    API_SEND_MESSAGE = "/ilink/bot/sendmessage"

    def __init__(self, base_url: str = None, token: str = None):
        self.base_url = (base_url or "").rstrip("/")
        self.token = token or ""
        self.user_id = ""       # 登录用户的微信ID
        self.ilink_bot_id = ""
        self.get_updates_buf = ""  # 消息同步游标（存文件持久化）
        self.logged_in = False

        # 账号存储路径
        self.accounts_dir = DATA_DIR / "accounts"
        self.accounts_dir.mkdir(parents=True, exist_ok=True)

    def is_configured(self) -> bool:
        return bool(self.token) and bool(self.base_url)

    # ========== 登录流程 ==========

    def fetch_qrcode(self, bot_type: str = "3") -> Optional[dict]:
        """获取登录二维码"""
        url = f"{self.base_url}{self.API_QRCODE}?bot_type={bot_type}"
        try:
            resp = requests.get(url, timeout=15)
            data = resp.json()
            if data.get("qrcode"):
                return data  # { qrcode, qrcode_img_content }
            print(f"[iLink] 获取二维码失败: {data}")
            return None
        except Exception as e:
            print(f"[iLink] 二维码请求异常: {e}")
            return None

    def poll_qr_status(self, qrcode: str, timeout_sec: int = 120) -> Optional[dict]:
        """
        轮询扫码状态
        status: wait | scaned | expired | confirmed
        超时返回 None
        """
        url = f"{self.base_url}{self.API_QR_STATUS}?qrcode={qrcode}"
        start = time.time()

        while time.time() - start < timeout_sec:
            try:
                resp = requests.get(url, timeout=15)
                data = resp.json()
                status = data.get("status", "wait")

                if status == "confirmed":
                    self.token = data.get("bot_token", "")
                    self.ilink_bot_id = data.get("ilink_bot_id", "")
                    self.user_id = data.get("ilink_user_id", "")
                    self.logged_in = True
                    print(f"[iLink] ✓ 登录成功！bot_id: {self.ilink_bot_id}")
                    return data

                elif status == "expired":
                    print("[iLink] 二维码已过期")
                    return None

                # wait / scaned → 继续等，每秒查一次
                time.sleep(1)

            except Exception as e:
                print(f"[iLink] 轮询异常: {e}")
                time.sleep(2)

        print("[iLink] 扫码超时")
        return None

    def save_account(self, account_id: str):
        """保存登录信息到本地"""
        if not self.logged_in:
            return

        account = {
            "account_id": account_id,
            "token": self.token,
            "base_url": self.base_url,
            "user_id": self.user_id,
            "ilink_bot_id": self.ilink_bot_id,
            "get_updates_buf": self.get_updates_buf,
            "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }

        path = self.accounts_dir / f"{account_id}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(account, f, ensure_ascii=False, indent=2)
        print(f"[iLink] 账号已保存: {path}")

    def load_account(self, account_id: str) -> bool:
        """加载已保存的账号"""
        path = self.accounts_dir / f"{account_id}.json"
        if not path.exists():
            return False

        with open(path, "r", encoding="utf-8") as f:
            account = json.load(f)

        self.token = account.get("token", "")
        self.base_url = account.get("base_url", self.base_url)
        self.user_id = account.get("user_id", "")
        self.ilink_bot_id = account.get("ilink_bot_id", "")
        self.get_updates_buf = account.get("get_updates_buf", "")
        self.logged_in = bool(self.token)

        return self.logged_in

    def login(self, account_id: str = "default") -> bool:
        """
        完整登录流程
        1. 先试试加载已有账号
        2. 没有就扫码登录
        """
        if self.load_account(account_id):
            print(f"[iLink] 已加载账号: {account_id}")
            return True

        print("[iLink] 需要扫码登录...")

        # 获取二维码
        qr_data = self.fetch_qrcode()
        if not qr_data:
            print("[iLink] 获取二维码失败，请检查 base_url 是否正确")
            return False

        print(f"[iLink] 请用微信扫码登录")
        print(f"[iLink] 二维码图片URL: {qr_data.get('qrcode_img_content', '无图片链接')}")
        print(f"[iLink] 扫码后等待确认...")

        # 轮询扫码结果
        result = self.poll_qr_status(qr_data["qrcode"])
        if result and self.logged_in:
            self.save_account(account_id)
            return True

        return False

    # ========== 消息收发 ==========

    def get_updates(self, timeout_ms: int = 30000) -> dict:
        """
        长轮询收消息
        35秒超时，有新消息立即返回
        返回: {"ret": 0, "msgs": [...], "get_updates_buf": "新游标"}
        msgs格式: [{"from_user_id": "...", "content": "...", "context_token": "...", ...}]
        """
        if not self.is_configured():
            return {"ret": -1, "msgs": [], "get_updates_buf": self.get_updates_buf}

        url = f"{self.base_url}{self.API_GET_UPDATES}"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.token}",
            "AuthorizationType": "ilink_bot_token",
        }
        body = {
            "get_updates_buf": self.get_updates_buf,
            "base_info": {"channel_version": "cyberboss-weixin/2.0"},
        }

        try:
            resp = requests.post(
                url,
                headers=headers,
                json=body,
                timeout=10,
            )
            data = resp.json()

            # 调试：看看第一条消息的结构
            if data.get("msgs"):
                print(f"[iLink] 消息原始内容: {str(data['msgs'][0])[:300]}")

            # 有 msgs 字段就算成功（这个接口不一定返回 ret）
            if "msgs" in data or data.get("ret") == 0:
                if "get_updates_buf" in data:
                    self.get_updates_buf = data["get_updates_buf"]
                return data

            print(f"[iLink] get_updates 返回异常: {data}")
            return {"ret": -1, "msgs": [], "get_updates_buf": self.get_updates_buf}

        except requests.Timeout:
            # 长轮询超时是正常的，说明35秒内没消息
            return {"ret": 0, "msgs": [], "get_updates_buf": self.get_updates_buf}

        except Exception as e:
            print(f"[iLink] get_updates 异常: {e}")
            return {"ret": -1, "msgs": [], "get_updates_buf": self.get_updates_buf}

    def send_text(self, to_user_id: str, text: str, context_token: str) -> bool:
        """
        发送文本消息，如果消息过长则自动分段
        """
        # 分段发送：每段不超过30字
        segments = self._split_message(text, max_len=30)
        all_ok = True
        for seg in segments:
            ok = self._send_single(to_user_id, seg, context_token)
            if not ok:
                all_ok = False
        return all_ok

    def _split_message(self, text: str, max_len: int = 300) -> list:
        """把长消息按句号分段"""
        if len(text) <= max_len:
            return [text]

        segments = []
        # 先按句子拆分
        import re
        sentences = re.split(r'(?<=[。！？\n])', text)
        current = ""

        for s in sentences:
            s = s.strip()
            if not s:
                continue
            if len(current) + len(s) > max_len:
                if current:
                    segments.append(current.strip())
                current = s
            else:
                current += s

        if current:
            segments.append(current.strip())

        # 如果还没分好（比如一个超长句没有标点），硬切
        final_segments = []
        for seg in segments:
            if len(seg) <= max_len:
                final_segments.append(seg)
            else:
                # 硬切
                for i in range(0, len(seg), max_len):
                    final_segments.append(seg[i:i+max_len])

        return final_segments

    def _send_single(self, to_user_id: str, text: str, context_token: str) -> bool:
        if not self.is_configured():
            print(f"[iLink] 未配置，无法发送: {text}")
            return False

        url = f"{self.base_url}{self.API_SEND_MESSAGE}"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.token}",
            "AuthorizationType": "ilink_bot_token",
        }
        body = {
            "msg": {
                "to_user_id": to_user_id,
                "context_token": context_token,
                "client_id": f"cb-{uuid.uuid4().hex}",
                "message_type": 2,
                "item_list": [{
                    "type": 1,
                    "text_item": {"text": text}
                }],
            },
            "base_info": {"channel_version": "cyberboss-weixin/2.0"},
        }

        try:
            resp = requests.post(url, headers=headers, json=body, timeout=15)
            data = resp.json()
            if data.get("ret") == 0:
                return True

            print(f"[iLink] 发送失败: {data}")
            return False

        except Exception as e:
            print(f"[iLink] 发送异常: {e}")
            return False

    def parse_message(self, msg: dict) -> Optional[dict]:
        """
        解析iLink消息为统一格式
        返回: {"user_id": "...", "content": "...", "context_token": "..."}
        """
        try:
            user_id = msg.get("from_user_id", "")
            context_token = msg.get("context_token", "")

            # 从 item_list 中提取文本内容
            content = ""
            item_list = msg.get("item_list", [])
            for item in item_list:
                if item.get("type") == 1:  # 文本
                    text_item = item.get("text_item", {})
                    content = text_item.get("text", "")
                    break

            if user_id and content:
                return {
                    "user_id": str(user_id),
                    "content": str(content).strip(),
                    "context_token": str(context_token),
                }
        except Exception:
            pass
        return None

    def run_main_loop(self, message_handler):
        """
        主循环：收消息 → 处理 → 回复
        message_handler 是一个函数: handler(user_id, content) -> str
        启动后无限循环，Ctrl+C停止
        """
        if not self.is_configured():
            print("[iLink] 未配置token，无法启动主循环")
            return

        print("[iLink] 开始监听微信消息... (Ctrl+C 停止)")
        self.persist_updates_buf()

        while True:
            try:
                data = self.get_updates()
                msgs = data.get("msgs", [])

                # 每次收到消息后保存游标
                self.persist_updates_buf()

                for msg in msgs:
                    parsed = self.parse_message(msg)
                    if not parsed:
                        continue

                    user_id = parsed["user_id"]
                    content = parsed["content"]
                    context_token = parsed["context_token"]

                    print(f"\n[微信消息] {user_id}: {content}")

                    # AI处理
                    reply = message_handler(user_id, content)

                    # 发回复
                    if reply:
                        success = self.send_text(user_id, reply, context_token)
                        print(f"[回复] {'✓' if success else '✗'} {reply}")

                # 没消息就等0.5秒再轮询（防止死循环占满CPU）
                if not msgs:
                    time.sleep(0.5)

            except KeyboardInterrupt:
                print("\n[iLink] 停止监听")
                break
            except Exception as e:
                print(f"[iLink] 主循环异常: {e}")
                time.sleep(3)

    def persist_updates_buf(self):
        """把消息游标持久化到账号文件，防止重启丢消息"""
        if not self.get_updates_buf:
            return
        for acct_file in self.accounts_dir.glob("*.json"):
            if not self.get_updates_buf:
                continue
            try:
                data = json.loads(acct_file.read_text(encoding="utf-8"))
                data["get_updates_buf"] = self.get_updates_buf
                acct_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass
            break  # 只更新第一个账号文件
