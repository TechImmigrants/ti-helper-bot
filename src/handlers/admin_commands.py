from telegram import Update
from telegram.ext import ContextTypes
from services.help import render_help
from services import db

_GROUP_CHAT_TYPES = ("group", "supergroup")


def _is_admin(chat_type: str, member_status: str) -> bool:
    return chat_type in _GROUP_CHAT_TYPES and member_status in ("administrator", "creator")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "👋 Hi! I'm the Tech Immigrants Helper Bot.\n\n"
        "I handle join approvals, moderate spam, and keep the community healthy.\n\n"
        "Admin commands:\n"
        "/stats — Community stats overview\n"
        "/approve_all — Approve all pending join requests"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    member_status = ""
    if chat.type in _GROUP_CHAT_TYPES:
        member = await chat.get_member(update.effective_user.id)
        member_status = member.status

    await update.message.reply_text(
        render_help(update.effective_user, _is_admin(chat.type, member_status))
    )


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # TODO: Pull from database in Phase 2
    await update.message.reply_text(
        "📊 Stats (coming in Phase 2)\n\n"
        "• Members approved today: —\n"
        "• Spam blocked today: —\n"
        "• Trending topics: —"
    )


async def violations(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    member_status = ""
    if chat.type in _GROUP_CHAT_TYPES:
        member = await chat.get_member(update.effective_user.id)
        member_status = member.status

    if not _is_admin(chat.type, member_status):
        await update.message.reply_text("⛔ Admin only.")
        return

    if not context.args:
        await update.message.reply_text("Usage: /violations <user_id>")
        return

    try:
        target_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Please provide a numeric user_id.")
        return

    records = await db.get_violations(target_id)
    if not records:
        await update.message.reply_text(f"No violations recorded for user {target_id}.")
        return

    lines = [f"📋 Violations for user {target_id}:"]
    for r in records:
        lines.append(
            f"• [{r.get('action_taken', '?')}] "
            f"{r.get('violation_type', '?')} — {r.get('timestamp', '?')}"
        )
    await update.message.reply_text("\n".join(lines))


async def approve_all(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    member = await chat.get_member(update.effective_user.id)

    if member.status not in ("administrator", "creator"):
        await update.message.reply_text("⛔ Admin only.")
        return

    await update.message.reply_text("✅ Approving all pending requests...")
    # Note: Bot API doesn't have a "list pending requests" endpoint.
    # This would need to be tracked in DB from incoming ChatJoinRequest events.
