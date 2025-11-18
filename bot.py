import json
import os
import re
from datetime import datetime
from typing import List, Tuple
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes
)

DATA_FILE = "data.json"


# ------------------------------
# Natural Language Parser
# ------------------------------
def extract_items_and_prices(message: str) -> List[Tuple[str, int]]:
    
    # Normalize the message
    message = message.lower().strip()
    
    # Remove common filler words
    filler_words = ['bought', 'paid', 'for', 'tk', 'taka', 'bdt', 'টাকা']
    for word in filler_words:
        message = message.replace(word, ' ')
    
    # Replace common separators with comma
    message = message.replace(' and ', ', ')
    message = message.replace(' & ', ', ')
    
    items_prices = []
    
    # Pattern 1: "item price" or "item: price" or "item - price"
    # Matches: rice 200, fish: 350, meat - 500
    pattern1 = r'([a-z]+(?:\s+[a-z]+)?)\s*[:\-]?\s*(\d+)'
    matches = re.findall(pattern1, message)
    
    for item, price in matches:
        item = item.strip()
        # Skip if item is just a number or empty
        if item and not item.isdigit():
            try:
                items_prices.append((item, int(price)))
            except ValueError:
                continue
    
    return items_prices


def parse_expense_message(message: str) -> dict:
   
    items = extract_items_and_prices(message)
    
    if not items:
        return None
    
    total = sum(price for _, price in items)
    
    return {
        'items': items,
        'total': total
    }


# ------------------------------
# Helpers
# ------------------------------
def load_data():
    try:
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    except:
        return {"members": [], "expenses": []}


def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)


# ------------------------------
# Commands
# ------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Welcome to Rio, Mess Expense Bot!\n\n"
        "Use /help to see all available commands."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📘 **Available Commands**\n\n"
        "➤ /add <item name> <price>\n"
        "Example: `/add alu 60, mach 500, dim 100, dal 100`\n\n"
        "➤ /monthly — Show this month's total expense\n\n"
        "➤ /cost — Show total + per-person cost\n\n"
        "➤ /contribution — Show how much each person contributed\n\n"
        "➤ /wifi — Show WiFi password\n\n"
        "➤ /start — Restart the bot intro message\n\n"
        "More features coming soon! 🚀"
    )


async def add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    
    data = load_data()
    user = update.effective_user.first_name

    if user not in data["members"]:
        data["members"].append(user)

    # Get the full message text after the command
    message = " ".join(context.args)
    
    if not message:
        await update.message.reply_text(
            "❌ Usage: /add <natural language>\n"
            "Example: /add meat 500\n"
            "Example: /add rice 200 and fish 350"
        )
        return

    # Parse the message
    result = parse_expense_message(message)
    
    if not result or not result['items']:
        await update.message.reply_text(
            "❌ Could not parse items and prices.\n"
            "Try: /add item price or /add item1 price1 and item2 price2"
        )
        return

    # Add all expenses
    timestamp = str(datetime.now().date())
    added_items = []
    
    for item, amount in result['items']:
        expense = {
            "item": item,
            "amount": amount,
            "paid_by": user,
            "timestamp": timestamp
        }
        data["expenses"].append(expense)
        added_items.append(f"• {item}: {amount} tk")
    
    save_data(data)
    
    # Send confirmation
    if len(added_items) == 1:
        # Single item - simpler message
        item_name, item_price = result['items'][0]
        await update.message.reply_text(
            f"✅ Added: {item_name} - {item_price} tk\n"
            f"👤 Paid by: {user}"
        )
    else:
        # Multiple items - detailed message
        items_text = "\n".join(added_items)
        await update.message.reply_text(
            f"✅ Added {len(added_items)} expenses:\n\n"
            f"{items_text}\n\n"
            f"💰 Total: {result['total']} tk\n"
            f"👤 Paid by: {user}"
        )


async def monthly(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    total = sum(e["amount"] for e in data["expenses"])
    await update.message.reply_text(f"📅 Monthly Total: **{total} tk**")


async def cost(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    total = sum(e["amount"] for e in data["expenses"])
    members = len(data["members"])
    per_person = total // members if members else 0

    await update.message.reply_text(
        f"📊 Total: {total} tk\n"
        f"👥 Members: {members}\n"
        f"💸 Per person: {per_person} tk"
    )


async def contribution(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    contributions = {}

    for e in data["expenses"]:
        contributions[e["paid_by"]] = contributions.get(e["paid_by"], 0) + e["amount"]

    text = "💰 Contributions:\n\n"
    for person, amount in contributions.items():
        text += f"• {person}: {amount} tk\n"

    await update.message.reply_text(text)


async def wifi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Send the QR code image
    try:
        with open("public/wifi.png", "rb") as photo:
            await update.message.reply_photo(
                photo=photo,
                caption="🛜 SSID: Homies\n\n🔑 Password: Homies69\n\nScan QR code or tap password to copy!"
            )
    except FileNotFoundError:
        # Fallback if image not found
        await update.message.reply_text(
            "🛜 SSID: `Homies`\n\n"
            "🔑 Password: `Homies69`\n\n"
        )


# ------------------------------
# Main App
# ------------------------------
def main():
    bot_token = os.getenv("BOT_TOKEN")
    if not bot_token:
        raise ValueError("BOT_TOKEN environment variable is not set. Please source env.sh first.")
    
    app = ApplicationBuilder().token(bot_token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("add", add))
    app.add_handler(CommandHandler("monthly", monthly))
    app.add_handler(CommandHandler("cost", cost))
    app.add_handler(CommandHandler("contribution", contribution))
    app.add_handler(CommandHandler("wifi", wifi))

    print("Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
