"""Core orchestration logic for the finance planning assistant."""
from __future__ import annotations

from dataclasses import asdict
from datetime import date
from typing import Iterable

from . import models
from .llm import LLMClient, build_messages_for_model
from .prompts import build_session_preamble


def _format_currency(value: float | None, currency: str) -> str:
    """Formats numeric values for user-facing text."""

    if value is None:
        return "不明"
    return f"{value:,.0f} {currency}"


def _calculate_savings_rate(profile: models.UserProfile) -> float | None:
    if profile.monthly_income is None or profile.monthly_expenses is None:
        return None
    if profile.monthly_income == 0:
        return None
    surplus = profile.monthly_income - profile.monthly_expenses
    return surplus / profile.monthly_income


def _estimate_goal_monthly_need(goal: models.FinancialGoal, profile: models.UserProfile) -> float | None:
    months_remaining = (goal.target_date.year - date.today().year) * 12 + (goal.target_date.month - date.today().month)
    if months_remaining <= 0:
        return None
    return goal.target_amount / months_remaining


def _build_profile_snapshot(profile: models.UserProfile) -> str:
    lines: list[str] = ["【プロフィールのサマリー】"]
    lines.append(f"名前: {profile.name}")
    lines.append(f"通貨: {profile.currency}")
    lines.append(f"月収: {_format_currency(profile.monthly_income, profile.currency)}")
    lines.append(f"月支出: {_format_currency(profile.monthly_expenses, profile.currency)}")

    savings_rate = _calculate_savings_rate(profile)
    if savings_rate is not None:
        lines.append(f"貯蓄率: {savings_rate * 100:.1f}%")

    if profile.emergency_reserve_months is not None:
        lines.append(f"生活防衛資金: {profile.emergency_reserve_months:.1f}か月分")
    lines.append(f"リスク許容度: {profile.risk_tolerance.value}")

    if profile.goals:
        lines.append("目標:")
        for goal in profile.goals:
            monthly_need = _estimate_goal_monthly_need(goal, profile)
            if monthly_need is not None:
                lines.append(
                    f"- {goal.name}: 目標 {goal.target_amount:,.0f} {profile.currency} / 月々目安 {monthly_need:,.0f}"
                )
            else:
                lines.append(f"- {goal.name}: 目標 {goal.target_amount:,.0f} {profile.currency}")
    else:
        lines.append("目標: 未設定")

    return "\n".join(lines)


def _identify_gaps(profile: models.UserProfile) -> Iterable[str]:
    if profile.monthly_income is None:
        yield "毎月の収入が不明です。金額を共有すると精度が上がります。"
    if profile.monthly_expenses is None:
        yield "毎月の支出が不明です。固定費と変動費の概要を教えてください。"
    if profile.emergency_reserve_months is None:
        yield "生活防衛資金の蓄えがどのくらいあるか把握できていません。"
    if not profile.goals:
        yield "中長期の目標を一つ設定してみましょう。"


def _heuristic_recommendations(profile: models.UserProfile) -> list[str]:
    recs: list[str] = []
    savings_rate = _calculate_savings_rate(profile)
    if savings_rate is not None:
        if savings_rate < 0:
            recs.append("現状は支出が収入を上回っています。固定費の見直しや副収入の検討が必要です。")
        elif savings_rate < 0.1:
            recs.append("貯蓄率が10%未満です。生活防衛資金の確保を優先しつつ、予算の仕分けを見直しましょう。")
        else:
            recs.append("貯蓄率は堅実です。目的別に積立先を振り分けると良いでしょう。")

    if profile.emergency_reserve_months is not None:
        if profile.emergency_reserve_months < 3:
            recs.append("生活防衛資金が3か月未満です。最低でも3~6か月分の生活費を目標にしましょう。")
        elif profile.emergency_reserve_months < 6:
            recs.append("生活防衛資金は概ね確保されていますが、余裕があれば6か月分まで積み増すと安心です。")
        else:
            recs.append("生活防衛資金は十分です。次は長期投資や目標に向けた積立に集中できます。")

    for goal in profile.goals:
        monthly_need = _estimate_goal_monthly_need(goal, profile)
        if monthly_need:
            recs.append(
                f"目標『{goal.name}』には毎月およそ{monthly_need:,.0f} {profile.currency}の積立が必要です。"
            )

    if profile.risk_tolerance == models.RiskTolerance.LOW:
        recs.append("低リスク志向なので、債券型や定期預金など値動きの小さい商品から始めましょう。")
    elif profile.risk_tolerance == models.RiskTolerance.MEDIUM:
        recs.append("バランス型の投資信託やインデックスETFで分散投資を検討すると良いでしょう。")
    else:
        recs.append("リスク許容度が高いので、長期視点で株式比率を高めても良いですが、リバランスを忘れずに。")

    if not recs:
        recs.append("現時点の情報から追加の提案はありません。詳細を共有いただければより具体化できます。")

    return recs


def compose_response(state: models.PlannerState, user_message: str, llm_client: LLMClient) -> str:
    """Generates the assistant's reply combining heuristics and optional LLM output."""

    profile = state.profile
    snapshot = _build_profile_snapshot(profile)
    gaps = list(_identify_gaps(profile))
    recommendations = _heuristic_recommendations(profile)

    heuristic_text_sections = [snapshot]
    if gaps:
        heuristic_text_sections.append("【追加で確認したい項目】")
        heuristic_text_sections.extend(f"- {gap}" for gap in gaps)
    if recommendations:
        heuristic_text_sections.append("【提案のヒント】")
        heuristic_text_sections.extend(f"- {item}" for item in recommendations)

    heuristic_text = "\n".join(heuristic_text_sections)

    messages = build_messages_for_model(
        preamble=build_session_preamble(),
        turns=state.turns,
        heuristic_summary=heuristic_text,
    )

    llm_reply = llm_client.generate(messages)
    state.append_turn(role="assistant", content=llm_reply)
    return llm_reply


def planner_state_to_dict(state: models.PlannerState) -> dict:
    """Serialises the planner state for persistence or debugging."""

    serialisable = asdict(state)
    for turn in serialisable["turns"]:
        turn["timestamp"] = turn["timestamp"].isoformat()
    for goal in serialisable["profile"]["goals"]:
        goal["target_date"] = goal["target_date"].isoformat()
    for record in serialisable["profile"]["cash_flow"]:
        record["timestamp"] = record["timestamp"].isoformat()
    return serialisable


def generate_specific_advice(profile: dict, goals: list[dict]) -> str:
    """Generate specific, actionable financial advice based on profile and goals."""

    advice_points = []

    # 緊急資金のアドバイス
    if profile.get("monthly_expenses"):
        emergency_fund_target = profile["monthly_expenses"] * 3
        current_savings = profile.get("savings", 0) or 0

        if current_savings < emergency_fund_target:
            shortfall = emergency_fund_target - current_savings
            months_needed = shortfall / (profile.get("monthly_income", 1) * 0.1) if profile.get("monthly_income") else 0
            advice_points.append(
                f"🎯 **緊急資金の構築**\n"
                f"生活費3ヶ月分（約¥{emergency_fund_target:,.0f}）を目安に貯蓄してください。\n"
                f"現在: ¥{current_savings:,.0f} → あと ¥{shortfall:,.0f} 必要\n"
                f"月収の10%で貯蓄した場合、約{months_needed:.1f}ヶ月で達成可能です。\n"
            )
        else:
            advice_points.append(
                f"✅ **緊急資金は十分です**\n"
                f"¥{current_savings:,.0f} の貯蓄があり、3ヶ月分の生活費をカバーしています。\n"
            )

    # 貯蓄率のアドバイス
    if profile.get("monthly_income") and profile.get("monthly_expenses"):
        monthly_surplus = profile["monthly_income"] - profile["monthly_expenses"]
        savings_rate = (monthly_surplus / profile["monthly_income"]) * 100 if profile["monthly_income"] > 0 else 0

        if savings_rate < 10:
            advice_points.append(
                f"💰 **貯蓄率の改善**\n"
                f"現在の貯蓄率: {savings_rate:.1f}%\n"
                f"目標: 月収の15～20%を貯蓄することをお勧めします。\n"
                f"毎月 ¥{monthly_surplus:,.0f} の余裕があります。貯蓄の自動化を検討してください。\n"
            )
        elif savings_rate < 20:
            advice_points.append(
                f"👍 **貯蓄率は改善中**\n"
                f"現在の貯蓄率: {savings_rate:.1f}%\n"
                f"さらに月収の5～10% 増やせば、目標達成ペースが加速します。\n"
            )
        else:
            advice_points.append(
                f"🌟 **優れた貯蓄率**\n"
                f"貯蓄率: {savings_rate:.1f}%\n"
                f"この調子で続ければ、多くの目標が達成可能です。\n"
            )

    # 目標別のアドバイス
    if goals:
        advice_points.append("🎯 **目標達成プラン**\n")
        for goal in goals:
            if goal.get("target_amount") and goal.get("target_date"):
                # 簡易計算：月々いくら必要か
                from datetime import datetime

                try:
                    target_date = datetime.strptime(goal["target_date"], "%Y-%m-%d")
                    months_until = (target_date - datetime.now()).days / 30
                    monthly_needed = goal["target_amount"] / months_until if months_until > 0 else 0

                    advice_points.append(
                        f"- **{goal['name']}** (優先度: {goal['priority']})\n"
                        f"  目標額: ¥{goal['target_amount']:,.0f}\n"
                        f"  期日: {goal['target_date']}\n"
                        f"  → 月々 ¥{monthly_needed:,.0f} の貯蓄が必要\n"
                    )
                except:
                    pass

    # リスク許容度に基づく投資アドバイス
    risk_tolerance = profile.get("risk_tolerance", "低")
    if risk_tolerance == "低":
        advice_points.append(
            "📊 **投資配分（リスク許容度：低）**\n"
            "- 定期預金・個人国債: 60%\n"
            "- 投資信託（バランス型）: 30%\n"
            "- 現金・緊急資金: 10%\n"
        )
    elif risk_tolerance == "中":
        advice_points.append(
            "📊 **投資配分（リスク許容度：中）**\n"
            "- インデックスファンド（国内・海外）: 50%\n"
            "- 定期預金・債券: 30%\n"
            "- 現金・緊急資金: 20%\n"
        )
    else:
        advice_points.append(
            "📊 **投資配分（リスク許容度：高）**\n"
            "- 成長株・海外株式: 60%\n"
            "- インデックスファンド: 25%\n"
            "- 現金・緊急資金: 15%\n"
        )

    return "\n".join(advice_points)
