import streamlit as st

def show_en():
    st.subheader("📘 SmartStake User Guide")
    st.caption("Learn how to use SmartStake's 8 AI engines, OCR odds entry, CLV tracking, and bankroll protection.")

    with st.expander("🚀 1. Get Started in 30 Seconds", expanded=True):
        st.markdown(
            "1. **📸 Bookmaker OCR Scan:** upload a screenshot and click **⚡ Extract League, Teams & Odds** (extracts league, teams, odds, kickoff date/time, and automatically updates **CLV** on your open bets).\n"
            "2. **🏆 Leader Engine (`ROI` vs `CLV`):** SmartStake automatically selects the top-performing AI for the chosen league based on your active metric (**Best ROI** or **Best CLV** in **📊 Analysis**).\n"
            "3. **📐 Proportional Kelly Stake (`EV > 1.05`):** your stake scales based on **EV**, **Market Alignment**, and AI consensus (blocked at `0 €` on contradictions)."
        )

    with st.expander("🧠 2. The 8 AI Engines (`V2` to `V9 Singularity`)", expanded=False):
        st.markdown(
            "* **🌟 V9 Singularity (VIP):** flagship AI fusing `V2` through `V8`, discovered symbolic formulas, and league-adaptive *Meta-Stacking*.\n"
            "* **🌌 V8 Oracle (VIP):** meta-model combining `V4 + V5 + V6 + V7`, inter-AI consensus, and *Smart Money*.\n"
            "* **👑 V7 Apex (VIP):** hybrid fusion of genetic evolution (`🦖 V5`) and quantitative modeling (`⚛️ V6`).\n"
            "* **⚛️ V6 Quant (VIP):** integrates **Expected Goals (`xG`)**, corners, fatigue (rest days), and low-score adjustments.\n"
            "* **🦖 V5 Darwin:** evolutionary genetic algorithm calibrating **8 genes** optimized nightly.\n"
            "* **🤖 V4 Meta-AI, 🧬 V3 Dixon-Coles & ⚡ V2:** adjusted Poisson models and recent form."
        )

    with st.expander("🛒 3. Chrono Bet Slip, CLV Tracking & Bankroll", expanded=False):
        st.markdown(
            "* **🛒 Smart Bet Slip:** sorts matches in **chronological order**, removes expired kickoffs, and ranks the **🏆 Top Opportunity**.\n"
            "* **📉 Live CLV Tracking:** rescanning a match via OCR before kickoff automatically updates its closing odds and displays your **CLV** edge in **📜 Bankroll**.\n"
            "* **🛡️ Kelly & Anti-Drawdown Shield:** set your risk (`1%` to `10%`) in **📜 Bankroll** and halve stakes after 3 consecutive losses.\n"
            "* **🏆 Hall of Fame & Last 10 Challenge:** compare your weekly ROI and battle the AI in **📈 Stats**."
        )

    with st.expander("📖 4. Bettor's Dictionary & AI Glossary", expanded=True):
        st.markdown(
            "* **💰 Bankroll:** total capital dedicated exclusively to your betting simulations.\n"
            "* **💎 Value Bet (+EV):** bet whose bookmaker odds exceed the AI's fair odds (`EV > 1.00`).\n"
            "* **📈 EV (Expected Value):** gross return **`Odds × AI Probability`** (e.g., `50%` at `3.00` = `EV 1.50`, or `+50%`).\n"
            "* **🎯 Market Alignment (Confidence):** ratio **`(1 ÷ Bookmaker Odds) ÷ AI Probability`**. Closer to `100%` means the market aligns with the AI; if it drops, the Kelly stake scales down automatically.\n"
            "* **📊 Edge:** percentage advantage over fair odds (`(EV - 1) × 100`).\n"
            "* **🏅 Opportunity Score:** quality index in the **🛒 Bet Slip** (`(EV - 1) × AI Prob × Market Alignment × 100`).\n"
            "* **⚖️ Fair Odds:** theoretical odds with zero bookmaker margin (`100 ÷ Probability %`).\n"
            "* **📐 Kelly Criterion:** formula computing the **optimal bankroll fraction** to stake based on edge, odds, and confidence.\n"
            "* **📉 CLV (Closing Line Value):** percentage edge between your taken odds and closing odds at kickoff (`((Taken Odds ÷ Closing Odds) - 1) × 100`), automatically updated via OCR.\n"
            "* **🧩 Meta-Stacking:** ensemble method combining multiple AI predictions weighted by historical league accuracy.\n"
            "* **🏦 Overround / Vig:** bookmaker margin across match outcomes (`5%` to `12%`).\n"
            "* **🎫 Accumulator:** single slip multiplying multiple selections together (high variance).\n"
            "* **🚫 Martingale:** dangerous system doubling stake after every loss (discouraged).\n"
            "* **⏪ Backtest:** historical simulation testing AI profitability over thousands of past matches.\n"
            "* **📂 CSV File:** spreadsheet file letting you import custom leagues or divisions alongside SmartStake's built-in leagues.\n"
            "* **🧬 Dixon-Coles Model:** Poisson model adjusting probabilities for low scores (`0-0`, `1-0`, `0-1`, `1-1`).\n"
            "* **⚽ Expected Goals (`xG`):** metric measuring true scoring chance quality.\n"
            "* **💼 Smart Money:** odds moves driven by professional bettors on global markets.\n"
            "* **📈 ROI:** Return on Investment (`Net Profit ÷ Total Staked × 100`).\n"
            "* **🔄 DNB (Draw No Bet):** stake refunded (`1.00`) if the match ends in a draw.\n"
            "* **📸 OCR:** AI vision extraction of leagues, teams, odds, and kickoff times from a screenshot."
        )
      
