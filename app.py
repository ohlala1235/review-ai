from datetime import datetime
import json
import os
from groq import Groq
import streamlit as st

st.set_page_config(
    page_title="FIND COFFEE & BRUNCH | 口コミ管理・AI返信システム",
    page_icon="☕",
    layout="wide",
)

GROQ_API_KEY = st.secrets.get("GROQ_API_KEY", os.getenv("GROQ_API_KEY", ""))
MODEL_NAME = "qwen/qwen3.8-27b"
HISTORY_FILE = "reply_history.json"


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


with st.sidebar:
    st.markdown("### ☕ 店舗管理パネル")
    store_name = st.text_input("対象店舗名", value="FIND COFFEE & BRUNCH")

    st.divider()
    st.markdown("### 🧠 AIスタイル学習設定")
    st.caption(
        "過去の返信例や承認履歴から、お店独自のトーン・言葉遣いを自動学習します。"
    )
    default_examples = """【口コミ例1】ブランチのパンケーキとコーヒーが最高でした！また来ます。
【オーナー返信1】ご来店ありがとうございます！☕ ブランチのお時間をお楽しみいただけたようで大変嬉しく思います。季節ごとのメニューもご用意しておりますので、ぜひまたゆっくりとお立ち寄りください。✨

【口コミ例2】休日の昼に行きましたが少し並びました。コーヒーは美味しかったです。
【オーナー返信2】この度はFIND COFFEE & BRUNCHへお越しいただき誠にありがとうございます。お席へのご案内までお待たせしてしまい申し訳ございませんでした。次回はより快適にお過ごしいただけるよう努めてまいります。☕"""

    owner_examples = st.text_area(
        "オーナーの過去返信（お手本）", value=default_examples, height=220
    )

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
            with st.spinner("3パターンを作成しています..."):
                try:
                    client = Groq(api_key=GROQ_API_KEY)
                    history = load_history()

                    learned_from_history = ""
                    if history:
                        learned_from_history = "\n【最近承認された返信履歴】\n"
                        for h in history[-2:]:
                            learned_from_history += f"・口コミ: {h['review'][:35]} → 返信: {h['selected_reply']}\n"

                    base_prompt = f"""
次の口コミの言語、感情、1文の日本語要約をJSONのみで返してください。
{{"detected_language": "言語名", "sentiment": "ポジティブ/ネガティブ/中立", "summary_jp": "要約"}}
口コミ: {review_text}
"""
                    base_completion = client.chat.completions.create(
                        model=MODEL_NAME,
                        messages=[{"role": "user", "content": base_prompt}],
                        response_format={"type": "json_object"},
                        temperature=0.2,
                    )
                    base_res = json.loads(base_completion.choices[0].message.content)
                    lang = base_res.get("detected_language", "日本語")

                    common_rules = f"""
あなたはカフェ「{store_name}」のオーナーです。
必ずお客様の口コミと同じ言語（{lang}）で返信文のみを出力してください。前置きや解説は不要です。

【絶対ルール】
1. 口コミに書かれていない事実を捏造しない（例：「気になった」だけの商品を「食べた」前提にしない）。
2. 金額や「手頃な価格」を店側から復唱しない。
3. お手本にない架空のメニューや設定を作らない。
4. 絵文字を必ず入れること。目安は5文あたり2〜3個で、文脈に合う自然な絵文字を配置する（絵文字ゼロは禁止）。

【オーナーの返信スタイル（お手本）】
{owner_examples}
{learned_from_history}
"""

                    styles = [
                        ("reply_a", "王道（標準的で自然なお礼と再来店の促し）", 0.5),
                        ("reply_b", "丁寧（細やかな気配りと誠実さ）", 0.6),
                        ("reply_c", "特別感（深い感謝と温かいおもてなし）", 0.7),
                    ]

                    results = {
                        "detected_language": lang,
                        "sentiment": base_res.get("sentiment", "ポジティブ"),
                        "summary_jp": base_res.get("summary_jp", ""),
                    }

                    for key, tone_desc, temp in styles:
                        comp = client.chat.completions.create(
                            model=MODEL_NAME,
                            messages=[
                                {
                                    "role": "user",
                                    "content": common_rules
                                    + f"\nトーン指定：{tone_desc}\n\n口コミ：{review_text}",
                                }
                            ],
                            temperature=temp,
                        )
                        results[key] = comp.choices[0].message.content.strip()

                    st.session_state["fast_result_3patterns"] = results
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
