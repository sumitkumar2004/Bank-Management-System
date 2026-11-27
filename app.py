
import streamlit as st
import json
import secrets
import string
import hashlib
import hmac
import os
from pathlib import Path
from datetime import datetime

DB_FILE = Path(__file__).parent / "data.json"

st.set_page_config(
    page_title="Bank Management System",
    page_icon="🏦",
    layout="wide"
)


# ---------------- DATABASE ----------------

def load_data():
    if not DB_FILE.exists():
        return []

    try:
        with open(DB_FILE, "r") as file:
            data = json.load(file)

        if not isinstance(data, list):
            raise ValueError("Invalid database format")

        return data

    except (json.JSONDecodeError, ValueError):
        st.error("Database file is corrupted. Please check data.json.")
        return []


def save_data():
    temp_file = DB_FILE.with_suffix(".tmp")

    with open(temp_file, "w") as file:
        json.dump(Bank.data, file, indent=4)

    os.replace(temp_file, DB_FILE)


# ---------------- BANK CLASS ----------------

class Bank:

    data = load_data()

    @staticmethod
    def hash_pin(pin, salt=None):
        if salt is None:
            salt = secrets.token_hex(16)

        hashed = hashlib.pbkdf2_hmac(
            "sha256",
            pin.encode(),
            bytes.fromhex(salt),
            200000
        ).hex()

        return {
            "salt": salt,
            "hash": hashed
        }

    @staticmethod
    def verify_pin(pin, stored_pin):
        calculated = Bank.hash_pin(
            pin,
            stored_pin["salt"]
        )

        return hmac.compare_digest(
            calculated["hash"],
            stored_pin["hash"]
        )

    @staticmethod
    def generate_account():
        while True:
            account = "".join(
                secrets.choice(string.digits)
                for _ in range(12)
            )

            if not any(
                user["account_number"] == account
                for user in Bank.data
            ):
                return account

    @classmethod
    def find_account(cls, account_number):
        for user in cls.data:
            if user["account_number"] == account_number:
                return user

        return None

    @classmethod
    def authenticate(cls, account_number, pin):
        user = cls.find_account(account_number)

        if user and cls.verify_pin(pin, user["pin"]):
            return user

        return None

    @classmethod
    def create_account(cls, name, age, email, pin):

        account = {
            "name": name.strip(),
            "age": age,
            "email": email.strip(),
            "pin": cls.hash_pin(pin),
            "account_number": cls.generate_account(),
            "balance": 0,
            "transactions": []
        }

        cls.data.append(account)
        save_data()

        return account

    @staticmethod
    def add_transaction(user, transaction_type, amount):

        transaction = {
            "type": transaction_type,
            "amount": amount,
            "date": datetime.now().strftime(
                "%d-%m-%Y %I:%M:%S %p"
            )
        }

        user["transactions"].append(transaction)

    @classmethod
    def deposit(cls, user, amount):

        if amount <= 0:
            return False, "Amount must be greater than zero."

        user["balance"] += amount

        cls.add_transaction(
            user, "Deposit", amount
        )

        save_data()

        return True, "Money deposited successfully!"

    @classmethod
    def withdraw(cls, user, amount):

        if amount <= 0:
            return False, "Amount must be greater than zero."

        if amount > user["balance"]:
            return False, "Insufficient account balance."

        user["balance"] -= amount

        cls.add_transaction(
            user, "Withdrawal", amount
        )

        save_data()

        return True, "Money withdrawn successfully!"

    @classmethod
    def update_details(cls, user, name, email, new_pin):

        if name.strip():
            user["name"] = name.strip()

        if email.strip():
            user["email"] = email.strip()

        if new_pin:
            user["pin"] = cls.hash_pin(new_pin)

        save_data()

    @classmethod
    def delete_account(cls, user):

        cls.data.remove(user)
        save_data()


# ---------------- SESSION STATE ----------------

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "account_number" not in st.session_state:
    st.session_state.account_number = None


# ---------------- SIDEBAR ----------------

st.sidebar.title("🏦 MyBank")

if st.session_state.logged_in:

    page = st.sidebar.radio(
        "Navigation",
        [
            "Dashboard",
            "Deposit Money",
            "Withdraw Money",
            "Transaction History",
            "Update Details",
            "Delete Account"
        ]
    )

    if st.sidebar.button("Logout", use_container_width=True):
        st.session_state.logged_in = False
        st.session_state.account_number = None
        st.rerun()

else:

    page = st.sidebar.radio(
        "Navigation",
        [
            "Home",
            "Create Account",
            "Login"
        ]
    )


# ---------------- HOME ----------------

if page == "Home":

    st.title("🏦 Welcome to MyBank")

    st.subheader("Simple and Secure Bank Management System")

    st.write(
        "Manage your bank account, deposit money, "
        "withdraw money and view your transaction history."
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Account Management", "Available")
    col2.metric("Deposits & Withdrawals", "Available")
    col3.metric("Transaction History", "Available")


# ---------------- CREATE ACCOUNT ----------------

elif page == "Create Account":

    st.title("📝 Create Your Bank Account")

    with st.form("create_account_form"):

        name = st.text_input("Full Name")

        age = st.number_input(
            "Age",
            min_value=1,
            max_value=120,
            step=1
        )

        email = st.text_input("Email Address")

        pin = st.text_input(
            "Create 4-digit PIN",
            type="password",
            max_chars=4
        )

        confirm_pin = st.text_input(
            "Confirm PIN",
            type="password",
            max_chars=4
        )

        submitted = st.form_submit_button(
            "Create Account",
            use_container_width=True
        )

        if submitted:

            if not name.strip() or not email.strip():
                st.error("Please fill in all required fields.")

            elif age < 18:
                st.error("You must be at least 18 years old.")

            elif "@" not in email or "." not in email.split("@")[-1]:
                st.error("Please enter a valid email address.")

            elif not pin.isdigit() or len(pin) != 4:
                st.error("PIN must contain exactly 4 digits.")

            elif pin != confirm_pin:
                st.error("PINs do not match.")

            else:

                account = Bank.create_account(
                    name, int(age), email, pin
                )

                st.success("Account created successfully!")

                st.write(
                    "Your Account Number:",
                    account["account_number"]
                )

                st.info(
                    "Please save your account number. "
                    "You will need it to log in."
                )


# ---------------- LOGIN ----------------

elif page == "Login":

    st.title("🔐 Account Login")

    with st.form("login_form"):

        account_number = st.text_input(
            "Account Number",
            max_chars=12
        )

        pin = st.text_input(
            "4-digit PIN",
            type="password",
            max_chars=4
        )

        submitted = st.form_submit_button(
            "Login",
            use_container_width=True
        )

        if submitted:

            if not account_number.strip() or not pin:
                st.error("Enter account number and PIN.")

            elif not pin.isdigit() or len(pin) != 4:
                st.error("Invalid PIN format.")

            else:

                user = Bank.authenticate(
                    account_number.strip(), pin
                )

                if user:

                    st.session_state.logged_in = True

                    st.session_state.account_number = (
                        account_number.strip()
                    )

                    st.success("Login successful!")

                    st.rerun()

                else:
                    st.error(
                        "Invalid account number or PIN."
                    )


# ---------------- AUTHENTICATED PAGES ----------------

elif st.session_state.logged_in:

    user = Bank.find_account(
        st.session_state.account_number
    )

    if user is None:

        st.session_state.logged_in = False
        st.session_state.account_number = None
        st.error("Account not found. Please log in again.")
        st.stop()

    # DASHBOARD

    if page == "Dashboard":

        st.title("📊 Account Dashboard")

        st.subheader(f"Welcome, {user['name']}!")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Account Balance",
            f"₹{user['balance']:,}"
        )

        col2.metric(
            "Account Number",
            user["account_number"]
        )

        col3.metric(
            "Total Transactions",
            len(user["transactions"])
        )

        st.divider()

        st.subheader("Account Information")

        st.write("Name:", user["name"])
        st.write("Age:", user["age"])
        st.write("Email:", user["email"])
        st.write("Account Number:", user["account_number"])

    # DEPOSIT

    elif page == "Deposit Money":

        st.title("💰 Deposit Money")

        st.metric(
            "Available Balance",
            f"₹{user['balance']:,}"
        )

        with st.form("deposit_form"):

            amount = st.number_input(
                "Enter Deposit Amount (₹)",
                min_value=0,
                step=100
            )

            submitted = st.form_submit_button(
                "Deposit Money",
                use_container_width=True
            )

            if submitted:

                if amount <= 0:
                    st.error("Enter an amount greater than zero.")

                else:

                    success, message = Bank.deposit(
                        user, int(amount)
                    )

                    if success:
                        st.success(message)
                        st.rerun()
                    else:
                        st.error(message)

    # WITHDRAW

    elif page == "Withdraw Money":

        st.title("💸 Withdraw Money")

        st.metric(
            "Available Balance",
            f"₹{user['balance']:,}"
        )

        with st.form("withdraw_form"):

            amount = st.number_input(
                "Enter Withdrawal Amount (₹)",
                min_value=0,
                step=100
            )

            submitted = st.form_submit_button(
                "Withdraw Money",
                use_container_width=True
            )

            if submitted:

                if amount <= 0:
                    st.error("Enter an amount greater than zero.")

                else:

                    success, message = Bank.withdraw(
                        user, int(amount)
                    )

                    if success:
                        st.success(message)
                        st.rerun()
                    else:
                        st.error(message)

    # TRANSACTION HISTORY

    elif page == "Transaction History":

        st.title("📜 Transaction History")

        if user["transactions"]:

            st.dataframe(
                list(reversed(user["transactions"])),
                use_container_width=True,
                hide_index=True
            )

        else:
            st.info("No transactions available.")

    # UPDATE DETAILS

    elif page == "Update Details":

        st.title("✏️ Update Account Details")

        with st.form("update_form"):

            new_name = st.text_input(
                "New Name",
                placeholder=user["name"]
            )

            new_email = st.text_input(
                "New Email",
                placeholder=user["email"]
            )

            new_pin = st.text_input(
                "New 4-digit PIN (Optional)",
                type="password",
                max_chars=4
            )

            submitted = st.form_submit_button(
                "Update Details",
                use_container_width=True
            )

            if submitted:

                if new_email and (
                    "@" not in new_email or
                    "." not in new_email.split("@")[-1]
                ):
                    st.error("Enter a valid email.")

                elif new_pin and (
                    not new_pin.isdigit() or
                    len(new_pin) != 4
                ):
                    st.error("PIN must contain exactly 4 digits.")

                else:

                    Bank.update_details(
                        user,
                        new_name,
                        new_email,
                        new_pin
                    )

                    st.success("Details updated successfully!")
                    st.rerun()

    # DELETE ACCOUNT

    elif page == "Delete Account":

        st.title("🗑️ Delete Bank Account")

        st.warning(
            "Deleting your account will permanently remove "
            "your account information and transaction history."
        )

        confirm = st.checkbox(
            "I understand and want to delete my account."
        )

        if st.button(
            "Permanently Delete Account",
            disabled=not confirm,
            type="primary"
        ):

            Bank.delete_account(user)

            st.session_state.logged_in = False
            st.session_state.account_number = None

            st.success("Account deleted successfully!")
            st.rerun()

else:

    st.warning("Please log in to access this section.")
