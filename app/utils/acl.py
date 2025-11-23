# app/utils/acl.py
from __future__ import annotations
from aiogram import Bot

async def check_admin_permissions(bot: Bot, channel_id: int | str, user_id: int) -> tuple[bool, str]:
    """
    Возвращает (ok, msg). ok=False -> msg с объяснением.
    Проверяет:
      1) бот — админ канала/чата,
      2) у бота есть право постить (can_post_messages/can_send_messages),
      3) пользователь — админ канала/чата.
    """
    try:
        me = await bot.get_me()
        bot_member = await bot.get_chat_member(channel_id, me.id)
        user_member = await bot.get_chat_member(channel_id, user_id)

        def is_admin(m) -> bool:
            status = (getattr(m, "status", None) or "").lower()
            return status in ("administrator", "creator")

        if not is_admin(bot_member):
            return False, "❌ Бот не является админом в этом канале/чате."

        # права бота на постинг: в каналах — can_post_messages; в супергруппах — can_send_messages
        can_post = getattr(bot_member, "can_post_messages", None)
        if can_post is False:
            return False, "❌ У бота нет права публиковать сообщения в канале (нужно can_post_messages)."

        can_send = getattr(bot_member, "can_send_messages", None)
        if can_send is False:
            return False, "❌ У бота нет права отправлять сообщения в чате (нужно can_send_messages)."

        if not is_admin(user_member):
            return False, "❌ Ты не являешься админом в этом канале/чате."

        return True, ""
    except Exception as e:
        return False, f"❌ Ошибка доступа к каналу: {e}"
