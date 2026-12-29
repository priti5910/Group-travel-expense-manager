# ✈️ Group Travel Expense Manager

A simple Streamlit app for friends travelling together. Record expenses, see who paid, split every cost equally, and find out who owes whom.

## Features
- Trip details: destination, number of days, group budget
- Group of any size with a name for each person
- Add, edit and delete expenses (with "Paid by")
- Equal split of every expense, plus a "who owes whom" settlement
- Dashboard: budget status, category chart, insights
- Download the expense report as CSV
- Clear all history to start a new trip

## Screenshots

### Add & Manage page
Set up the trip and group, then add expenses with "Paid by".

![Trip details and add expense](screenshots/1-trip-and-add-expense.png)

Review all records, then edit or delete any expense.

![Expense records, edit and delete](screenshots/2-records-edit-delete.png)

### Dashboard page
Budget status, cost per person and who owes whom.

![Dashboard overview](screenshots/3-dashboard-overview.png)

Category chart, insights and CSV download.

![Dashboard charts and insights](screenshots/4-dashboard-charts.png)

## Run locally
```bash
pip install -r requirements.txt
streamlit run app2.py
```

Your data is saved next to the app in `expenses.csv` (git-ignored).

## Project structure
```
app2.py                 # the app
requirements.txt        # dependencies
screenshots/            # images used in this README
.streamlit/config.toml  # light theme
```
