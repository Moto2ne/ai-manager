"""Streamlit entrypoint for the My Money Partner prototype."""
from __future__ import annotations
import sys
from pathlib import Path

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


def initialize_state() -> None:
    if "user_id" not in st.session_state:
        st.session_state.user_id = None
    if "planner_state" not in st.session_state:
        st.session_state.planner_state = models.PlannerState(
            profile=models.UserProfile(name="User")
        )
    if "llm_client" not in st.session_state:
        st.session_state.llm_client = LLMClient()


def load_user_profile(user_id: int, state: models.PlannerState) -> None:
    """DBからプロフィールをロードしてセッションステートに反映"""
    profile_data = database.load_profile(user_id)
    if profile_data:
        state.profile.age = profile_data.get("age")
        state.profile.monthly_income = profile_data.get("monthly_income")
        state.profile.monthly_expenses = profile_data.get("monthly_expenses")
        state.profile.emergency_reserve_months = profile_data.get("savings")
        risk_val = profile_data.get("risk_tolerance", "medium").lower()
        state.profile.risk_tolerance = models.RiskTolerance(risk_val)


def render_main() -> None:
    st.set_page_config(page_title="My Money Partner", page_icon="💡", layout="wide")
    initialize_state()

    st.title("💡 Money Partner")
    st.caption("AIパーソナル・ファイナンスプランナー")

    # ユーザー名入力
    if st.session_state.user_id is None:
        user_name = st.text_input("名前を入力してください", placeholder="田中太郎")
        if user_name:
            st.session_state.user_id = database.save_user(user_name)
            st.session_state.planner_state.profile.name = user_name
            load_user_profile(st.session_state.user_id, st.session_state.planner_state)
            st.rerun()

    if st.session_state.user_id:
        state: models.PlannerState = st.session_state.planner_state
        
        # 初回ロード時にDBからプロフィールを取得
        if "profile_loaded" not in st.session_state:
            load_user_profile(st.session_state.user_id, state)
            st.session_state.profile_loaded = True

        # サイドバー：プロフィール編集
        with st.sidebar:
            st.header("📋 プロフィール")

            age = st.number_input("年齢", min_value=18, max_value=100, value=state.profile.age or 30, key="age_input")
            monthly_income = st.number_input("月収（万円）", min_value=0.0, value=(state.profile.monthly_income or 400000) / 10000, key="income_input")
            monthly_expenses = st.number_input("月支出（万円）", min_value=0.0, value=(state.profile.monthly_expenses or 250000) / 10000, key="expense_input")
            savings = st.number_input("現在の貯蓄（万円）", min_value=0.0, value=(state.profile.emergency_reserve_months or 1000000) / 10000, key="savings_input")
            risk_tolerance = st.selectbox("リスク許容度", ["LOW", "MEDIUM", "HIGH"], 
                                         index=["low", "medium", "high"].index(state.profile.risk_tolerance.value) if state.profile.risk_tolerance else 1,
                                         key="risk_input")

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

            st.divider()
            st.header("🎯 目標設定")
            goal_name = st.text_input("目標名", placeholder="住宅購入資金")
            target_amount = st.number_input("目標額（万円）", min_value=0.0, value=500.0)
            target_date = st.date_input("目標年月日")
            priority = st.slider("優先度", 1, 5, 1)

            if st.button("目標を追加"):
                database.save_goal(
                    st.session_state.user_id,
                    goal_name, target_amount * 10000,
                    target_date.strftime("%Y-%m-%d"), priority
                )
                st.success("目標を追加しました!")

        # メイン：チャット＆アドバイス
        col1, col2 = st.columns([2, 1])

        with col2:
            st.subheader("💡 AIアドバイス")
            profile_dict = {
                "monthly_income": state.profile.monthly_income,
                "monthly_expenses": state.profile.monthly_expenses,
                "savings": state.profile.emergency_reserve_months,
                "risk_tolerance": state.profile.risk_tolerance.value if state.profile.risk_tolerance else "medium"
            }
            goals = database.load_goals(st.session_state.user_id)

            if profile_dict["monthly_income"]:
                specific_advice = advice_engine.generate_specific_advice(profile_dict, goals)
                st.markdown(specific_advice)

        with col1:
            st.subheader("💬 チャット")

            # 現在のセッションの会話のみ表示（DBからは読み込まない）
            chat_container = st.container(height=400)
            with chat_container:
                # セッションステート内の会話のみ表示
                for turn in state.turns:
                    if turn.role == "user":
                        st.chat_message("user").write(turn.content)
                    else:
                        st.chat_message("assistant").write(turn.content)
            
            # 入力欄を最下部に固定
            prompt = st.chat_input("相談内容を入力してください")
            
            if prompt:
                # ユーザーメッセージを保存＆表示
                database.save_conversation(st.session_state.user_id, "user", prompt)
                state.append_turn("user", prompt)
                
                # 過去の会話履歴をDBから取得してコンテキストに含める（画面には出さない）
                past_conversations = database.load_conversations(st.session_state.user_id, limit=10)
                past_turns = [models.ConversationTurn(role=c["role"], content=c["content"]) for c in past_conversations]
                
                # プロフィールと目標情報をコンテキストに追加
                annual_income = (state.profile.monthly_income * 12) if state.profile.monthly_income else 0
                annual_expenses = (state.profile.monthly_expenses * 12) if state.profile.monthly_expenses else 0
                
                profile_context = f"""
【利用者プロフィール】
- 年齢: {state.profile.age}歳
- 年収: ¥{annual_income:,.0f} (月収: ¥{state.profile.monthly_income:,.0f})
- 年間支出: ¥{annual_expenses:,.0f} (月支出: ¥{state.profile.monthly_expenses:,.0f})
- 貯蓄: ¥{state.profile.emergency_reserve_months:,.0f}
- リスク許容度: {state.profile.risk_tolerance.value if state.profile.risk_tolerance else '未設定'}
"""
                
                if goals:
                    profile_context += "\n【設定済み目標】\n"
                    for goal in goals:
                        profile_context += f"- {goal['name']}: ¥{goal['target_amount']:,.0f} (期日: {goal['target_date']}, 優先度: {goal['priority']})\n"
                
                # AI応答を生成（プロフィール + 過去会話 + アドバイスを含める）
                messages = build_messages_for_model(
                    f"あなたはプロのファイナンシャルプランナーです。日本語で親切にアドバイスしてください。\n\n{profile_context}",
                    past_turns,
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
