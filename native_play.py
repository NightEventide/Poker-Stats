from decimal import Decimal

import pandas as pd
import streamlit as st


def style_profit_loss(frame, column):
    def profit_color(value):
        if value > 0:
            return "color: #22c55e; font-weight: 600"
        if value < 0:
            return "color: #ef4444; font-weight: 600"
        return ""

    amount_columns = frame.select_dtypes(include="number").columns.tolist()
    return frame.style.format("{:,.2f}", subset=amount_columns).map(profit_color, subset=[column])


def divide_profits(profits, rake):
    """Allocate the balancing difference in cents, proportionally where possible."""
    cents = [round(value * 100) for value in profits]
    difference = sum(cents) + round(rake * 100)
    adjusted = cents.copy()
    if not difference or not cents:
        return [value / 100 for value in adjusted]

    # Reduce winners for an excess, or reduce losses for a shortage.
    weights = [max(0, value if difference > 0 else -value) for value in cents]
    if not sum(weights):
        weights = [abs(value) for value in cents]
    if not sum(weights):
        weights = [1] * len(cents)
    total_weight = sum(weights)
    shares = [divmod(abs(difference) * weight, total_weight) for weight in weights]
    allocations = [share for share, _ in shares]
    remainder = abs(difference) - sum(allocations)
    for index in sorted(range(len(cents)), key=lambda i: shares[i][1], reverse=True)[:remainder]:
        allocations[index] += 1
    direction = -1 if difference > 0 else 1
    return [(value + direction * adjustment) / 100 for value, adjustment in zip(cents, allocations)]


def game_results(rows, profits):
    return [
        {"name": row["name"], "buyIn": row["buyIn"],
         "cashOut": float(Decimal(str(row["buyIn"])) + Decimal(str(profit))),
         "profitLoss": float(profit)}
        for row, profit in zip(rows, profits)
    ]


def render_adjusted_result(rows, original, adjusted, rake):
    st.subheader("Adjusted Result", anchor=False)
    difference = round(sum(original) + rake, 2)
    label = "Extra" if difference > 0 else "Missing"
    if difference > 0 and any(value > 0 for value in original):
        explanation = "Winners receive less in proportion to their original profits."
    elif difference < 0 and any(value < 0 for value in original):
        explanation = "Losers pay less in proportion to their original losses."
    else:
        explanation = "The difference is allocated proportionally across the available results."
    st.info(f"RM{abs(difference):,.2f} {label}\n\n{explanation}")
    table = pd.DataFrame([
        {"Player": row["name"], "Original P/L": before,
         "Adjustment": round(after - before, 2), "Final P/L": after}
        for row, before, after in zip(rows, original, adjusted)
    ])
    def signed(value):
        return f"{value:+,.2f}" if value else "0.00"
    def color(value):
        return "color: #22c55e" if value > 0 else "color: #ef4444" if value < 0 else ""
    styled = (table.style.format(signed, subset=["Original P/L", "Adjustment", "Final P/L"])
              .map(color, subset=["Original P/L", "Final P/L"])
              .map(lambda value: "color: #eab308" if value else "", subset=["Adjustment"]))
    st.dataframe(styled, hide_index=True, width="stretch")
    final_difference = round(sum(adjusted) + rake, 2)
    st.space("small")
    st.markdown(f"""<div style="box-sizing:border-box;width:100%;border:1px solid rgba(128,128,128,.4);
        border-radius:12px;padding:16px;display:grid;grid-template-columns:1fr auto;
        align-items:center;gap:10px 16px;line-height:1.5">
        <span>Amount adjusted</span><strong style="text-align:right">RM{abs(difference):,.2f}</strong>
        <span>House rake</span><strong style="text-align:right">RM{rake:,.2f}</strong>
    </div>""", unsafe_allow_html=True)
    st.space("small")
    if abs(final_difference) < 0.01:
        st.markdown("""<div style="text-align:center;background:#153b24;color:#4ade80;
            border:1px solid #22683a;border-radius:12px;padding:16px;line-height:1.5">
            <strong>✓ BALANCED AFTER ADJUSTMENT</strong><br>
            <span style="font-size:0.85rem">All money is accounted for.</span>
        </div>""", unsafe_allow_html=True)
    else:
        st.warning("The game is not balanced.")
    st.space("small")


def request_player_removal(name):
    st.session_state["native_pending_removal"] = name


def cancel_player_removal():
    st.session_state.pop("native_pending_removal", None)


def confirm_player_removal(name):
    if st.session_state.get("native_pending_removal") == name:
        st.session_state["native_buyins"].pop(name, None)
        cancel_player_removal()


def change_buyin(name, direction):
    state = st.session_state
    buyins = state["native_buyins"]
    buyins[name] = max(0, round(buyins[name] + direction * 100 / state["native_divisor"], 2))


def add_game_player():
    state = st.session_state
    name = state.get("native_add_player")
    if name:
        state["native_buyins"][name] = round(100 / state["native_divisor"], 2)
        state.pop("native_add_player", None)


def autosave_buyins(profile_names, save_buyins):
    state = st.session_state
    buyins = state["native_buyins"]
    divisor = state["native_divisor"]
    game_id = state["game_id"]
    chips = {name: state.get(f"native_chips_{name}") for name in buyins}
    rake = state.get("native_rake_chips", 0)
    signature = (game_id, divisor, tuple(buyins.items()), tuple(chips.items()), rake)
    changed = signature != state.get("native_autosave_signature")
    if changed:
        players = [{"name": name, "buyIn": amount} for name, amount in buyins.items()]
        if save_buyins(game_id, players, profile_names, divisor, chips, rake):
            state["native_autosave_signature"] = signature
        else:
            st.error("Buy-ins could not be saved. Autosave will retry on the next update.")
    st.caption("Buy-ins autosave whenever they change.")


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
            state.pop("native_pending_removal", None)
            state.pop("native_saved_chips", None)
            state["native_divisor"] = divisor
            state["native_buyins"] = {name: round(100 / divisor, 2) for name in selected}
            state["native_phase"] = "game"
            st.rerun()
        return None

    divisor = state["native_divisor"]
    buyins = state["native_buyins"]
    if phase == "game":
        st.caption(f"Divided by {divisor} · RM{100 / divisor:g} = 100 chips")
        st.markdown("""<style>
            [class*="st-key-native_buyin_controls_"] {
                overflow: clip !important;
                touch-action: pan-y !important;
            }
            [class*="st-key-native_buyin_controls_"] [data-testid="stHorizontalBlock"] {
                display: grid !important;
                grid-template-columns: 52px minmax(0, 1fr) 52px !important;
                width: 100% !important;
                align-items: center !important;
                gap: 0.5rem !important;
                overflow: visible !important;
            }
            [class*="st-key-native_buyin_controls_"] [data-testid="stColumn"] {
                min-width: 0 !important;
                width: auto !important;
            }
            [class*="st-key-native_buyin_controls_"] [data-testid="stHorizontalBlock"] > * {
                min-width: 0 !important;
                width: 100% !important;
            }
            [class*="st-key-native_buyin_controls_"] button {
                min-height: 48px !important;
                width: 100% !important;
                font-size: 1.35rem !important;
            }
            [class*="st-key-native_buyin_controls_"] button p {
                font-size: 1.35rem !important;
            }
            [class*="st-key-native_buyin_controls_"] [data-testid="stMarkdownContainer"] {
                text-align: center;
                font-size: 1.15rem;
            }
            [class*="st-key-native_minus_"] button {
                background-color: #c62828 !important;
                border-color: #c62828 !important;
                color: white !important;
            }
            [class*="st-key-native_plus_"] button {
                background-color: #16803d !important;
                border-color: #16803d !important;
                color: white !important;
            }
            [class*="st-key-native_minus_"] button:hover { background-color: #a51d1d !important; }
            [class*="st-key-native_plus_"] button:hover { background-color: #116632 !important; }
            [class*="st-key-native_confirm_"] button {
                background-color: #c62828 !important;
                border-color: #c62828 !important;
                color: white !important;
            }
            [class*="st-key-native_confirm_"] button:hover {
                background-color: #a51d1d !important;
                border-color: #a51d1d !important;
            }
        </style>""", unsafe_allow_html=True)
        available = [name for name in names if name not in buyins]
        with st.expander("Add a player"):
            new_player = st.selectbox("Available profiles", available, index=None, key="native_add_player")
            st.button("Add player", disabled=new_player is None, on_click=add_game_player)
        for name in list(buyins):
            with st.container(border=True):
                st.subheader(name, anchor=False)
                with st.container(key=f"native_buyin_controls_{name}"):
                    minus, amount, plus = st.columns(3, vertical_alignment="center", gap="small")
                    minus.button("−", key=f"native_minus_{name}", width="stretch",
                                 on_click=change_buyin, args=(name, -1))
                    amount.markdown(f"**Buy in · RM{buyins[name]:,.2f}**", width="stretch")
                    plus.button("+", key=f"native_plus_{name}", width="stretch",
                                on_click=change_buyin, args=(name, 1))
                st.number_input("Final total chips", min_value=0, step=1,
                                value=None, key=f"native_chips_{name}")
                remove, confirm, cancel = st.columns(3)
                if state.get("native_pending_removal") == name:
                    with confirm.container(key=f"native_confirm_{name}"):
                        st.button("Confirm removal", key=f"native_confirm_button_{name}", type="primary",
                                  on_click=confirm_player_removal, args=(name,))
                    cancel.button("Cancel", key=f"native_cancel_{name}", on_click=cancel_player_removal)
                else:
                    remove.button("Remove player", key=f"native_remove_{name}",
                                  on_click=request_player_removal, args=(name,))
        rake_chips = st.number_input(
            "House rake (chips)", min_value=0, step=1, value=state.get("native_saved_rake_chips", 0),
            key="native_rake_chips",
            help="Enter the total chips collected by the house during this game.",
        )
        autosave_buyins(profile_names, save_buyins)
        if st.button("Calculate", type="primary", disabled=not buyins):
            chips = [state.get(f"native_chips_{name}") for name in buyins]
            if any(value is None for value in chips):
                st.error("Enter final chips for every player.")
            else:
                state.pop("native_pending_removal", None)
                state["native_saved_chips"] = dict(zip(buyins, chips))
                state["native_saved_rake_chips"] = rake_chips
                state["native_rake"] = float(round(Decimal(rake_chips) / divisor, 2))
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
        adjusted = state["native_adjusted_profits"]
        rake = state.get("native_rake", 0)
        render_adjusted_result(rows, profits, adjusted, rake)
        if st.button("Back to Original Result"):
            state.pop("native_adjusted", None)
            state.pop("native_adjusted_profits", None)
            st.rerun()
        if st.button("End Game", type="primary"):
            return game_results(rows, adjusted)
        return None
    st.subheader("Result", anchor=False)
    result_table = pd.DataFrame([
        {"Player": row["name"], "Buy in (RM)": row["buyIn"],
         "Cash out (RM)": round(row["buyIn"] + profit, 2), "P/L (RM)": profit}
        for row, profit in zip(rows, profits)
    ])
    st.dataframe(style_profit_loss(result_table, "P/L (RM)"), hide_index=True, width="stretch")
    rake = state.get("native_rake", 0)
    total_buy_in = round(sum(row["buyIn"] for row in rows), 2)
    total_cash_out = round(sum(row["buyIn"] + profit for row, profit in zip(rows, profits)), 2)
    difference = round(sum(profits) + rake, 2)
    st.markdown(f"""<div style="box-sizing:border-box;width:100%;border:1px solid rgba(128,128,128,.4);
        border-radius:12px;padding:16px;display:grid;grid-template-columns:1fr auto;
        align-items:center;gap:10px 16px;line-height:1.5">
        <span>Total buy in</span><strong style="text-align:right">RM{total_buy_in:,.2f}</strong>
        <span>Total cash out</span><strong style="text-align:right">RM{total_cash_out:,.2f}</strong>
        <span>House rake</span><strong style="text-align:right">RM{rake:,.2f}</strong>
        <span>Difference</span><strong style="text-align:right">RM{difference:,.2f}</strong>
    </div>""", unsafe_allow_html=True)
    st.space("small")
    if abs(difference) < 0.01:
        st.markdown("""<div style="text-align:center;background:#153b24;color:#4ade80;
            border:1px solid #22683a;border-radius:12px;padding:16px;line-height:1.5">
            <strong>✓ BALANCED</strong><br><span style="font-size:0.85rem">All money is accounted for.</span>
        </div>""", unsafe_allow_html=True)
    else:
        st.warning("The game is not balanced.")
    st.space("small")
    if abs(difference) >= 0.01 and not state.get("native_adjusted", False):
        if st.button("Divide proportionally"):
            state["native_adjusted_profits"] = divide_profits(profits, rake)
            state["native_adjusted"] = True
            st.rerun()
    if st.button("Edit game"):
        state.pop("native_adjusted", None)
        state.pop("native_adjusted_profits", None)
        for name, chips in state.get("native_saved_chips", {}).items():
            if name in buyins:
                state[f"native_chips_{name}"] = chips
        state["native_phase"] = "game"
        st.rerun()
    if st.button("End Game", type="primary"):
        return game_results(rows, profits)
    return None
