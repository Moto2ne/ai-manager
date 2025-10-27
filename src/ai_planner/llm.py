"""Utility for interacting with an optional LLM backend."""
from __future__ import annotations

import logging
import os
from typing import Iterable

import google.generativeai as genai
from dotenv import load_dotenv

from . import models

load_dotenv()
logger = logging.getLogger(__name__)


def build_messages_for_model(
    preamble: str,
    turns: Iterable[models.ConversationTurn],
    heuristic_summary: str,
) -> list[dict[str, str]]:
    """Creates an OpenAI-compatible message list."""
    messages: list[dict[str, str]] = [
        {"role": "system", "content": preamble},
        {
            "role": "system",
            "content": "以下は現在の家計状況と提案の下書きです。丁寧に活用してください。\n" + heuristic_summary,
        },
    ]
    for turn in turns:
        messages.append({"role": turn.role, "content": turn.content})
    return messages


class LLMClient:
    """Gemini API クライアントとルールベース fallback を提供"""

    def __init__(self) -> None:
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key:
            genai.configure(api_key=api_key)
            model_name = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-exp")
            self.model = genai.GenerativeModel(model_name)
            self.enabled = True
            logger.info(f"Gemini API enabled with model: {model_name}")
        else:
            self.model = None
            self.enabled = False
            logger.warning("GEMINI_API_KEY not found, using fallback responses")

    def is_configured(self) -> bool:
        """Gemini が設定されているか確認"""
        return self.enabled

    def generate(self, messages: list[dict[str, str]]) -> str:
        """メッセージリストから応答を生成（Gemini または fallback）"""
        if not self.enabled:
            return self._fallback_response(messages)
        
        try:
            prompt = self._convert_messages(messages)
            response = self.model.generate_content(prompt)
            return response.text
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            return self._fallback_response(messages)

    def _convert_messages(self, messages: list[dict[str, str]]) -> str:
        """ChatML形式のメッセージをGemini用プロンプトに変換"""
        prompt_parts = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                prompt_parts.append(f"[指示]\n{content}\n")
            elif role == "user":
                prompt_parts.append(f"[ユーザー]\n{content}\n")
            elif role == "assistant":
                prompt_parts.append(f"[アシスタント]\n{content}\n")
        return "\n".join(prompt_parts)

    def _fallback_response(self, messages: list[dict[str, str]]) -> str:
        """Gemini が利用できない場合の基本応答"""
        last_user_msg = next(
            (m["content"] for m in reversed(messages) if m.get("role") == "user"),
            ""
        )
        
        if any(kw in last_user_msg for kw in ["目標", "ゴール", "達成"]):
            return (
                "目標を明確にすることは大切ですね。\n\n"
                "具体的な金額・時期・優先度を左側のフォームに登録すると、"
                "より詳細なアドバイスが可能になります。"
            )
        
        return (
            "現在AIモデルが利用できません。基本的なアドバイス機能のみ提供します。\n\n"
            "詳細な会話機能を利用するには、環境変数 GEMINI_API_KEY を設定してください。"
        )

