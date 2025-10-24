import streamlit as st
import json
import os
import pandas as pd
from datetime import datetime

DATA_FILE = "data/data.json"

# ---------- Helper Functions ----------
def load_data():
    if not os.path.exists(DATA_FILE):
        return {"players": [], "games": []}
    with open(DATA_FILE, "r") as f:
        return json.load(f)

def save_data(data):
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

def get_player_names(data):
    return [p["name"] for p in data["players"]]

def update_player_stats(data, game_results):
    for name, change in game_results.items():
        for p in data["players"]:
            if p["name"] == name:
                p["totalCredits"] += change
                if change > 0:
                    p["lifetimeGain"] += change
                else:
                    p["lifetimeLoss"] += abs(change)
                p["gamesPlayed"] += 1
    return data

def calculate_settlement(balances):
    debtors = [(p, abs(v)) for p, v in balances.items() if v < 0]
    creditors = [(p, v) for p, v in balances.items() if v > 0]
    transactions = []

    for debtor, debt in debtors:
        while debt > 0 and creditors:
            creditor, credit = creditors[0]
            amount = min(debt, credit)
            transactions.append(f"💸 {debtor} pays {creditor} {amount} credits")
            debt -= amount
            credit -= amount
            if credit == 0:
                creditors.pop(0)
            else:
                creditors[0] = (creditor, credit)
    return transactions

# ---------- Streamlit App ----------
st.title("🎮 Local Player Credit Tracker")

data = load_data()
menu = st.sidebar.selectbox(
    "Menu",
    [
        "Add Player",
        "Record Game (Start-End + Top-Ups)",
        "View Balances",
        "Settlement",
        "Game History"
    ]
)

# ---------- Add Player ----------
if menu == "Add Player":
    st.header("➕ Register New Player")
    new_name = st.text_input("Player name:")
    if st.button("Add Player"):
        if new_name and new_name not in get_player_names(data):
            data["players"].append({
                "name": new_name,
                "totalCredits": 0,
                "lifetimeGain": 0,
                "lifetimeLoss": 0,
                "gamesPlayed": 0
            })
            save_data(data)
            st.success(f"Player '{new_name}' added successfully!")
        else:
            st.warning("Player already exists or name is empty!")

# ---------- Record Game (Start-End + TopUps) ----------
elif menu == "Record Game (Start-End + Top-Ups)":
    st.header("🎲 Record Game Results (with optional top-ups)")
    players = get_player_names(data)
    if not players:
        st.warning("Add players first!")
    else:
        st.subheader("Enter Starting, Top-Up, and Ending Credits")
        start_credits = {}
        topup_credits = {}
        end_credits = {}
        game_results = {}

        cols = st.columns(4)
        cols[0].markdown("**Player**")
        cols[1].markdown("**Start Credits**")
        cols[2].markdown("**Top-Up (if any)**")
        cols[3].markdown("**End Credits**")

        for name in players:
            c1, c2, c3, c4 = st.columns(4)
            c1.write(name)
            start_credits[name] = c2.number_input(f"Start_{name}", step=1, value=0, label_visibility="collapsed")
            topup_credits[name] = c3.number_input(f"TopUp_{name}", step=1, value=0, label_visibility="collapsed")
            end_credits[name] = c4.number_input(f"End_{name}", step=1, value=0, label_visibility="collapsed")

        if st.button("Submit Game Result"):
            for name in players:
                total_invested = start_credits[name] + topup_credits[name]
                game_results[name] = end_credits[name] - total_invested

            total_balance = sum(game_results.values())
            if total_balance != 0:
                st.error(f"Total imbalance detected! Sum of changes = {total_balance}. Please recheck inputs.")
            else:
                game_entry = {
                    "timestamp": datetime.now().isoformat(),
                    "startCredits": start_credits,
                    "topUps": topup_credits,
                    "endCredits": end_credits,
                    "results": game_results
                }
                data["games"].append(game_entry)
                data = update_player_stats(data, game_results)
                save_data(data)

                st.success("Game recorded successfully!")
                st.subheader("Settlement Summary:")
                transactions = calculate_settlement(game_results)
                if transactions:
                    for t in transactions:
                        st.write(t)
                else:
                    st.info("No settlement needed — all balances are even.")

# ---------- View Balances ----------
elif menu == "View Balances":
    st.header("📊 Player Stats")
    if not data["players"]:
        st.warning("No players yet!")
    else:
        for p in data["players"]:
            st.markdown(f"### {p['name']}")
            st.write(f"**Total Credits:** {p['totalCredits']}")
            st.write(f"**Lifetime Gain:** {p['lifetimeGain']}")
            st.write(f"**Lifetime Loss:** {p['lifetimeLoss']}")
            st.write(f"**Games Played:** {p['gamesPlayed']}")
            avg = (p['lifetimeGain'] - p['lifetimeLoss']) / p['gamesPlayed'] if p['gamesPlayed'] else 0
            st.write(f"**Average per Game:** {avg:.2f}")
            st.divider()

# ---------- Settlement ----------
elif menu == "Settlement":
    st.header("💰 Settlement Overview (Current Totals)")
    balances = {p["name"]: p["totalCredits"] for p in data["players"]}
    if all(v == 0 for v in balances.values()):
        st.info("All players are currently settled.")
    else:
        transactions = calculate_settlement(balances)
        for t in transactions:
            st.write(t)

# ---------- Game History ----------
elif menu == "Game History":
    st.header("📜 Game History")
    if not data["games"]:
        st.info("No games recorded yet.")
    else:
        game_list = []
        for idx, game in enumerate(data["games"], start=1):
            for name, res in game["results"].items():
                game_list.append({
                    "Game #": idx,
                    "Timestamp": game["timestamp"],
                    "Player": name,
                    "Start Credits": game["startCredits"][name],
                    "Top-Up": game.get("topUps", {}).get(name, 0),
                    "End Credits": game["endCredits"][name],
                    "Net Gain/Loss": res
                })

        df = pd.DataFrame(game_list)
        st.dataframe(df, use_container_width=True)

        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button("📥 Download Game History as CSV", csv, "game_history.csv", "text/csv")
