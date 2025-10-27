"""Streamlit entrypoint for the My Money Partner prototype."""
from __future__ import annotations
import sys
from datetime import date
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv()  # .envファイルを読み込む

# Pythonパスに src を追加
ROOT = Path(__file__).parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import streamlit as st
from ai_planner import advice_engine, models, database
from ai_planner.llm import LLMClient, build_messages_for_model

database.init_db()


def _to_optional_float(value: str) -> Optional[float]:
    value = value.strip()
    if not value:
        return None
    try:
        return float(value.replace(",", ""))
    except ValueError:
        return None


def _format_optional(value: Optional[float]) -> str:
    return "" if value is None else f"{value:.0f}"


def initialize_state() -> None:
    if "user_id" not in st.session_state:
        st.session_state.user_id = None
    if "planner_state" not in st.session_state:
        st.session_state.planner_state = models.PlannerState(
            profile=models.UserProfile(name="User")
        )
    if "llm_client" not in st.session_state:
        st.session_state.llm_client = LLMClient()


def render_main() -> None:
    st.set_page_config(page_title="My Money Partner", page_icon="💡", layout="wide")
    initialize_state()

    st.title("Money Partner")
    st.caption("AIパーソナル・ファイナンスプランナー")

    # ユーザー名入力
    if st.session_state.user_id is None:
        user_name = st.text_input("名前を入力してください", placeholder="田中太郎")
        if user_name:
            st.session_state.user_id = database.save_user(user_name)
            st.session_state.planner_state.profile.name = user_name
            st.rerun()

    if st.session_state.user_id:
        state: models.PlannerState = st.session_state.planner_state

        # サイドバー：プロフィール編集
        with st.sidebar:
            st.header("📋 プロフィール")

            age = st.number_input("年齢", min_value=18, max_value=100, value=state.profile.age or 30)
            monthly_income = st.number_input("月収（万円）", min_value=0.0, value=(state.profile.monthly_income or 400000) / 10000)
            monthly_expenses = st.number_input("月支出（万円）", min_value=0.0, value=(state.profile.monthly_expenses or 250000) / 10000)
            savings = st.number_input("現在の貯蓄（万円）", min_value=0.0, value=(state.profile.emergency_reserve_months or 100) / 10000)
            risk_tolerance = st.selectbox("リスク許容度", ["LOW", "MEDIUM", "HIGH"], index=1)

            if st.button("プロフィール保存"):
                state.profile.age = age
                state.profile.monthly_income = monthly_income * 10000
                state.profile.monthly_expenses = monthly_expenses * 10000
                state.profile.emergency_reserve_months = savings * 10000
                state.profile.risk_tolerance = models.RiskTolerance(risk_tolerance.lower())

                database.save_profile(
                    st.session_state.user_id,
                    age, monthly_income * 10000, monthly_expenses * 10000,
                    savings * 10000, risk_tolerance
                )
                st.success("保存しました！")

        # メイン：チャット＆アドバイス
        col1, col2 = st.columns([2, 1])

        with col2:
            st.subheader("💡 AIアドバイス")
            profile_dict = {
                "monthly_income": state.profile.monthly_income,
                "monthly_expenses": state.profile.monthly_expenses,
                "savings": state.profile.emergency_reserve_months,
                "risk_tolerance": state.profile.risk_tolerance.value
            }
            goals = database.load_goals(st.session_state.user_id)

            if profile_dict["monthly_income"]:
                specific_advice = advice_engine.generate_specific_advice(profile_dict, goals)
                st.markdown(specific_advice)

        with col1:
            st.subheader("💬 チャット")

            # 過去の会話をスクロール可能なコンテナに表示
            chat_container = st.container(height=400)
            with chat_container:
                past_conversations = database.load_conversations(st.session_state.user_id)
                for conv in past_conversations:
                    if conv["role"] == "user":
                        st.chat_message("user").write(conv["content"])
                    else:
                        st.chat_message("assistant").write(conv["content"])
            
            # 入力欄を最下部に固定
            prompt = st.chat_input("相談内容を入力してください")
            
            if prompt:
                # ユーザーメッセージを保存＆表示
                database.save_conversation(st.session_state.user_id, "user", prompt)
                state.append_turn("user", prompt)
                
                # AI応答を生成＆保存＆表示
                messages = build_messages_for_model(
                    "あなたはプロのファイナンシャルプランナーです。日本語で親切にアドバイスしてください。",
                    state.turns,
                    advice_engine.generate_specific_advice(profile_dict, goals)
                )
                
                llm_client: LLMClient = st.session_state.llm_client
                response = llm_client.generate(messages)
                
                database.save_conversation(st.session_state.user_id, "assistant", response)
                state.append_turn("assistant", response)
                
                # 再描画して新しいメッセージを表示
                st.rerun()


if __name__ == "__main__":
    render_main()
