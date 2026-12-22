from decimal import Decimal

import streamlit as st


def render_game(profile_names, save_buyins):
    state = st.session_state
    phase = state.get("native_phase", "setup")
    names = sorted(profile_names.values(), key=str.casefold)
    st.title("Today's Poker Night", anchor=False)

    if phase == "setup":
        divisor = st.radio("Chip conversion", [2, 4, 5], horizontal=True,
                           format_func=lambda n: f"Divided by {n}")
        st.caption(f"RM{100 / divisor:g} = 100 chips")
        selected = st.multiselect("Add players", names, key="native_players")
        if st.button("Continue", type="primary", disabled=not selected):
            state["native_divisor"] = divisor
            state["native_buyins"] = {name: round(100 / divisor, 2) for name in selected}
            state["native_phase"] = "game"
            st.rerun()
        return None

    divisor = state["native_divisor"]
    buyins = state["native_buyins"]
    if phase == "game":
        st.caption(f"Divided by {divisor} · RM{100 / divisor:g} = 100 chips")
        available = [name for name in names if name not in buyins]
        with st.expander("Add a player"):
            new_player = st.selectbox("Available profiles", available, index=None)
            if st.button("Add player", disabled=new_player is None):
                buyins[new_player] = round(100 / divisor, 2)
                st.rerun()
        for index, name in enumerate(list(buyins)):
            with st.container(border=True):
                st.subheader(name, anchor=False)
                minus, amount, plus = st.columns([1, 4, 1])
                if minus.button("−", key=f"native_minus_{index}"):
                    buyins[name] = max(0, round(buyins[name] - 100 / divisor, 2))
                    st.rerun()
                amount.markdown(f"**Buy in · RM{buyins[name]:,.2f}**")
                if plus.button("+", key=f"native_plus_{index}"):
                    buyins[name] = round(buyins[name] + 100 / divisor, 2)
                    st.rerun()
                st.number_input("Final total chips", min_value=0, step=1,
                                value=None, key=f"native_chips_{index}_{name}")
        if st.button("Save current buy-ins"):
            if save_buyins(state["game_id"], [
                {"name": name, "buyIn": amount} for name, amount in buyins.items()
            ], profile_names):
                st.success("Current buy-ins saved.")
        if st.button("Calculate", type="primary"):
            chips = [state.get(f"native_chips_{i}_{name}") for i, name in enumerate(buyins)]
            if any(value is None for value in chips):
                st.error("Enter final chips for every player.")
            else:
                state["native_results"] = [
                    {"name": name, "buyIn": amount,
                     "cashOut": float(round(Decimal(chip) / divisor, 2))}
                    for (name, amount), chip in zip(buyins.items(), chips)
                ]
                state["native_phase"] = "result"
                st.rerun()
        return None

    rows = state["native_results"]
    profits = [round(row["cashOut"] - row["buyIn"], 2) for row in rows]
    if state.get("native_adjusted", False):
        profits = state["native_adjusted_profits"]
    st.subheader("Result", anchor=False)
    st.dataframe(
        [{"Player": row["name"], "Buy in (RM)": row["buyIn"],
          "Cash out (RM)": round(row["buyIn"] + profit, 2), "P/L (RM)": profit}
         for row, profit in zip(rows, profits)],
        hide_index=True, width="stretch",
    )
    difference = round(sum(profits), 2)
    st.write(f"Difference: RM{difference:,.2f}")
    if abs(difference) >= 0.01 and not state.get("native_adjusted", False):
        st.warning("The game is not balanced.")
        if st.button("Divide proportionally"):
            positive = sum(p for p in profits if p > 0)
            negative = -sum(p for p in profits if p < 0)
            target = min(positive, negative)
            if target == 0:
                st.error("Both a winner and a loser are required for adjustment.")
            else:
                adjusted = [
                    round(p * target / (positive if p > 0 else negative), 2) if p else 0
                    for p in profits
                ]
                residual = round(sum(adjusted), 2)
                if residual:
                    idx = max(range(len(adjusted)), key=lambda i: abs(adjusted[i]))
                    adjusted[idx] = round(adjusted[idx] - residual, 2)
                state["native_adjusted_profits"] = adjusted
                state["native_adjusted"] = True
                st.rerun()
    if st.button("Edit game"):
        state.pop("native_adjusted", None)
        state.pop("native_adjusted_profits", None)
        state["native_phase"] = "game"
        st.rerun()
    if st.button("End Game", type="primary"):
        results = []
        for row, profit in zip(rows, profits):
            gross = Decimal(str(profit))
            cut = (max(gross, Decimal(0)) * Decimal("0.05")).quantize(Decimal("0.01"))
            net = gross - cut
            results.append({"name": row["name"], "buyIn": row["buyIn"],
                            "cashOut": float(Decimal(str(row["buyIn"])) + net),
                            "profitLoss": float(net), "houseCut": float(cut)})
        return results
    return None
