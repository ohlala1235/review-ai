from datetime import datetime
import json
import os
from groq import Groq
import streamlit as st

# ==========================================
# 1. システム設定・APIキー読み込み
# ==========================================
st.set_page_config(
    page_title="FIND COFFEE & BRUNCH | 口コミ管理・AI返信システム",
    page_icon="☕",
    layout="wide",
)

# クラウドの秘密の金庫（Secrets）からAPIキーを安全に読み込む
GROQ_API_KEY = st.secrets.get("GROQ_API_KEY", os.getenv("GROQ_API_KEY", ""))

HISTORY_FILE = "reply_history.json"


# ==========================================
# 2. 履歴管理関数
# ==========================================
def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def save_history(history):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)


# ==========================================
# 3. サイドバー（店舗管理・スタイル学習）
# ==========================================
with st.sidebar:
    st.markdown("### ☕ 店舗管理パネル")
    store_name = st.text_input("対象店舗名", value="FIND COFFEE & BRUNCH")

    st.divider()
    st.markdown("### 🧠 AIスタイル学習設定")
    st.caption(
        "過去の返信例や承認履歴から、お店独自のトーン・言葉遣いを自動学習します。"
    )
    default_examples = """【口コミ例1】ブランチのパンケーキとコーヒーが最高でした！また来ます。
【オーナー返信1】ご来店ありがとうございます！ブランチのお時間をお楽しみいただけたようで大変嬉しく思います。季節ごとのメニューもご用意しておりますので、ぜひまたゆっくりとお立ち寄りください。スタッフ一同心よりお待ちしております！

【口コミ例2】休日の昼に行きましたが少し並びました。コーヒーは美味しかったです。
【オーナー返信2】この度はFIND COFFEE & BRUNCHへお越しいただき誠にありがとうございます。お席へのご案内までお待たせしてしまい申し訳ございませんでした。次回はより快適にお過ごしいただけるよう努めてまいります。またのご来店をお待ちしております。"""

    owner_examples = st.text_area(
        "オーナーの過去返信（お手本）", value=default_examples, height=220
    )

# ==========================================
# 4. メイン画面
# ==========================================
st.title(f"☕ {store_name}")
st.caption("Google口コミ 自動翻訳・パーソナライズ返信アシスタント")

col1, col2 = st.columns([1.2, 1], gap="large")

with col1:
    st.subheader("1. 口コミの入力・選択")

    samples = {
        "【デモ・日本語】ブランチとコーヒーへの称賛（ケーキも気になっている）": "週末のブランチで利用しました！エッグベネディクトとハンドドリップのコーヒーが絶品で、店内の雰囲気もすごくオシャレでした。ショーケースのケーキも気になったので次はカフェタイムに行きたいです！",
        "【デモ・英語】外国人観光客からの口コミ": "Amazing brunch spot! The coffee was rich and smooth, and the staff were super welcoming. Definitely coming back next time we're in town!",
        "【デモ・韓国語】旅行者からの口コミ": "브런치 메뉴가 정말 맛있고 커피 향도 너무 좋았어요! 분위기도 좋아서 기분 좋게 시간 보냈습니다.",
        "直接口コミを入力する": "",
    }
    selected_sample = st.selectbox("テスト用口コミを選択", list(samples.keys()))
    review_text = st.text_area(
        "お客様の口コミ本文", value=samples[selected_sample], height=130
    )

    if st.button(
        "✨ オーナーの口調で3パターンの返信案を作成",
        type="primary",
        use_container_width=True,
    ):
        if not GROQ_API_KEY:
            st.error("APIキーが設定されていません。管理画面のSecretsを確認してください。")
        elif not review_text.strip():
            st.warning("口コミ本文を入力してください。")
        else:
            with st.spinner("店舗のトーンを学習し、3パターンを作成しています..."):
                try:
                    client = Groq(api_key=GROQ_API_KEY)
                    history = load_history()

                    learned_from_history = ""
                    if history:
                        learned_from_history = "\n【最近承認された返信履歴】\n"
                        for h in history[-3:]:
                            learned_from_history += f"・口コミ: {h['review'][:40]} → 返信: {h['selected_reply']}\n"

                    base_prompt = f"""
以下のGoogle口コミの言語と感情を分析し、必ずJSON形式のみで出力してください。
{{
  "detected_language": "口コミの言語（例：日本語、英語、韓国語、中国語など）",
  "sentiment": "感情（ポジティブ / ネガティブ / 中立）",
  "summary_jp": "オーナー確認用の日本語要約（1文）"
}}
口コミ: {review_text}
"""
                    base_completion = client.chat.completions.create(
                        model="qwen/qwen3.8-27b",
                        messages=[{"role": "user", "content": base_prompt}],
                        response_format={"type": "json_object"},
                        temperature=0.3,
                    )
                    base_res = json.loads(
                        base_completion.choices[0].message.content
                    )
                    lang = base_res.get("detected_language", "日本語")

                    learning_instruction = f"""
あなたはカフェ「{store_name}」のオーナーです。
以下の【オーナーの返信スタイル】の口調、文章の長さ、接客の距離感、言葉選びのセンスを徹底的に真似して返信を作成してください。

【⚠️ 自然な人間らしさの絶対ルール】
1. 口コミに書かれていない事実を勝手に捏造しないこと（例：お客様が「気になった（まだ食べていない）」と書いている商品を、食べた前提で話さない。「次回ぜひお試しください」と自然に繋げる）。
2. お客様が値段の安さに触れていても、店側の返信で具体的な金額や「手頃な価格」と復唱しないこと。
3. お手本にない架空のメニューや設定を勝手に作り出さないこと。
4. 必ずお客様の口コミと同じ言語（{lang}）で記述すること。返信文のみを出力し、前置きや解説は書かないこと。
5. 絵文字は自然な割合（目安として5文あたり2〜3個）で入れること。ただし、過剰になりすぎないよう文脈に合う上品な絵文字を自然な場所に配置すること。

【オーナーの返信スタイル】
{owner_examples}
{learned_from_history}
"""

                    comp_a = client.chat.completions.create(
                        model="qwen/qwen3.8-27b",
                        messages=[
                            {
                                "role": "user",
                                "content": learning_instruction
                                + f"\n【今回の指示】お手本のスタイルをベースにしつつ、**「王道（最も標準的で自然なお礼と再来店の促し）」**のトーンで返信を作成してください。\n\n【お客様の口コミ】\n{review_text}",
                            }
                        ],
                        temperature=0.6,
                    )
                    reply_a = comp_a.choices[0].message.content.strip()

                    comp_b = client.chat.completions.create(
                        model="qwen/qwen3.8-27b",
                        messages=[
                            {
                                "role": "user",
                                "content": learning_instruction
                                + f"\n【今回の指示】お手本のスタイルをベースにしつつ、**「丁寧（より細やかな気配りと誠実さを込めたトーン）」**で返信を作成してください。\n\n【お客様の口コミ】\n{review_text}",
                            }
                        ],
                        temperature=0.7,
                    )
                    reply_b = comp_b.choices[0].message.content.strip()

                    comp_c = client.chat.completions.create(
                        model="qwen/qwen3.8-27b",
                        messages=[
                            {
                                "role": "user",
                                "content": learning_instruction
                                + f"\n【今回の指示】お手本のスタイルをベースにしつつ、**「特別感（お客様への深い感謝と、次回来店が楽しみになるような温かいおもてなしのトーン）」**で返信を作成してください。\n\n【お客様の口コミ】\n{review_text}",
                            }
                        ],
                        temperature=0.8,
                    )
                    reply_c = comp_c.choices[0].message.content.strip()

                    st.session_state["fast_result_3patterns"] = {
                        "detected_language": lang,
                        "sentiment": base_res.get("sentiment", "ポジティブ"),
                        "summary_jp": base_res.get("summary_jp", ""),
                        "reply_a": reply_a,
                        "reply_b": reply_b,
                        "reply_c": reply_c,
                    }
                    st.session_state["current_review"] = review_text

                except Exception as e:
                    st.error(f"エラーが発生しました: {e}")

with col2:
    st.subheader("2. 生成された返信案の確認・承認")

    if "fast_result_3patterns" in st.session_state:
        res = st.session_state["fast_result_3patterns"]

        m1, m2 = st.columns(2)
        m1.info(f"🌐 言語: **{res.get('detected_language', '不明')}**")
        m2.info(f"💡 判定: **{res.get('sentiment', '不明')}**")
        st.caption(f"📋 内容要約: {res.get('summary_jp', '')}")

        choice = st.radio(
            "トーンを選択：",
            ["📌 王道", "🍵 丁寧", "✨ 特別感"],
            horizontal=True,
        )

        if choice == "📌 王道":
            selected_text = res.get("reply_a", "")
        elif choice == "🍵 丁寧":
            selected_text = res.get("reply_b", "")
        else:
            selected_text = res.get("reply_c", "")

        edited_reply = st.text_area(
            "返信文プレビュー（直接微調整も可能）",
            value=selected_text,
            height=180,
        )

        if st.button(
            "✅ この返信を承認して学習データに保存",
            type="primary",
            use_container_width=True,
        ):
            history = load_history()
            history.append({
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "language": res.get("detected_language", ""),
                "sentiment": res.get("sentiment", ""),
                "review": st.session_state["current_review"],
                "selected_reply": edited_reply,
            })
            save_history(history)
            st.success("承認・保存が完了しました！次回からこの口調もAIが学習します。")
            st.rerun()
    else:
        st.info("👈 左側から口コミを選択し、「返信案を作成」ボタンを押してください。")

    st.divider()
    st.markdown("#### 📚 学習済みの承認履歴")
    history = load_history()
    if not history:
        st.caption("まだ承認履歴はありません。")
    else:
        for item in reversed(history[-5:]):
            with st.expander(
                f"[{item['timestamp']}] {item['language']} ({item['sentiment']})"
            ):
                st.markdown(f"**口コミ:** {item['review']}")
                st.markdown(f"**投稿した返信:**\n{item['selected_reply']}")