import os
from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

# ------------------------------------------------------------------ setup
st.set_page_config(page_title="Group Travel Expense Manager", page_icon="✈️", layout="wide")

CSV_FILE = "expenses.csv"
COLUMNS = ["Date", "Category", "Amount", "Description", "Paid By"]
CATEGORIES = ["Food", "Travel", "Hotel", "Shopping", "Activities", "Other"]
PALETTE = ["#2463A6", "#2A9D8F", "#E9A23B", "#E76F51", "#8E6BBF", "#6B7B8C", "#4CAF7D"]
DEFAULT_TRIP = {"destination": "", "days": 1, "budget": 0.0, "people": ["Person 1", "Person 2"]}

st.markdown(
    """
<style>
.block-container {padding-top: 2.2rem; max-width: 1150px;}
h1, h2, h3 {color: #12345A !important; font-weight: 700 !important;}
div[data-testid="stMetric"] {
    background: #FFFFFF; border: 1px solid #DCE6F1; border-radius: 12px;
    padding: 16px 18px; box-shadow: 0 2px 6px rgba(18,52,90,.05);
}
div[data-testid="stMetricLabel"] p {color: #4B6180 !important; font-size: 0.95rem;}
div[data-testid="stMetricValue"] {color: #12345A !important;}
.status {padding: 12px 16px; border-radius: 10px; font-weight: 600; margin: 10px 0 20px;}
.ok   {background: #E6F6EC; color: #14532D; border: 1px solid #9AD8B0;}
.warn {background: #FFF4DD; color: #7A4B00; border: 1px solid #F0C987;}
.over {background: #FDE8E8; color: #8A1C1C; border: 1px solid #F1A7A7;}
.pay  {background: #EEF4FB; color: #12345A; border: 1px solid #C9DAEE; border-radius: 10px;
       padding: 10px 14px; margin-bottom: 8px; font-size: 1.02rem;}
</style>
""",
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------ storage helpers
def load_expenses() -> pd.DataFrame:
    if not os.path.exists(CSV_FILE):
        return pd.DataFrame(columns=COLUMNS)
    df = pd.read_csv(CSV_FILE)
    for col in COLUMNS:
        if col not in df.columns:
            df[col] = None
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.date
    df["Date"] = df["Date"].apply(lambda d: d if isinstance(d, date) else date.today())
    df["Amount"] = pd.to_numeric(df["Amount"], errors="coerce").fillna(0.0)
    df["Category"] = df["Category"].fillna("Other").astype(str)
    df["Description"] = df["Description"].fillna("").astype(str)
    df["Paid By"] = df["Paid By"].fillna("").astype(str)
    return df[COLUMNS].reset_index(drop=True)


def save_expenses() -> None:
    out = st.session_state.expenses.copy()
    out["Date"] = out["Date"].astype(str)
    out.to_csv(CSV_FILE, index=False)


def load_trip(df: pd.DataFrame) -> dict:
    """Trip details live only in the session (no extra file). People names are
    recovered from the 'Paid By' column of expenses.csv so old expenses stay assigned."""
    trip = {**DEFAULT_TRIP, "people": list(DEFAULT_TRIP["people"])}
    if len(df):
        names = [p for p in dict.fromkeys(df["Paid By"].tolist()) if str(p).strip()]
        if names:
            trip["people"] = names
    return trip


def update_trip() -> None:
    """Callback: copy the widget values into the trip and save. Renames update old expenses too."""
    ss = st.session_state
    v = ss.wv
    old = list(ss.trip["people"])
    n = int(ss[f"w_people_{v}"])
    new = []
    for i in range(n):
        key = f"w_name_{v}_{i}"
        if key in ss:
            new.append(str(ss[key]).strip() or f"Person {i + 1}")
        elif i < len(old):
            new.append(old[i])
        else:
            new.append(f"Person {i + 1}")

    mapping = {o: nw for o, nw in zip(old, new) if o != nw}
    if mapping and len(ss.expenses):
        ss.expenses["Paid By"] = ss.expenses["Paid By"].map(lambda x: mapping.get(x, x))
        save_expenses()

    ss.trip = {
        "destination": ss[f"w_dest_{v}"],
        "days": int(ss[f"w_days_{v}"]),
        "budget": float(ss[f"w_budget_{v}"]),
        "people": new,
    }


def inr(x: float) -> str:
    return f"₹{x:,.2f}"


def flash(msg: str) -> None:
    st.session_state.flash = msg  # shown as a toast after the rerun


# ------------------------------------------------------------------ state
if "expenses" not in st.session_state:
    st.session_state.expenses = load_expenses()
if "trip" not in st.session_state:
    st.session_state.trip = load_trip(st.session_state.expenses)
if "wv" not in st.session_state:
    st.session_state.wv = 0  # bumped on "clear history" so trip widgets restart from defaults
WV = st.session_state.wv
if "flash" in st.session_state:
    st.toast(st.session_state.pop("flash"), icon="✅")

trip = st.session_state.trip
people = trip["people"]
n_people = len(people)
days = trip["days"]
budget = trip["budget"]
expenses = st.session_state.expenses
total_spent = float(expenses["Amount"].sum()) if len(expenses) else 0.0
has_duplicate_names = len(set(people)) != len(people)
unassigned_count = int((~expenses["Paid By"].isin(people)).sum()) if len(expenses) else 0


def row_label(i: int) -> str:
    r = st.session_state.expenses.loc[i]
    desc = f" – {r['Description']}" if r["Description"] else ""
    payer = r["Paid By"] or "unassigned"
    return f"{i + 1}. {r['Date'].strftime('%d %b %Y')} · {r['Category']} · {inr(r['Amount'])} · paid by {payer}{desc}"


def payer_label(p: str) -> str:
    return p if p else "— Unassigned —"


# ------------------------------------------------------------------ split logic
def compute_split(df: pd.DataFrame, names: list):
    """Equal split. Returns (table, settlements). Settlement uses only expenses with a known payer."""
    paid = {p: 0.0 for p in names}
    for _, r in df.iterrows():
        if r["Paid By"] in paid:
            paid[r["Paid By"]] += float(r["Amount"])
    assigned_total = sum(paid.values())
    all_total = float(df["Amount"].sum()) if len(df) else 0.0
    fair_assigned = assigned_total / len(names)
    balances = {p: round(paid[p] - fair_assigned, 2) for p in names}

    rows = []
    for p in names:
        b = balances[p]
        status = f"gets back {inr(b)}" if b > 0.005 else (f"owes {inr(-b)}" if b < -0.005 else "settled")
        rows.append(
            {"Person": p, "Paid": inr(paid[p]), "Share of total": inr(all_total / len(names)), "Status": status}
        )

    creditors = sorted([[b, p] for p, b in balances.items() if b > 0.005], reverse=True)
    debtors = sorted([[-b, p] for p, b in balances.items() if b < -0.005], reverse=True)
    settlements, i, j = [], 0, 0
    while i < len(debtors) and j < len(creditors):
        amt = min(debtors[i][0], creditors[j][0])
        settlements.append((debtors[i][1], creditors[j][1], round(amt, 2)))
        debtors[i][0] -= amt
        creditors[j][0] -= amt
        if debtors[i][0] < 0.005:
            i += 1
        if creditors[j][0] < 0.005:
            j += 1
    return pd.DataFrame(rows), settlements


# ------------------------------------------------------------------ sidebar / navigation
st.sidebar.title("✈️ Travel Planner")
st.sidebar.caption("Plan your group trip and split the costs.")
page = st.sidebar.radio(
    "Navigate", ["📝 Add & Manage", "📊 Dashboard"], label_visibility="collapsed"
)
st.sidebar.divider()
st.sidebar.caption(f"{days} day(s) · {n_people} people")
st.sidebar.metric("Remaining budget", inr(budget - total_spent))

# ---- clear old history
with st.sidebar.expander("🧹 Start a new trip / clear history"):
    st.caption("Deletes every saved expense. This cannot be undone.")
    also_trip = st.checkbox("Also reset destination, days, budget and people", value=True, key="clear_trip")
    sure_clear = st.checkbox("Yes, delete all old history", key="clear_sure")
    if st.button("Clear all history", disabled=not sure_clear, key="clear_btn"):
        st.session_state.expenses = pd.DataFrame(columns=COLUMNS)
        save_expenses()
        if also_trip:
            st.session_state.trip = {**DEFAULT_TRIP, "people": list(DEFAULT_TRIP["people"])}
            st.session_state.wv += 1  # new widget keys -> trip fields restart from the defaults
        for k in ("selected_expense", "clear_sure", "assign_who"):
            st.session_state.pop(k, None)
        flash("All old history cleared")
        st.rerun()


# ================================================================== PAGE 1
def page_manage() -> None:
    st.title("📝 Add & Manage Expenses")
    st.caption("Set up your group, record who paid, and every expense is split equally.")

    # ---- trip details
    with st.container(border=True):
        st.subheader("📍 Trip details")
        c1, c2, c3 = st.columns(3)
        c1.text_input(
            "Destination", value=trip["destination"], key=f"w_dest_{WV}",
            placeholder="e.g. Goa, Manali, Mumbai", on_change=update_trip,
        )
        c2.number_input(
            "📆 Number of days", min_value=1, max_value=365, step=1,
            value=int(trip["days"]), key=f"w_days_{WV}", on_change=update_trip,
        )
        c3.number_input(
            "💰 Group budget (₹)", min_value=0.0, step=1000.0,
            value=float(trip["budget"]), key=f"w_budget_{WV}", on_change=update_trip,
        )

        st.markdown("**👥 People in the group**")
        st.number_input(
            "Number of people", min_value=1, max_value=20, step=1,
            value=n_people, key=f"w_people_{WV}", on_change=update_trip,
        )
        cols = st.columns(3)
        for i in range(n_people):
            cols[i % 3].text_input(
                f"Person {i + 1} name", value=people[i], key=f"w_name_{WV}_{i}", on_change=update_trip,
            )
        if has_duplicate_names:
            st.error("Each person needs a different name. Please fix the duplicate names.")

    # ---- add expense
    with st.container(border=True):
        st.subheader("➕ Add an expense")
        with st.form("expense_form", clear_on_submit=True):
            a, b, c = st.columns(3)
            d = a.date_input("📅 Date", value=date.today())
            cat = b.selectbox("📂 Category", CATEGORIES)
            amt = c.number_input("💰 Amount (₹)", min_value=1.0, step=100.0)
            e, f = st.columns(2)
            payer = e.selectbox("🙋 Paid by", people)
            desc = f.text_input("📝 Description", placeholder="e.g. dinner at beach shack")
            st.caption(f"Split equally among {n_people} people.")
            if st.form_submit_button("Add expense", type="primary", use_container_width=True):
                if has_duplicate_names:
                    st.error("Fix the duplicate names first.")
                else:
                    new_row = pd.DataFrame(
                        [{"Date": d, "Category": cat, "Amount": float(amt),
                          "Description": desc.strip(), "Paid By": payer}]
                    )
                    st.session_state.expenses = pd.concat(
                        [st.session_state.expenses, new_row], ignore_index=True
                    )
                    save_expenses()
                    flash("Expense added")
                    st.rerun()

    # ---- records
    st.subheader("📋 Expense records")
    df = st.session_state.expenses
    if df.empty:
        st.info("No expenses yet. Add your first one above.")
        return

    if unassigned_count:
        with st.container(border=True):
            st.warning(
                f"{unassigned_count} expense(s) have no valid 'Paid by' person "
                "(for example, older expenses). They are left out of the settlement."
            )
            u1, u2 = st.columns([2, 1])
            who = u1.selectbox("Assign them all to", people, key="assign_who")
            u2.write("")
            if u2.button("Assign now"):
                mask = ~st.session_state.expenses["Paid By"].isin(people)
                st.session_state.expenses.loc[mask, "Paid By"] = who
                save_expenses()
                flash("Expenses assigned")
                st.rerun()

    view = df.copy()
    view["Per Person"] = view["Amount"] / n_people
    view["Paid By"] = view["Paid By"].replace("", "—")
    st.dataframe(
        view, use_container_width=True, hide_index=True,
        column_config={
            "Date": st.column_config.DateColumn("📅 Date", format="DD MMM YYYY"),
            "Category": st.column_config.TextColumn("📂 Category"),
            "Amount": st.column_config.NumberColumn("💰 Amount", format="₹%.2f"),
            "Description": st.column_config.TextColumn("📝 Description"),
            "Paid By": st.column_config.TextColumn("🙋 Paid by"),
            "Per Person": st.column_config.NumberColumn("➗ Per person", format="₹%.2f"),
        },
    )

    # ---- edit / delete
    with st.container(border=True):
        st.subheader("✏️ Edit or delete an expense")
        idx = st.selectbox(
            "Select an expense", list(range(len(df))), format_func=row_label, key="selected_expense",
        )
        row = df.loc[idx]
        tab_edit, tab_delete = st.tabs(["✏️ Edit", "🗑️ Delete"])

        with tab_edit:
            with st.form(f"edit_form_{idx}"):
                a, b, c = st.columns(3)
                n_date = a.date_input("Date", value=row["Date"])
                cats = CATEGORIES if row["Category"] in CATEGORIES else CATEGORIES + [row["Category"]]
                n_cat = b.selectbox("Category", cats, index=cats.index(row["Category"]))
                n_amt = c.number_input(
                    "Amount (₹)", min_value=0.01, value=max(float(row["Amount"]), 0.01), step=100.0
                )
                e, f = st.columns(2)
                if row["Paid By"] in people:
                    payer_opts = list(people)
                    payer_idx = payer_opts.index(row["Paid By"])
                else:  # stale / empty payer: show as unassigned, let the user pick someone
                    payer_opts = [""] + list(people)
                    payer_idx = 0
                n_payer = e.selectbox(
                    "Paid by", payer_opts, index=payer_idx, format_func=payer_label
                )
                n_desc = f.text_input("Description", value=row["Description"])
                if st.form_submit_button("Update expense", type="primary"):
                    st.session_state.expenses.loc[idx] = [n_date, n_cat, float(n_amt), n_desc.strip(), n_payer]
                    save_expenses()
                    flash("Expense updated")
                    st.rerun()

        with tab_delete:
            st.warning(f"This will permanently remove:\n\n**{row_label(idx)}**")
            sure = st.checkbox("Yes, delete this expense", key=f"sure_{idx}")
            if st.button("Delete expense", disabled=not sure):
                st.session_state.expenses = df.drop(index=idx).reset_index(drop=True)
                save_expenses()
                st.session_state.pop("selected_expense", None)
                flash("Expense deleted")
                st.rerun()


# ================================================================== PAGE 2
def page_dashboard() -> None:
    dest = trip["destination"].strip()
    st.title("📊 Dashboard" + (f" · {dest}" if dest else ""))
    st.caption(f"{days} day(s) · {n_people} people: " + ", ".join(people))

    if has_duplicate_names:
        st.error("Two people have the same name. Fix this on the Add & Manage page.")

    remaining = budget - total_spent
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("💼 Group budget", inr(budget))
    m2.metric("💸 Total spending", inr(total_spent))
    m3.metric("💰 Remaining", inr(remaining))
    m4.metric("🧾 Transactions", len(expenses))

    used = total_spent / budget if budget > 0 else 0.0
    st.progress(min(used, 1.0), text=f"{used * 100:.1f}% of budget used")
    if budget <= 0:
        st.markdown('<div class="status warn">Set a group budget on the Add & Manage page.</div>', unsafe_allow_html=True)
    elif remaining < 0:
        st.markdown(f'<div class="status over">⚠️ You have exceeded your budget by {inr(-remaining)}.</div>', unsafe_allow_html=True)
    elif remaining == 0:
        st.markdown('<div class="status warn">You have used your entire budget.</div>', unsafe_allow_html=True)
    elif used >= 0.8:
        st.markdown('<div class="status warn">⚠️ You have used over 80% of your budget.</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="status ok">✅ You are within your travel budget.</div>', unsafe_allow_html=True)

    # ---- split overview
    st.subheader("👥 Split per person")
    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Cost per person", inr(total_spent / n_people))
    s2.metric("Per person per day", inr(total_spent / n_people / days))
    s3.metric("Spending per day (group)", inr(total_spent / days))
    s4.metric("Budget per person", inr(budget / n_people))

    if expenses.empty:
        st.info("Add expenses on the Add & Manage page to see the settlement, charts and insights.")
        return

    # ---- who owes whom
    st.subheader("🤝 Who owes whom")
    table, settlements = compute_split(expenses, people)
    left, right = st.columns([3, 2])
    with left:
        st.dataframe(table, hide_index=True, use_container_width=True)
    with right:
        if settlements:
            for debtor, creditor, amount in settlements:
                st.markdown(
                    f'<div class="pay"><b>{debtor}</b> pays <b>{creditor}</b> &nbsp;→&nbsp; <b>{inr(amount)}</b></div>',
                    unsafe_allow_html=True,
                )
        else:
            st.markdown('<div class="status ok">✅ Everyone is settled. Nobody owes anything.</div>', unsafe_allow_html=True)
    if unassigned_count:
        st.warning(
            f"{unassigned_count} expense(s) have no 'Paid by' person and are left out of this settlement. "
            "Assign them on the Add & Manage page."
        )

    # ---- category chart
    st.subheader("📊 Category-wise spending")
    by_cat = expenses.groupby("Category", as_index=False)["Amount"].sum().sort_values("Amount", ascending=False)
    c_left, c_right = st.columns([3, 2])
    with c_left:
        fig = px.pie(
            by_cat, names="Category", values="Amount", hole=0.45,
            color_discrete_sequence=PALETTE, template="plotly_white",
        )
        fig.update_traces(textinfo="label+percent", textfont_size=14)
        fig.update_layout(
            paper_bgcolor="white", font=dict(color="#12345A", size=13),
            margin=dict(t=10, b=10, l=10, r=10), height=360, showlegend=False,
        )
        st.plotly_chart(fig, use_container_width=True)
    with c_right:
        tbl = by_cat.copy()
        tbl["Share"] = (tbl["Amount"] / total_spent * 100).round(1).astype(str) + "%"
        st.dataframe(
            tbl, hide_index=True, use_container_width=True,
            column_config={"Amount": st.column_config.NumberColumn("Amount", format="₹%.2f")},
        )

    # ---- insights
    st.subheader("🔍 Expense insights")
    i1, i2, i3 = st.columns(3)
    i1.metric("Highest spending category", by_cat.iloc[0]["Category"])
    i2.metric("Average expense", inr(total_spent / len(expenses)))
    i3.metric("Largest single expense", inr(float(expenses["Amount"].max())))

    # ---- report
    st.subheader("📥 Download report")
    out = expenses.copy()
    out["Date"] = out["Date"].astype(str)
    out["Per Person"] = (out["Amount"] / n_people).round(2)
    st.download_button(
        "Download CSV report",
        out.to_csv(index=False).encode("utf-8"),
        file_name="travel_expenses.csv",
        mime="text/csv",
        type="primary",
    )


if page.startswith("📝"):
    page_manage()
else:
    page_dashboard()
