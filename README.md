# My Money Partner

日本語で会話しながら中長期の資金計画をサポートするパーソナル・ファイナンスパートナーです。Streamlit と Python で構築されています。

## 特長
- チャット形式のオンボーディングで、利用者のプロフィールを収集・更新
- 貯蓄率や生活防衛資金、目標達成状況などのヒューリスティック分析
- Hugging Face Inference API を利用した LLM 連携（任意設定）
- 会話設計の詳細は `docs/conversation_design.md` に整理

## クイックスタート
1. 仮想環境を作成して有効化します（PowerShell の例）。
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate
   ```
2. 依存パッケージをインストールします。
   ```powershell
   pip install -r requirements.txt
   ```
3. （任意）LLM を利用する場合は環境変数を設定します。
   ```powershell
   $env:GEMINI_API_KEY = "AIzaSyAyvcEIZXKUJJb8AGYRsU6WxbB7Uj0dTWw"
   $env:GEMINI_MODEL = "gemini-1.5-flash"
   ```
4. Streamlit アプリを起動します。
   ```powershell
   streamlit run app.py
   ```

## プロジェクト構成
- `app.py` – Streamlit ベースの UI エントリーポイント
- `src/ai_planner/` – コアロジック、ヒューリスティック、LLM アダプター
- `docs/` – 会話設計と将来拡張のメモ

## 今後の拡張案
- セッションをまたいだプロフィール保存（例: SQLite や Supabase）
- ユーザーのコミットメント進捗トラッキング
- 目標分析に投資シミュレーションを組み込む
